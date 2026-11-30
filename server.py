"""
KorpusStudio – Lokaler Webserver (Python Standardbibliothek).
Start: python server.py   (Standard: http://127.0.0.1:8765)
"""

import base64
import csv
import io
import json
import mimetypes
import os
import sys
import threading
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from corpus_engine import (
    analyze_dracor_play,
    analyze_gutenberg_book,
    analyze_plain_text,
    analyze_textgrid_work,
    analyze_uploaded_file,
    analyze_wikisource_page,
    get_dracor_catalog,
    get_library_catalog,
    load_duerrenmatt_preset,
    search_books,
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")
PORT = int(os.environ.get("KORPUS_PORT", "8765"))


class KorpusHandler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        sys.stdout.write(f"[KorpusStudio] {self.address_string()} - {fmt % args}\n")
        sys.stdout.flush()

    def _send_json(self, obj, status=200):
        data = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _send_file(self, filepath):
        if not os.path.isfile(filepath):
            self.send_error(404, "Not Found")
            return
        ctype, _ = mimetypes.guess_type(filepath)
        if not ctype:
            ctype = "application/octet-stream"
        if ctype.startswith("text/") or ctype in ("application/javascript", "application/json"):
            ctype += "; charset=utf-8"
        with open(filepath, "rb") as f:
            raw = f.read()
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        qs = urllib.parse.parse_qs(parsed.query)

        if path == "/" or path == "/index.html":
            return self._send_file(os.path.join(STATIC_DIR, "index.html"))

        if path.startswith("/static/"):
            rel = os.path.normpath(path[len("/static/"):]).lstrip("\\/")
            full = os.path.join(STATIC_DIR, rel)
            if os.path.commonpath([STATIC_DIR, full]) == STATIC_DIR:
                return self._send_file(full)
            return self.send_error(403, "Forbidden")

        if path == "/api/health":
            return self._send_json({
                "ok": True,
                "dracor_ger": len(get_dracor_catalog("ger")),
                "dracor_shake": len(get_dracor_catalog("shake")),
            })

        if path == "/api/library":
            try:
                return self._send_json(get_library_catalog())
            except Exception as e:
                return self._send_json({"error": str(e)}, status=500)

        if path == "/api/search":
            q = qs.get("q", [""])[0]
            try:
                hits = search_books(q)
                return self._send_json({"query": q, "results": hits})
            except Exception as e:
                return self._send_json({"error": str(e), "results": []}, status=500)

        if path == "/api/analyze":
            source = qs.get("source", ["preset"])[0]
            doc_id = qs.get("id", ["duerrenmatt-besuch"])[0]
            corpus = qs.get("corpus", ["ger"])[0]
            title_hint = qs.get("title", [""])[0]
            author_hint = qs.get("author", [""])[0]
            try:
                if source == "preset":
                    res = load_duerrenmatt_preset()
                    if not res:
                        return self._send_json({"error": "Referenzanalyse nicht gefunden."}, status=404)
                    return self._send_json(res)
                elif source == "dracor":
                    return self._send_json(analyze_dracor_play(doc_id, corpus=corpus))
                elif source == "textgrid":
                    return self._send_json(analyze_textgrid_work(doc_id, fallback_title=title_hint, fallback_author=author_hint))
                elif source == "gutenberg":
                    return self._send_json(analyze_gutenberg_book(doc_id, fallback_title=title_hint, fallback_author=author_hint))
                elif source == "wikisource":
                    return self._send_json(analyze_wikisource_page(doc_id, lang=corpus if corpus in ("de", "en", "fr") else "de"))
                else:
                    return self._send_json({"error": f"Unbekannte Quelle: {source}"}, status=400)
            except Exception as e:
                return self._send_json({"error": f"Analyse fehlgeschlagen: {e}"}, status=500)

        return self.send_error(404, "Not Found")

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        length = int(self.headers.get("Content-Length", "0"))
        if length > 40 * 1024 * 1024:
            return self._send_json({"error": "Datei zu gross (Limit: 40 MB)."}, status=413)
        raw_body = self.rfile.read(length)

        try:
            body = json.loads(raw_body.decode("utf-8"))
        except Exception:
            return self._send_json({"error": "Ungültige JSON-Anfrage."}, status=400)

        if path == "/api/analyze-text":
            text = body.get("text", "")
            title = body.get("title", "Eigener Text").strip() or "Eigener Text"
            author = body.get("author", "Eigene Eingabe").strip() or "Eigene Eingabe"
            if len(text.strip()) < 20:
                return self._send_json({"error": "Bitte mindestens einige Sätze Text eingeben."}, status=400)
            try:
                return self._send_json(analyze_plain_text(text=text, title=title, author=author, source="Direkte Texteingabe"))
            except Exception as e:
                return self._send_json({"error": str(e)}, status=500)

        if path == "/api/analyze-file":
            filename = body.get("filename", "dokument.txt")
            b64 = body.get("content_base64", "")
            title = body.get("title", "").strip()
            author = body.get("author", "").strip()
            try:
                raw_bytes = base64.b64decode(b64)
                res = analyze_uploaded_file(filename, raw_bytes, title_override=title, author_override=author)
                return self._send_json(res)
            except Exception as e:
                return self._send_json({"error": f"Fehler beim Einlesen von {filename}: {e}"}, status=500)

        if path == "/api/export-csv":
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
            self.send_response(200)
            self.send_header("Content-Type", "text/csv; charset=utf-8")
            self.send_header("Content-Disposition", f'attachment; filename="{safe_name}_wortliste.csv"')
            self.send_header("Content-Length", str(len(csv_bytes)))
            self.end_headers()
            self.wfile.write(csv_bytes)
            return

        return self.send_error(404, "Not Found")


def _preload():
    get_dracor_catalog("ger")
    get_dracor_catalog("shake")


def main():
    threading.Thread(target=_preload, daemon=True).start()
    load_duerrenmatt_preset()
    server = ThreadingHTTPServer(("127.0.0.1", PORT), KorpusHandler)
    print(f"KorpusStudio läuft auf http://127.0.0.1:{PORT}")
    sys.stdout.flush()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
