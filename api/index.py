"""
KorpusStudio – Vercel Serverless Flask API Entrypoint.
Serves all /api/* endpoints on Vercel Fluid Compute while static assets live in public/.
"""

import base64
import csv
import io
import os
import sys

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from flask import Flask, Response, jsonify, request

from corpus_engine import (
    analyze_dracor_play,
    analyze_gutenberg_book,
    analyze_plain_text,
    analyze_textgrid_work,
    analyze_uploaded_file,
    analyze_wikisource_page,
    get_library_catalog,
    load_duerrenmatt_preset,
    search_books,
)

app = Flask(__name__, static_folder=None)
app.json.ensure_ascii = False
app.json.sort_keys = False


def _json_response(payload, status: int = 200, cache_control: str = "no-store"):
    resp = jsonify(payload)
    resp.status_code = status
    resp.headers["Cache-Control"] = cache_control
    return resp


@app.route("/api/health", methods=["GET"])
def api_health():
    preset_ok = load_duerrenmatt_preset() is not None
    return _json_response(
        {
            "ok": True,
            "preset_loaded": preset_ok,
            "sources": ["preset", "dracor", "textgrid", "gutenberg", "wikisource", "upload"],
        },
        cache_control="no-store",
    )


@app.route("/api/library", methods=["GET"])
def api_library():
    try:
        return _json_response(
            get_library_catalog(),
            cache_control="public, s-maxage=3600, stale-while-revalidate=86400",
        )
    except Exception as e:
        return _json_response({"error": str(e)}, status=500)


@app.route("/api/search", methods=["GET"])
def api_search():
    q = request.args.get("q", "")
    try:
        hits = search_books(q)
        return _json_response(
            {"query": q, "results": hits},
            cache_control="public, s-maxage=600, stale-while-revalidate=3600",
        )
    except Exception as e:
        return _json_response({"error": str(e), "results": []}, status=500)


@app.route("/api/analyze", methods=["GET"])
def api_analyze():
    source = request.args.get("source", "preset")
    doc_id = request.args.get("id", "duerrenmatt-besuch")
    corpus = request.args.get("corpus", "ger")
    title_hint = request.args.get("title", "")
    author_hint = request.args.get("author", "")
    cache_hdr = "public, s-maxage=3600, stale-while-revalidate=86400"

    try:
        if source == "preset":
            res = load_duerrenmatt_preset()
            if not res:
                return _json_response({"error": "Referenzanalyse nicht gefunden."}, status=404)
            return _json_response(res, cache_control=cache_hdr)
        if source == "dracor":
            return _json_response(analyze_dracor_play(doc_id, corpus=corpus), cache_control=cache_hdr)
        if source == "textgrid":
            return _json_response(
                analyze_textgrid_work(doc_id, fallback_title=title_hint, fallback_author=author_hint),
                cache_control=cache_hdr,
            )
        if source == "gutenberg":
            return _json_response(
                analyze_gutenberg_book(doc_id, fallback_title=title_hint, fallback_author=author_hint),
                cache_control=cache_hdr,
            )
        if source == "wikisource":
            lang = corpus if corpus in ("de", "en", "fr") else "de"
            return _json_response(analyze_wikisource_page(doc_id, lang=lang), cache_control=cache_hdr)
        return _json_response({"error": f"Unbekannte Quelle: {source}"}, status=400)
    except Exception as e:
        return _json_response({"error": f"Analyse fehlgeschlagen: {e}"}, status=500)


@app.route("/api/analyze-text", methods=["POST"])
def api_analyze_text():
    body = request.get_json(silent=True) or {}
    text = body.get("text", "")
    title = (body.get("title", "Eigener Text") or "").strip() or "Eigener Text"
    author = (body.get("author", "Eigene Eingabe") or "").strip() or "Eigene Eingabe"
    if len(text.strip()) < 20:
        return _json_response({"error": "Bitte mindestens einige Sätze Text eingeben."}, status=400)
    try:
        res = analyze_plain_text(text=text, title=title, author=author, source="Direkte Texteingabe")
        return _json_response(res, cache_control="no-store")
    except Exception as e:
        return _json_response({"error": str(e)}, status=500)


@app.route("/api/analyze-file", methods=["POST"])
def api_analyze_file():
    body = request.get_json(silent=True) or {}
    filename = body.get("filename", "dokument.txt")
    b64 = body.get("content_base64", "")
    title = (body.get("title", "") or "").strip()
    author = (body.get("author", "") or "").strip()
    if not b64:
        return _json_response({"error": "Keine Datei übermittelt."}, status=400)
    try:
        raw_bytes = base64.b64decode(b64)
        res = analyze_uploaded_file(filename, raw_bytes, title_override=title, author_override=author)
        return _json_response(res, cache_control="no-store")
    except Exception as e:
        return _json_response({"error": f"Fehler beim Einlesen von {filename}: {e}"}, status=500)


@app.route("/api/export-csv", methods=["POST"])
def api_export_csv():
    body = request.get_json(silent=True) or {}
    words = body.get("words", [])
    sec_labels = body.get("section_labels", [])
    title = body.get("title", "korpusanalyse")
    buf = io.StringIO()
    writer = csv.writer(buf, delimiter=";")
    writer.writerow(["Rang", "Wort", "Wortart", "Unterwortart", "Inhaltswort", "Gesamt", "Dialog", "Regie"] + sec_labels)
    for idx, r in enumerate(words, 1):
        is_c = "Ja" if r[6] in ("NOMEN", "VERB", "ADJEKTIV") else "Nein"
        writer.writerow([idx, r[0], r[6], r[7], is_c, r[2], r[3], r[4]] + r[5])
    csv_bytes = ("\ufeff" + buf.getvalue()).encode("utf-8")
    safe_name = "".join(c if c.isalnum() or c in "-_" else "_" for c in title)[:50]
    return Response(
        csv_bytes,
        status=200,
        headers={
            "Content-Type": "text/csv; charset=utf-8",
            "Content-Disposition": f'attachment; filename="{safe_name}_wortliste.csv"',
            "Cache-Control": "no-store",
        },
    )
