"""
KorpusStudio – Erweiterte Korpuslinguistik-Engine für literarische Texte.
Legale offene Quellen & lokale Uploads:
  - Referenzanalyse: Friedrich Dürrenmatt – Der Besuch der alten Dame (Diogenes 1980)
  - DraCor (European Drama Corpora: 790 dt. Dramen, 37 Shakespeare, 753 engl. Dramen, 1'940 franz. Dramen)
  - TextGrid Repository (50'000+ deutsche Werke: Romane, Novellen, Jules Verne DE, Dumas, Stevenson, Kafka, Fontane)
  - Project Gutenberg (75'000+ Weltklassiker via Gutendex API + Open Library Index + Multi-Mirror-Download)
  - Wikisource (Deutsch, Englisch & Französisch)
  - Lokaler Datei-Upload: EPUB (mit Kapitel- & Metadaten-Parser), PDF, Word (.docx), TXT & Freitext
"""

import concurrent.futures
import io
import json
import math
import os
import posixpath
import re
import time
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter, defaultdict
from html import unescape

import requests

from german_pos import classify_word, detect_language

BASE_DIR = os.path.dirname(os.path.abspath(__file__))


def _resolve_preset_path() -> str:
    candidates = [
        os.path.join(BASE_DIR, "presets", "duerrenmatt_besuch.json"),
        os.path.join(os.getcwd(), "presets", "duerrenmatt_besuch.json"),
        os.path.join(os.path.dirname(BASE_DIR), "presets", "duerrenmatt_besuch.json"),
    ]
    for p in candidates:
        if os.path.exists(p):
            return p
    return candidates[0]


PRESET_PATH = _resolve_preset_path()

WORD_RE = re.compile(r"[A-Za-zÄÖÜäöüßÀ-ÿ]+(?:-[A-Za-zÄÖÜäöüßÀ-ÿ]+)*(?:['´`’][A-Za-zÄÖÜäöüßÀ-ÿ]+)?")
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) KorpusStudio/2.0 (KSH Educational Project)"}

PRONOUN_GROUPS_DE = {
    "Ich-Perspektive": {"ich", "mich", "mir", "mein", "meine", "meinen", "meinem", "meiner", "meines"},
    "Wir-Kollektiv": {"wir", "uns", "unser", "unsere", "unseren", "unserem", "unserer", "unseres", "unsre", "unsern"},
    "Distanz (Sie/Ihnen)": {"sie", "ihnen"},
    "Nähe (du/dich/dir)": {"du", "dich", "dir", "dein", "deine", "deinen", "deinem", "deiner", "deines"},
}
MODAL_GROUPS_DE = {
    "wollen": {"will", "willst", "wollen", "wollt", "wollte", "wollten"},
    "müssen": {"muss", "muß", "musst", "mußt", "müssen", "müsst", "müßt", "musste", "mußte", "mussten", "mußten", "müsste", "müßte", "müßten"},
    "können": {"kann", "kannst", "können", "könnt", "konnte", "konnten", "könnte", "könnten"},
    "sollen": {"soll", "sollst", "sollen", "sollt", "sollte", "sollten"},
    "dürfen": {"darf", "darfst", "dürfen", "dürft", "durfte", "durften", "dürfte", "dürften"},
}

PRONOUN_GROUPS_EN = {
    "I / my (Ich)": {"i", "me", "my", "mine", "myself"},
    "We / our (Wir)": {"we", "us", "our", "ours", "ourselves"},
    "You / thou (Du/Ihr)": {"you", "your", "yours", "thou", "thee", "thy", "thine", "ye"},
    "He / she (Er/Sie)": {"he", "him", "his", "she", "her", "hers"},
}
MODAL_GROUPS_EN = {
    "will / would": {"will", "would", "wilt", "wouldst"},
    "must / shall": {"must", "shall", "should", "shalt", "shouldst"},
    "can / could": {"can", "could", "canst"},
    "may / might": {"may", "might"},
}

# Curated school, adventure & world literature classics (100% verified live public-domain IDs!)
CURATED_CLASSICS = {
    "schullektueren": [
        {"source": "preset", "id": "duerrenmatt-besuch", "title": "Der Besuch der alten Dame", "author": "Friedrich Dürrenmatt", "year": "1956/1980", "genre": "Tragische Komödie", "badge": "Referenzwerk", "keywords": "güllen zachanassian ill milliarde"},
        {"source": "dracor", "corpus": "ger", "id": "goethe-faust-eine-tragoedie", "title": "Faust. Eine Tragödie (Faust I)", "author": "Johann Wolfgang von Goethe", "year": "1808", "genre": "Tragödie", "badge": "DraCor Drama"},
        {"source": "dracor", "corpus": "ger", "id": "buechner-woyzeck", "title": "Woyzeck", "author": "Georg Büchner", "year": "1837", "genre": "Dramenfragment", "badge": "DraCor Drama"},
        {"source": "dracor", "corpus": "ger", "id": "schiller-kabale-und-liebe", "title": "Kabale und Liebe", "author": "Friedrich Schiller", "year": "1784", "genre": "Bürgerliches Trauerspiel", "badge": "DraCor Drama"},
        {"source": "dracor", "corpus": "ger", "id": "lessing-nathan-der-weise", "title": "Nathan der Weise", "author": "Gotthold Ephraim Lessing", "year": "1779", "genre": "Dramatisches Gedicht", "badge": "DraCor Drama"},
        {"source": "dracor", "corpus": "ger", "id": "schiller-wilhelm-tell", "title": "Wilhelm Tell", "author": "Friedrich Schiller", "year": "1804", "genre": "Schauspiel", "badge": "DraCor Drama"},
        {"source": "dracor", "corpus": "ger", "id": "schiller-die-raeuber", "title": "Die Räuber", "author": "Friedrich Schiller", "year": "1781", "genre": "Schauspiel", "badge": "DraCor Drama"},
        {"source": "dracor", "corpus": "ger", "id": "lessing-emilia-galotti", "title": "Emilia Galotti", "author": "Gotthold Ephraim Lessing", "year": "1772", "genre": "Trauerspiel", "badge": "DraCor Drama"},
        {"source": "dracor", "corpus": "ger", "id": "kleist-der-zerbrochne-krug", "title": "Der zerbrochne Krug", "author": "Heinrich von Kleist", "year": "1808", "genre": "Lustspiel", "badge": "DraCor Drama"},
        {"source": "dracor", "corpus": "ger", "id": "wedekind-fruehlings-erwachen", "title": "Frühlings Erwachen", "author": "Frank Wedekind", "year": "1891", "genre": "Kindertragödie", "badge": "DraCor Drama"},
        {"source": "dracor", "corpus": "ger", "id": "buechner-dantons-tod", "title": "Dantons Tod", "author": "Georg Büchner", "year": "1835", "genre": "Drama", "badge": "DraCor Drama"},
        {"source": "dracor", "corpus": "ger", "id": "schiller-maria-stuart", "title": "Maria Stuart", "author": "Friedrich Schiller", "year": "1800", "genre": "Trauerspiel", "badge": "DraCor Drama"},
    ],
    "romane_novellen": [
        {"source": "textgrid", "id": "textgrid:4bnz0.0", "title": "Die Verwandlung", "author": "Franz Kafka", "year": "1915", "genre": "Erzählung", "badge": "TextGrid"},
        {"source": "wikisource", "corpus": "de", "id": "Kleider machen Leute", "title": "Kleider machen Leute", "author": "Gottfried Keller", "year": "1874", "genre": "Novelle (Schweiz)", "badge": "Wikisource DE"},
        {"source": "textgrid", "id": "textgrid:n18v.0", "title": "Effi Briest", "author": "Theodor Fontane", "year": "1895", "genre": "Roman", "badge": "TextGrid"},
        {"source": "textgrid", "id": "textgrid:w20r.0", "title": "Der Schimmelreiter", "author": "Theodor Storm", "year": "1888", "genre": "Novelle", "badge": "TextGrid"},
        {"source": "textgrid", "id": "textgrid:qbsg.0", "title": "Der Sandmann", "author": "E. T. A. Hoffmann", "year": "1816", "genre": "Kunstmärchen / Schauernovelle", "badge": "TextGrid"},
        {"source": "textgrid", "id": "textgrid:11h5q.0", "title": "Die Leiden des jungen Werthers", "author": "Johann Wolfgang von Goethe", "year": "1774", "genre": "Briefroman", "badge": "TextGrid"},
        {"source": "textgrid", "id": "textgrid:mg9g.0", "title": "Die Judenbuche", "author": "Annette von Droste-Hülshoff", "year": "1842", "genre": "Kriminalnovelle", "badge": "TextGrid"},
        {"source": "textgrid", "id": "textgrid:qs8j.0", "title": "Romeo und Julia auf dem Dorfe", "author": "Gottfried Keller", "year": "1856", "genre": "Novelle (Schweiz)", "badge": "TextGrid"},
        {"source": "textgrid", "id": "textgrid:qbv7.0", "title": "Das Fräulein von Scuderi", "author": "E. T. A. Hoffmann", "year": "1819", "genre": "Kriminalnovelle", "badge": "TextGrid"},
        {"source": "textgrid", "id": "textgrid:r378.0", "title": "Michael Kohlhaas", "author": "Heinrich von Kleist", "year": "1810", "genre": "Novelle", "badge": "TextGrid"},
        {"source": "textgrid", "id": "textgrid:4jqh5.0", "title": "Über infantile Sexualtheorien", "author": "Sigmund Freud", "year": "1908", "genre": "Abhandlung (DE)", "badge": "TextGrid"},
    ],
    "abenteuer_welt": [
        {"source": "textgrid", "id": "textgrid:4k801.0", "title": "Reise nach dem Mittelpunkt der Erde", "author": "Jules Verne", "year": "1864", "genre": "Abenteuer / Sci-Fi (DE)", "badge": "TextGrid DE", "keywords": "reise zum mittelpunkt der erde lidenbrock"},
        {"source": "textgrid", "id": "textgrid:wr8t.0", "title": "Von der Erde zum Mond", "author": "Jules Verne", "year": "1865", "genre": "Abenteuer / Sci-Fi (DE)", "badge": "TextGrid DE", "keywords": "reise zum mond barbicane"},
        {"source": "textgrid", "id": "textgrid:wr6h.0", "title": "Reise um den Mond", "author": "Jules Verne", "year": "1869", "genre": "Abenteuer / Sci-Fi (DE)", "badge": "TextGrid DE", "keywords": "mondreise"},
        {"source": "textgrid", "id": "textgrid:4gf19.0", "title": "Zwanzigtausend Meilen unter'm Meer", "author": "Jules Verne", "year": "1870", "genre": "Abenteuer / Sci-Fi (DE)", "badge": "TextGrid DE", "keywords": "20000 20'000 meilen unter dem meer nemo nautilus"},
        {"source": "gutenberg", "id": "103", "title": "Around the World in Eighty Days", "author": "Jules Verne", "year": "1872", "genre": "Adventure (EN)", "badge": "Gutenberg", "keywords": "in 80 tagen um die welt phileas fogg"},
        {"source": "gutenberg", "id": "2701", "title": "Moby-Dick; or, The Whale", "author": "Herman Melville", "year": "1851", "genre": "Adventure Novel (EN)", "badge": "Gutenberg", "keywords": "moby dick wal ahab ishmael"},
        {"source": "textgrid", "id": "textgrid:4kc02.0", "title": "Die Schatzinsel", "author": "Robert Louis Stevenson", "year": "1883", "genre": "Abenteuerroman (DE)", "badge": "TextGrid DE", "keywords": "treasure island piraten silver"},
        {"source": "textgrid", "id": "textgrid:4jpn0.0", "title": "Der Graf von Monte Christo", "author": "Alexandre Dumas", "year": "1844", "genre": "Abenteuerroman (DE)", "badge": "TextGrid DE", "keywords": "monte cristo dantes"},
        {"source": "textgrid", "id": "textgrid:qhzj.0", "title": "Odyssee", "author": "Homer", "year": "ca. 800 v. Chr.", "genre": "Epos (DE · Voß)", "badge": "TextGrid DE", "keywords": "odysseus antike"},
        {"source": "dracor", "corpus": "shake", "id": "hamlet", "title": "Hamlet", "author": "William Shakespeare", "year": "1603", "genre": "Tragedy (EN)", "badge": "Shakespeare"},
        {"source": "dracor", "corpus": "shake", "id": "romeo-and-juliet", "title": "Romeo and Juliet", "author": "William Shakespeare", "year": "1597", "genre": "Tragedy (EN)", "badge": "Shakespeare"},
        {"source": "dracor", "corpus": "shake", "id": "macbeth", "title": "Macbeth", "author": "William Shakespeare", "year": "1606", "genre": "Tragedy (EN)", "badge": "Shakespeare"},
        {"source": "gutenberg", "id": "84", "title": "Frankenstein; Or, The Modern Prometheus", "author": "Mary Wollstonecraft Shelley", "year": "1818", "genre": "Gothic / Sci-Fi (EN)", "badge": "Gutenberg"},
        {"source": "gutenberg", "id": "345", "title": "Dracula", "author": "Bram Stoker", "year": "1897", "genre": "Gothic Novel (EN)", "badge": "Gutenberg"},
        {"source": "gutenberg", "id": "1661", "title": "The Adventures of Sherlock Holmes", "author": "Arthur Conan Doyle", "year": "1892", "genre": "Detective Stories (EN)", "badge": "Gutenberg"},
        {"source": "gutenberg", "id": "174", "title": "The Picture of Dorian Gray", "author": "Oscar Wilde", "year": "1890", "genre": "Novel (EN)", "badge": "Gutenberg", "keywords": "das bildnis des dorian gray"},
        {"source": "gutenberg", "id": "1342", "title": "Pride and Prejudice", "author": "Jane Austen", "year": "1813", "genre": "Novel (EN)", "badge": "Gutenberg", "keywords": "stolz und vorurteil"},
        {"source": "gutenberg", "id": "76", "title": "Adventures of Huckleberry Finn", "author": "Mark Twain", "year": "1884", "genre": "Adventure (EN)", "badge": "Gutenberg"},
        {"source": "gutenberg", "id": "11", "title": "Alice's Adventures in Wonderland", "author": "Lewis Carroll", "year": "1865", "genre": "Fantasy (EN)", "badge": "Gutenberg", "keywords": "alice im wunderland"},
        {"source": "gutenberg", "id": "996", "title": "Don Quixote", "author": "Miguel de Cervantes", "year": "1605", "genre": "World Classic (EN)", "badge": "Gutenberg"},
    ],
}

# In-memory caches
_dracor_cache = {}
_analysis_cache = {}
_search_cache = {}
_preset_cache = None


def load_duerrenmatt_preset():
    global _preset_cache
    path = _resolve_preset_path()
    if _preset_cache is None and os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            _preset_cache = json.load(f)
        _preset_cache["lang"] = "de"
        _attach_grammar_curves(_preset_cache, "de")
    return _preset_cache


def _attach_grammar_curves(result: dict, lang: str = "de"):
    if "grammar" in result:
        return
    secs = result.get("sections", [])
    n_sec = len(secs)
    if n_sec == 0:
        result["grammar"] = {"pronouns": [], "modals": []}
        return
    sec_totals = [max(1, s["tokens"]) for s in secs]
    by_low = {w[1]: w for w in result.get("words", [])}

    p_groups = PRONOUN_GROUPS_EN if lang == "en" else PRONOUN_GROUPS_DE
    m_groups = MODAL_GROUPS_EN if lang == "en" else MODAL_GROUPS_DE

    pron_out = []
    for label, vocab in p_groups.items():
        abs_arr = [0] * n_sec
        for w in vocab:
            rec = by_low.get(w)
            if rec:
                for i in range(n_sec):
                    abs_arr[i] += rec[5][i]
        rel_arr = [round(abs_arr[i] / sec_totals[i] * 1000, 2) for i in range(n_sec)]
        pron_out.append({"label": label, "abs": abs_arr, "rel": rel_arr, "total": sum(abs_arr)})

    mod_out = []
    for label, vocab in m_groups.items():
        abs_arr = [0] * n_sec
        for w in vocab:
            rec = by_low.get(w)
            if rec:
                for i in range(n_sec):
                    abs_arr[i] += rec[5][i]
        rel_arr = [round(abs_arr[i] / sec_totals[i] * 1000, 2) for i in range(n_sec)]
        mod_out.append({"label": label, "abs": abs_arr, "rel": rel_arr, "total": sum(abs_arr)})

    result["grammar"] = {"pronouns": pron_out, "modals": mod_out}


def tokenize(text: str):
    return [t.replace("´", "'").replace("’", "'").replace("`", "'") for t in WORD_RE.findall(text)]


def ll_g2(o1: int, n1: int, o2: int, n2: int) -> float:
    if n1 <= 0 or n2 <= 0 or (o1 + o2) <= 0:
        return 0.0
    e1 = n1 * (o1 + o2) / (n1 + n2)
    e2 = n2 * (o1 + o2) / (n1 + n2)
    val = 0.0
    if o1 > 0 and e1 > 0:
        val += o1 * math.log(o1 / e1)
    if o2 > 0 and e2 > 0:
        val += o2 * math.log(o2 / e2)
    return 2.0 * val


def _linear_fit(xs: list[float], ys: list[float]) -> tuple[float, float]:
    n = len(xs)
    if n < 2:
        return 0.0, 0.0
    mx = sum(xs) / n
    my = sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    if sxx == 0:
        return 0.0, 0.0
    slope = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx
    intercept = my - slope * mx
    ss_tot = sum((y - my) ** 2 for y in ys)
    ss_res = sum((y - (slope * x + intercept)) ** 2 for x, y in zip(xs, ys))
    r2 = 1.0 - (ss_res / ss_tot) if ss_tot > 0 else 0.0
    return -slope, r2


def compute_zipf(counts_desc: list[int]) -> dict:
    if len(counts_desc) < 10:
        return {"alpha_all": 0.0, "r2_all": 0.0, "alpha_core": 0.0, "r2_core": 0.0}
    lr = [math.log10(i + 1) for i in range(len(counts_desc))]
    lf = [math.log10(max(1, c)) for c in counts_desc]
    a_all, r2_all = _linear_fit(lr, lf)
    k = min(1000, len(counts_desc))
    a_core, r2_core = _linear_fit(lr[:k], lf[:k])
    return {
        "alpha_all": round(float(a_all), 3),
        "r2_all": round(float(r2_all), 4),
        "alpha_core": round(float(a_core), 3),
        "r2_core": round(float(r2_core), 4),
    }


def analyze_structured_corpus(
    meta: dict,
    sections_input: list[dict],
    speakers_dialog: dict = None,
    replik_counts: dict = None,
    utterances_dialog: list[str] = None,
    utterances_stage: list[str] = None,
) -> dict:
    n_sec = len(sections_input)
    cnt_total = Counter()
    cnt_dialog = Counter()
    cnt_stage = Counter()
    cnt_sec = [Counter() for _ in range(n_sec)]
    surf_forms = defaultdict(Counter)
    cap_counts = Counter()

    sec_meta = []
    total_dialog_toks = 0
    total_stage_toks = 0

    for i, sec in enumerate(sections_input):
        d_toks = tokenize(sec.get("dialog_text", ""))
        s_toks = tokenize(sec.get("stage_text", ""))
        total_dialog_toks += len(d_toks)
        total_stage_toks += len(s_toks)

        for w in d_toks:
            wl = w.lower()
            cnt_total[wl] += 1
            cnt_dialog[wl] += 1
            cnt_sec[i][wl] += 1
            surf_forms[wl][w] += 1
            if w[0].isupper():
                cap_counts[wl] += 1

        for w in s_toks:
            wl = w.lower()
            cnt_total[wl] += 1
            cnt_stage[wl] += 1
            cnt_sec[i][wl] += 1
            surf_forms[wl][w] += 1
            if w[0].isupper():
                cap_counts[wl] += 1

        sec_meta.append({
            "label": sec["label"],
            "tokens": len(d_toks) + len(s_toks),
            "dialog": len(d_toks),
            "stage": len(s_toks),
            "types": len(cnt_sec[i]),
        })

    N = sum(cnt_total.values())
    if N == 0:
        raise ValueError("Kein auswertbarer Text gefunden.")

    lang = detect_language(cnt_total)

    pos_tok = Counter()
    sub_tok = Counter()
    pos_types = Counter()
    pos_by_word = {}
    disp_by_word = {}
    words_compact = []

    for wl, tot in cnt_total.most_common():
        forms = surf_forms[wl]
        low_c = forms.get(wl, 0)
        cap_ratio = cap_counts[wl] / tot if tot else 0.0

        if lang == "de" and wl == "sie" and forms.get("Sie", 0) > 0 and low_c > 0:
            disp = "Sie / sie"
        elif lang == "de" and wl == "ihr" and forms.get("Ihr", 0) > 0 and low_c > 0:
            disp = "ihr / Ihr"
        elif lang == "de" and wl == "ihnen" and forms.get("Ihnen", 0) > 0 and low_c > 0:
            disp = "Ihnen / ihnen"
        elif wl in ("er", "aber", "und", "die", "der", "das", "ich", "wir", "du", "es", "the", "and", "of", "to"):
            disp = wl
        else:
            caps = [(k, v) for k, v in forms.items() if k != wl]
            if caps and (low_c == 0 or max(caps, key=lambda x: x[1])[1] > low_c * 1.8):
                disp = max(caps, key=lambda x: x[1])[0]
            else:
                disp = wl

        major, sub = classify_word(wl, disp, cap_ratio=cap_ratio, lang=lang)
        pos_by_word[wl] = major
        disp_by_word[wl] = disp
        pos_tok[major] += tot
        sub_tok[sub] += tot
        pos_types[major] += 1
        sec_arr = [cnt_sec[i][wl] for i in range(n_sec)]
        words_compact.append([disp, wl, tot, cnt_dialog[wl], cnt_stage[wl], sec_arr, major, sub])

    content_tok = pos_tok["NOMEN"] + pos_tok["VERB"] + pos_tok["ADJEKTIV"]
    content_typ = pos_types["NOMEN"] + pos_types["VERB"] + pos_types["ADJEKTIV"]
    func_tok = N - content_tok
    n_types = len(words_compact)
    hapax = sum(1 for r in words_compact if r[2] == 1)
    avg_len = sum(len(r[1]) * r[2] for r in words_compact) / N

    keyness_by_section = {}
    if n_sec >= 2:
        for i in range(n_sec):
            n1 = sec_meta[i]["tokens"]
            n2 = N - n1
            rows = []
            for r in words_compact:
                if r[6] not in ("NOMEN", "VERB", "ADJEKTIV"):
                    continue
                o1 = r[5][i]
                if o1 < 3:
                    continue
                o2 = r[2] - o1
                if n1 > 0 and n2 > 0 and (o1 / n1) > (o2 / n2):
                    g2 = ll_g2(o1, n1, o2, n2)
                    if g2 >= 3.84:
                        rows.append({
                            "word": r[0], "act_count": o1, "other_count": o2,
                            "g2": round(g2, 2), "rel_act": round(o1 / n1 * 1000, 2)
                        })
            rows.sort(key=lambda x: -x["g2"])
            keyness_by_section[sec_meta[i]["label"]] = rows[:8]

    def extract_bigrams(text_list, top_k=20):
        bg = Counter()
        for t in text_list:
            for sent in re.split(r"[.!?;:\n]+", t):
                toks = [w.lower() for w in tokenize(sent)]
                for a, b in zip(toks, toks[1:]):
                    if pos_by_word.get(a) in ("NOMEN", "VERB", "ADJEKTIV") and pos_by_word.get(b) in ("NOMEN", "VERB", "ADJEKTIV"):
                        bg[(a, b)] += 1
        return [[f"{disp_by_word.get(a, a)} {disp_by_word.get(b, b)}", c] for (a, b), c in bg.most_common(top_k)]

    d_utts = utterances_dialog if utterances_dialog is not None else [s.get("dialog_text", "") for s in sections_input]
    s_utts = utterances_stage if utterances_stage is not None else [s.get("stage_text", "") for s in sections_input if s.get("stage_text")]
    bigrams_dialog = extract_bigrams(d_utts, 20)
    bigrams_stage = extract_bigrams(s_utts, 12) if s_utts else []

    speakers_out = []
    if speakers_dialog and total_dialog_toks > 0:
        for spk, sec_texts in speakers_dialog.items():
            sec_w = [len(tokenize(sec_texts[i])) for i in range(n_sec)]
            tot_w = sum(sec_w)
            if tot_w == 0:
                continue
            rep = (replik_counts or {}).get(spk, 1)
            speakers_out.append({
                "name": spk, "words": tot_w,
                "pct": round(tot_w / total_dialog_toks * 100, 2),
                "repliken": rep,
                "avg_replik": round(tot_w / rep, 1) if rep else 0,
                "by_section": sec_w,
            })
        speakers_out.sort(key=lambda x: -x["words"])

    default_motifs = [r[0] for r in words_compact if r[6] == "NOMEN" and len(r[1]) >= 4][:5]
    if len(default_motifs) < 4:
        default_motifs = [r[0] for r in words_compact if r[6] in ("NOMEN", "VERB", "ADJEKTIV")][:5]

    result = {
        "id": meta.get("id", "custom"),
        "title": meta.get("title", "Unbenanntes Werk"),
        "author": meta.get("author", "Unbekannt"),
        "year": meta.get("year", ""),
        "source": meta.get("source", "Eigener Text"),
        "genre": meta.get("genre", "Literarischer Text"),
        "lang": lang,
        "has_acts": meta.get("has_acts", False),
        "has_speakers": len(speakers_out) > 0,
        "section_labels": [s["label"] for s in sec_meta],
        "totals": {
            "tokens": N,
            "types": n_types,
            "ttr": round(n_types / N * 100, 2),
            "hapax": hapax,
            "hapax_pct": round(hapax / n_types * 100, 1) if n_types else 0,
            "avg_word_len": round(avg_len, 2),
            "dialog_tokens": total_dialog_toks,
            "stage_tokens": total_stage_toks,
            "repliken": sum((replik_counts or {}).values()),
        },
        "sections": sec_meta,
        "pos_summary": {
            "content_tokens": content_tok,
            "content_pct": round(content_tok / N * 100, 1),
            "content_types": content_typ,
            "content_types_pct": round(content_typ / n_types * 100, 1) if n_types else 0,
            "func_tokens": func_tok,
            "func_pct": round(func_tok / N * 100, 1),
            "by_major": {
                k: {
                    "tokens": pos_tok[k],
                    "pct": round(pos_tok[k] / N * 100, 2),
                    "types": pos_types[k],
                    "types_pct": round(pos_types[k] / n_types * 100, 2) if n_types else 0,
                } for k in ["NOMEN", "VERB", "ADJEKTIV", "PRONOMEN", "PARTIKEL", "HILFSVERB", "ZAHLWORT"]
            },
            "by_sub": {k: {"tokens": v, "pct": round(v / N * 100, 2)} for k, v in sub_tok.most_common()},
        },
        "speakers": speakers_out[:20],
        "bigrams": bigrams_dialog,
        "bigrams_stage": bigrams_stage,
        "keyness_by_section": keyness_by_section,
        "zipf": compute_zipf([r[2] for r in words_compact]),
        "default_motifs": default_motifs,
        "words": words_compact[:32000],
    }
    _attach_grammar_curves(result, lang)
    return result


# ==============================================================================
# MULTI-DRACOR (GER + SHAKE + ENG + FRE = 3,520+ PLAYS)
# ==============================================================================
def get_dracor_catalog(corpus: str = "ger") -> list[dict]:
    cached = _dracor_cache.get(corpus)
    if cached and (time.time() - cached["ts"] < 3600):
        return cached["plays"]
    try:
        r = requests.get(f"https://dracor.org/api/v1/corpora/{corpus}", headers=HEADERS, timeout=10)
        r.raise_for_status()
        data = r.json()
        badge_map = {
            "ger": "DraCor Drama (DE)",
            "shake": "Shakespeare (EN)",
            "eng": "DraCor Drama (EN)",
            "fre": "DraCor Drama (FR)",
        }
        plays = []
        for p in data.get("plays", []):
            authors = ", ".join(a.get("fullname", a.get("name", "")) for a in p.get("authors", []))
            plays.append({
                "source": "dracor",
                "corpus": corpus,
                "id": p["name"],
                "title": p.get("title", p["name"]),
                "subtitle": p.get("subtitle", ""),
                "author": authors,
                "year": str(p.get("yearNormalized", "") or ""),
                "words": p.get("wordCountText", 0),
                "speakers": p.get("numOfSpeakers", 0),
                "genre": badge_map.get(corpus, "DraCor"),
                "badge": badge_map.get(corpus, "DraCor"),
            })
        _dracor_cache[corpus] = {"ts": time.time(), "plays": plays}
        return plays
    except Exception as e:
        print(f"[DraCor:{corpus}] Catalog warning:", e)
        return cached["plays"] if cached else []


def get_library_catalog() -> dict:
    ger_all = get_dracor_catalog("ger")
    ger_top = sorted(ger_all, key=lambda p: (p.get("author", ""), p.get("title", "")))
    return {
        "schullektueren": CURATED_CLASSICS["schullektueren"],
        "romane_novellen": CURATED_CLASSICS["romane_novellen"],
        "abenteuer_welt": CURATED_CLASSICS["abenteuer_welt"],
        "weltliteratur": CURATED_CLASSICS["abenteuer_welt"],
        "dracor_ger_count": len(ger_all),
        "dracor_ger": ger_top[:400],
    }


def _extract_tei_text(elem) -> str:
    return " ".join("".join(elem.itertext()).split())


def analyze_dracor_play(slug: str, corpus: str = "ger") -> dict:
    cache_key = f"dracor:{corpus}:{slug}"
    if cache_key in _analysis_cache:
        return _analysis_cache[cache_key]

    url = f"https://dracor.org/api/v1/corpora/{corpus}/plays/{slug}/tei"
    r = requests.get(url, headers=HEADERS, timeout=20)
    r.raise_for_status()
    root = ET.fromstring(r.content)
    ns = {"t": "http://www.tei-c.org/ns/1.0"}

    title_el = root.find(".//t:titleStmt/t:title", ns)
    title = _extract_tei_text(title_el) if title_el is not None else slug
    authors = [_extract_tei_text(a) for a in root.findall(".//t:titleStmt/t:author", ns)]
    author = ", ".join(a for a in authors if a) or "Unbekannt"

    year = ""
    for p in get_dracor_catalog(corpus):
        if p["id"] == slug:
            year = p.get("year", "")
            if p.get("author"):
                author = p["author"]
            break

    body = root.find(".//t:text/t:body", ns)
    if body is None:
        raise ValueError("Kein Dramentext im TEI-Dokument gefunden.")

    top_divs = [d for d in body.findall("t:div", ns) if d.attrib.get("type") not in ("preface", "front", "dedication", "castList")]
    act_divs = [d for d in top_divs if d.attrib.get("type") == "act"]
    if len(act_divs) >= 2:
        divs, has_acts = act_divs, True
    elif 2 <= len(top_divs) <= 8:
        divs, has_acts = top_divs, True
    else:
        divs, has_acts = None, False

    def parse_element_stream(container):
        d_parts, s_parts, d_utts, s_utts = [], [], [], []
        spk_texts = defaultdict(list)
        spk_reps = Counter()
        for el in container.iter():
            tag = el.tag.split("}")[-1]
            if tag == "stage":
                st = _extract_tei_text(el)
                if st:
                    s_parts.append(st)
                    s_utts.append(st)
            elif tag == "sp":
                spk_el = el.find("t:speaker", ns)
                spk_name = _extract_tei_text(spk_el).rstrip(".: ") if spk_el is not None else ""
                if not spk_name:
                    spk_name = el.attrib.get("who", "UNBEKANNT").lstrip("#").replace("_", " ").upper()
                else:
                    spk_name = spk_name.upper()
                sp_chunks = []
                for child in el:
                    ctag = child.tag.split("}")[-1]
                    if ctag in ("speaker", "stage"):
                        continue
                    parts_c = []
                    if child.text:
                        parts_c.append(child.text)
                    for sub in child:
                        if sub.tag.split("}")[-1] != "stage":
                            parts_c.append(_extract_tei_text(sub))
                        if sub.tail:
                            parts_c.append(sub.tail)
                    sp_chunks.append(" ".join(parts_c))
                utxt = " ".join(" ".join(sp_chunks).split())
                if utxt:
                    d_parts.append(utxt)
                    d_utts.append(utxt)
                    spk_texts[spk_name].append(utxt)
                    spk_reps[spk_name] += 1
        return " ".join(d_parts), " ".join(s_parts), d_utts, s_utts, spk_texts, spk_reps

    sections_in = []
    all_spk_texts = {}
    all_spk_reps = Counter()
    all_d_utts, all_s_utts = [], []

    if divs:
        n_s = len(divs)
        for idx, d in enumerate(divs):
            head_el = d.find("t:head", ns)
            lbl = _extract_tei_text(head_el) if head_el is not None else f"Akt {idx + 1}"
            if len(lbl) > 24:
                lbl = f"Akt {idx + 1}"
            dt, st, du, su, spt, spr = parse_element_stream(d)
            sections_in.append({"label": lbl, "dialog_text": dt, "stage_text": st})
            all_d_utts.extend(du)
            all_s_utts.extend(su)
            for k, v in spr.items():
                all_spk_reps[k] += v
            for k, v in spt.items():
                if k not in all_spk_texts:
                    all_spk_texts[k] = [""] * n_s
                all_spk_texts[k][idx] = " ".join(v)
    else:
        _, _, _, su, _, _ = parse_element_stream(body)
        n_s = 5
        all_sps = body.findall(".//t:sp", ns)
        chunk_sz = max(1, math.ceil(len(all_sps) / n_s))
        for idx in range(n_s):
            sub_sps = all_sps[idx * chunk_sz:(idx + 1) * chunk_sz]
            d_list = []
            for el in sub_sps:
                spk_el = el.find("t:speaker", ns)
                spk_name = (_extract_tei_text(spk_el).rstrip(".: ").upper() if spk_el is not None else el.attrib.get("who", "UNBEKANNT").lstrip("#").upper())
                sp_chunks = [_extract_tei_text(child) for child in el if child.tag.split("}")[-1] not in ("speaker", "stage")]
                utxt = " ".join(" ".join(sp_chunks).split())
                if utxt:
                    d_list.append(utxt)
                    all_d_utts.append(utxt)
                    if spk_name not in all_spk_texts:
                        all_spk_texts[spk_name] = [""] * n_s
                    all_spk_texts[spk_name][idx] += " " + utxt
                    all_spk_reps[spk_name] += 1
            st_chunk = " ".join(su[idx * max(1, len(su) // n_s):(idx + 1) * max(1, len(su) // n_s)]) if idx < n_s - 1 else " ".join(su[idx * max(1, len(su) // n_s):])
            sections_in.append({"label": f"Abschnitt {idx + 1}", "dialog_text": " ".join(d_list), "stage_text": st_chunk})
        all_s_utts = su

    result = analyze_structured_corpus(
        meta={
            "id": f"dracor:{corpus}:{slug}",
            "title": title,
            "author": author,
            "year": year,
            "source": f"DraCor ({corpus.upper()}) · TEI-XML Live",
            "genre": "Drama",
            "has_acts": has_acts,
        },
        sections_input=sections_in,
        speakers_dialog=all_spk_texts,
        replik_counts=dict(all_spk_reps),
        utterances_dialog=all_d_utts,
        utterances_stage=all_s_utts,
    )
    _analysis_cache[cache_key] = result
    return result


# ==============================================================================
# TEXTGRID REPOSITORY (50,000+ GERMAN LITERARY WORKS!)
# ==============================================================================
def search_textgrid(query: str, limit: int = 8) -> list[dict]:
    try:
        r = requests.get(
            "https://textgridlab.org/1.0/tgsearch-public/search",
            params={"q": query, "filter": "format:text/xml", "limit": limit * 2},
            headers=HEADERS,
            timeout=7,
        )
        if r.status_code != 200:
            return []
        root = ET.fromstring(r.content)
        ns = {
            "tgs": "http://www.textgrid.info/namespaces/middleware/tgsearch",
            "m": "http://textgrid.info/namespaces/metadata/core/2010",
        }
        seen_titles = set()
        q_toks = [t for t in re.split(r"[\s\-]+", query.lower().strip()) if len(t) >= 3]
        hits = []
        for res in root.findall(".//tgs:result", ns):
            uri = res.findtext(".//m:textgridUri", "", ns).strip()
            title = res.findtext(".//m:title", "", ns).strip()
            author = res.attrib.get("author", "").strip()
            if not uri or not title:
                continue
            if title.startswith(("Biographie:", "Inhaltsverzeichnis", "Vorwort", "Personen")):
                continue
            hay = f"{title} {author}".lower()
            if q_toks and not any(t in hay for t in q_toks):
                continue
            dedup_key = (title.lower(), author.lower())
            if dedup_key in seen_titles:
                continue
            seen_titles.add(dedup_key)
            hits.append({
                "source": "textgrid",
                "id": uri,
                "title": title,
                "author": author or "TextGrid Digitale Bibliothek",
                "year": "",
                "genre": "Digitale Bibliothek (DE)",
                "badge": "TextGrid",
            })
            if len(hits) >= limit:
                break
        return hits
    except Exception as e:
        print("[TextGrid] Search warning:", e)
        return []


def analyze_textgrid_work(uri: str, fallback_title: str = "", fallback_author: str = "") -> dict:
    cache_key = f"textgrid:{uri}"
    if cache_key in _analysis_cache:
        return _analysis_cache[cache_key]

    r = requests.get(f"https://textgridlab.org/1.0/tgcrud-public/rest/{uri}/data", headers=HEADERS, timeout=20)
    r.raise_for_status()
    root = ET.fromstring(r.content)

    # Prefer the clean title/author from search/library if provided; else extract from TEI header
    title = fallback_title or ""
    author = fallback_author or ""
    for el in root.iter():
        tag = el.tag.split("}")[-1]
        if tag == "title" and el.text and el.text.strip() and not title:
            title = el.text.strip()
        elif tag == "author" and el.text and el.text.strip() and not author:
            author = el.text.strip()
        elif tag in ("body", "text"):
            break
    title = title or uri
    author = author or "TextGrid Digitale Bibliothek"

    # Find <body>, or fallback directly to <text> (used by Kolimo+ TEI files like Freud!)
    body = None
    text_el = None
    for el in root.iter():
        tag = el.tag.split("}")[-1]
        if tag == "body":
            body = el
            break
        elif tag == "text" and text_el is None:
            text_el = el
    if body is None:
        body = text_el
    if body is None:
        raise ValueError("Kein Textinhalt im TextGrid-Dokument gefunden.")

    # Extract paragraphs/lines cleanly (inserting spaces between elements so words never glue together!)
    def clean_elem_text(node) -> str:
        chunks = []
        for el in node.iter():
            tag = el.tag.split("}")[-1]
            if tag in ("note", "fw", "pb"):
                continue
            if el.text and el.text.strip():
                chunks.append(el.text.strip())
            if el.tail and el.tail.strip():
                chunks.append(el.tail.strip())
        return " ".join(chunks)

    # Check if top-level chapter/act divs exist
    divs = [c for c in body if c.tag.split("}")[-1] == "div"]
    # Unwrap single outer wrapper div if needed
    while len(divs) == 1:
        inner = [c for c in divs[0] if c.tag.split("}")[-1] == "div"]
        if len(inner) >= 2:
            divs = inner
        else:
            break

    if 2 <= len(divs) <= 8:
        sections_in = []
        for idx, d in enumerate(divs):
            head_txt = f"Teil {idx + 1}"
            for ch in d:
                if ch.tag.split("}")[-1] == "head":
                    ht = _extract_tei_text(ch)
                    if ht and len(ht) <= 28:
                        head_txt = ht
                    break
            txt = clean_elem_text(d)
            if len(tokenize(txt)) >= 15:
                sections_in.append({"label": head_txt, "dialog_text": txt, "stage_text": ""})
        if len(sections_in) >= 2:
            res = analyze_structured_corpus(
                meta={
                    "id": cache_key, "title": title, "author": author, "year": "",
                    "source": "TextGrid Repository · Digitale Bibliothek (TEI-XML Live)",
                    "genre": "Literarischer Volltext (DE)", "has_acts": False,
                },
                sections_input=sections_in,
            )
            _analysis_cache[cache_key] = res
            return res

    full_text = clean_elem_text(body)
    res = analyze_plain_text(
        text=full_text, title=title, author=author,
        source="TextGrid Repository · Digitale Bibliothek (TEI-XML Live)",
        genre="Literarischer Volltext (DE)", doc_id=cache_key,
    )
    _analysis_cache[cache_key] = res
    return res


# ==============================================================================
# PROJECT GUTENBERG (75,000+ BOOKS VIA GUTENDEX + OPEN LIBRARY + MULTI-MIRROR)
# ==============================================================================
def search_gutendex(query: str, limit: int = 8) -> list[dict]:
    try:
        r = requests.get(
            "https://gutendex.com/books",
            params={"search": query},
            headers=HEADERS,
            timeout=2.5,
        )
        if r.status_code != 200:
            return []
        hits = []
        lang_labels = {"de": "DE", "en": "EN", "fr": "FR", "es": "ES", "it": "IT"}
        for b in r.json().get("results", []):
            bid = b.get("id")
            title = (b.get("title") or "").strip()
            if not bid or not title:
                continue
            authors = ", ".join(a.get("name", "") for a in b.get("authors", []) if a.get("name"))
            langs = b.get("languages") or []
            lang_code = langs[0].lower() if langs else ""
            l_lbl = lang_labels.get(lang_code, lang_code.upper()) if lang_code else ""
            hits.append({
                "source": "gutenberg",
                "id": str(bid),
                "title": title[:110],
                "author": authors or "Project Gutenberg",
                "year": "",
                "genre": f"Project Gutenberg ({l_lbl})" if l_lbl else "Project Gutenberg",
                "badge": f"Gutenberg {l_lbl}".strip(),
                "_lang_prio": 0 if lang_code == "de" else (1 if lang_code == "en" else 2),
                "_dl": b.get("download_count", 0),
            })
        hits.sort(key=lambda x: (x["_lang_prio"], -x["_dl"]))
        out = []
        for h in hits[:limit]:
            h.pop("_lang_prio", None)
            h.pop("_dl", None)
            out.append(h)
        return out
    except Exception:
        return []


def search_openlibrary_gutenberg(query: str, limit: int = 6) -> list[dict]:
    """Fast global fallback index mapping public-domain titles directly to Project Gutenberg IDs."""
    try:
        r = requests.get(
            "https://openlibrary.org/search.json",
            params={
                "q": query,
                "fields": "title,author_name,first_publish_year,id_project_gutenberg,ebook_access",
                "limit": 12,
            },
            headers=HEADERS,
            timeout=5,
        )
        if r.status_code != 200:
            return []
        hits = []
        seen_ids = set()
        for d in r.json().get("docs", []):
            pg_ids = d.get("id_project_gutenberg") or []
            if not pg_ids:
                continue
            bid = re.sub(r"[^0-9]", "", str(pg_ids[-1]))
            if not bid or bid in seen_ids:
                continue
            seen_ids.add(bid)
            title = (d.get("title") or "").strip()
            author = ", ".join((d.get("author_name") or [])[:2]) or "Project Gutenberg"
            yr = str(d.get("first_publish_year") or "")
            hits.append({
                "source": "gutenberg",
                "id": bid,
                "title": title[:110],
                "author": author,
                "year": yr,
                "genre": "Project Gutenberg · Open Library",
                "badge": "Gutenberg",
            })
            if len(hits) >= limit:
                break
        return hits
    except Exception:
        return []


def _pg_mirror_dir(bid: str) -> str:
    if len(bid) == 1:
        return f"0/{bid}"
    return "/".join(list(bid[:-1])) + f"/{bid}"


def analyze_gutenberg_book(book_id: str, fallback_title: str = "", fallback_author: str = "") -> dict:
    cache_key = f"gutenberg:{book_id}"
    if cache_key in _analysis_cache:
        return _analysis_cache[cache_key]

    bid = re.sub(r"[^0-9]", "", str(book_id))
    pdir = _pg_mirror_dir(bid)
    urls = [
        (f"https://mirror.csclub.uwaterloo.ca/gutenberg/{pdir}/{bid}-0.txt", 8),
        (f"https://www.mirrorservice.org/sites/ftp.ibiblio.org/pub/docs/books/gutenberg/{pdir}/{bid}-0.txt", 8),
        (f"https://mirror.csclub.uwaterloo.ca/gutenberg/{pdir}/{bid}.txt", 8),
        (f"https://www.mirrorservice.org/sites/ftp.ibiblio.org/pub/docs/books/gutenberg/{pdir}/{bid}.txt", 8),
        (f"https://www.mirrorservice.org/sites/ftp.ibiblio.org/pub/docs/books/gutenberg/{pdir}/{bid}-8.txt", 8),
        (f"https://gutenberg.pglaf.org/cache/epub/{bid}/pg{bid}.txt", 12),
        (f"https://www.gutenberg.org/cache/epub/{bid}/pg{bid}.txt", 8),
    ]
    raw_text = None
    for u, t_out in urls:
        try:
            r = requests.get(u, headers=HEADERS, timeout=t_out)
            if r.status_code == 200 and len(r.content) > 500 and b"<html" not in r.content[:400].lower():
                raw_text = r.content.decode("utf-8", errors="replace") if not u.endswith("-8.txt") else r.content.decode("latin-1", errors="replace")
                break
        except Exception:
            continue
    if not raw_text:
        raise ValueError(f"Project-Gutenberg-Buch #{bid} konnte momentan nicht geladen werden.")

    # Strip standard Project Gutenberg header & footer
    m_start = re.search(r"\*\*\*\s*START OF (?:THE|THIS) PROJECT GUTENBERG.*?\*\*\*", raw_text, re.I)
    m_end = re.search(r"\*\*\*\s*END OF (?:THE|THIS) PROJECT GUTENBERG", raw_text, re.I)
    header_part = raw_text[:m_start.start()] if m_start else raw_text[:2000]
    body_text = raw_text[m_start.end():m_end.start() if m_end else len(raw_text)] if m_start else raw_text

    title = fallback_title
    author = fallback_author
    if not title:
        mt = re.search(r"^Title:\s*(.+)$", header_part, re.M)
        title = mt.group(1).strip() if mt else f"Project Gutenberg #{bid}"
    if not author:
        ma = re.search(r"^Author:\s*(.+)$", header_part, re.M)
        author = ma.group(1).strip() if ma else "Project Gutenberg"

    res = analyze_plain_text(
        text=body_text, title=title, author=author,
        source=f"Project Gutenberg (#{bid})", genre="Klassiker (Volltext)", doc_id=cache_key,
    )
    _analysis_cache[cache_key] = res
    return res


# ==============================================================================
# WIKISOURCE (DE + EN + FR)
# ==============================================================================
def _strip_html(html_str: str) -> str:
    s = re.sub(r"<(script|style|table|sup)[^>]*>.*?</\1>", " ", html_str, flags=re.S | re.I)
    s = re.sub(r"<div[^>]*class=\"[^\"]*(ws-header|navbox|toc|printfooter|mw-editsection)[^\"]*\"[^>]*>.*?</div>", " ", s, flags=re.S | re.I)
    s = re.sub(r"<br\s*/?>|</p>|</div>|</h[1-6]>", "\n", s, flags=re.I)
    s = re.sub(r"<[^>]+>", " ", s)
    s = unescape(s)
    s = re.sub(r"\[\d+\]", "", s)
    return "\n".join(line.strip() for line in s.splitlines() if line.strip())


def search_wikisource(query: str, lang: str = "de", limit: int = 4) -> list[dict]:
    if lang not in ("de", "en", "fr"):
        lang = "de"
    try:
        r = requests.get(
            f"https://{lang}.wikisource.org/w/api.php",
            params={"action": "query", "list": "search", "srsearch": query, "srlimit": limit * 2, "format": "json"},
            headers=HEADERS,
            timeout=4.5,
        )
        if r.status_code != 200:
            return []
        skip_pfx = ("BLKÖ:", "ADB:", "Zedler:", "RE:", "Kategorie:", "Category:", "Index:", "Seite:", "Page:", "Author:", "Portal:", "Wikisource:")
        lbl_map = {"de": "Deutsche Wikisource", "en": "English Wikisource", "fr": "Wikisource (FR)"}
        hits = []
        for hit in r.json().get("query", {}).get("search", []):
            t = hit["title"]
            if any(t.startswith(pfx) for pfx in skip_pfx):
                continue
            if hit.get("wordcount", 0) < 120:
                continue
            hits.append({
                "source": "wikisource",
                "corpus": lang,
                "id": t,
                "title": t,
                "author": lbl_map[lang],
                "year": "",
                "genre": f"Volltext · Wikisource ({lang.upper()})",
                "words": hit.get("wordcount", 0),
                "badge": f"Wikisource {lang.upper()}",
            })
            if len(hits) >= limit:
                break
        return hits
    except Exception:
        return []


def analyze_wikisource_page(title: str, lang: str = "de") -> dict:
    if lang not in ("de", "en", "fr"):
        lang = "de"
    cache_key = f"wikisource:{lang}:{title}"
    if cache_key in _analysis_cache:
        return _analysis_cache[cache_key]

    lbl_map = {"de": "Deutsche Wikisource", "en": "English Wikisource", "fr": "Wikisource (FR)"}
    api = f"https://{lang}.wikisource.org/w/api.php"
    r = requests.get(api, params={
        "action": "parse", "page": title, "prop": "text|links|displaytitle",
        "redirects": "1", "format": "json"
    }, headers=HEADERS, timeout=15)
    r.raise_for_status()
    data = r.json()
    if "error" in data:
        raise ValueError(f"Wikisource-Seite «{title}» nicht gefunden.")

    parsed = data["parse"]
    resolved_title = parsed["title"]
    plain = _strip_html(parsed.get("text", {}).get("*", ""))

    if len(tokenize(plain)) < 400:
        sub_r = requests.get(api, params={
            "action": "query", "list": "allpages",
            "apprefix": resolved_title + "/", "aplimit": 16, "format": "json"
        }, headers=HEADERS, timeout=10).json()
        subpages = [p["title"] for p in sub_r.get("query", {}).get("allpages", [])]
        collected = []
        for sp in subpages[:12]:
            sr = requests.get(api, params={"action": "parse", "page": sp, "prop": "text", "redirects": "1", "format": "json"}, headers=HEADERS, timeout=10)
            if sr.status_code == 200 and "parse" in sr.json():
                stxt = _strip_html(sr.json()["parse"].get("text", {}).get("*", ""))
                if len(tokenize(stxt)) >= 60:
                    collected.append({"label": sp.split("/")[-1][:24], "dialog_text": stxt, "stage_text": ""})
        if collected:
            plain = "\n\n".join(c["dialog_text"] for c in collected)
            if 2 <= len(collected) <= 8:
                res = analyze_structured_corpus(
                    meta={"id": cache_key, "title": resolved_title, "author": lbl_map[lang], "year": "", "source": f"{lbl_map[lang]} (Live-Volltext)", "genre": "Literarischer Volltext", "has_acts": False},
                    sections_input=collected,
                )
                _analysis_cache[cache_key] = res
                return res

    res = analyze_plain_text(
        text=plain, title=resolved_title, author=lbl_map[lang],
        source=f"{lbl_map[lang]} (Live-Volltext)", genre="Literarischer Volltext", doc_id=cache_key,
    )
    _analysis_cache[cache_key] = res
    return res


# ==============================================================================
# COMBINED PARALLEL SEARCH (CURATED + DRACOR + TEXTGRID + GUTENBERG + WIKISOURCE)
# ==============================================================================
def search_books(query: str) -> list[dict]:
    q = query.strip()
    q_low = q.lower()
    results = []
    seen = set()

    def push(item):
        key = (item.get("source"), item.get("corpus", ""), str(item.get("id")))
        if key not in seen:
            seen.add(key)
            results.append(item)

    if not q_low:
        for grp in ("schullektueren", "romane_novellen", "abenteuer_welt"):
            for it in CURATED_CLASSICS[grp][:4]:
                push(dict(it))
        return results[:12]

    cached_s = _search_cache.get(q_low)
    if cached_s and (time.time() - cached_s["ts"] < 600):
        return cached_s["results"]

    tokens_q = [t for t in re.split(r"[\s\-]+", q_low) if t]

    # 1. Instant match against curated showcase classics (Dürrenmatt, Verne, Melville, Kafka, Goethe, Shakespeare...)
    for grp in ("schullektueren", "romane_novellen", "abenteuer_welt"):
        for it in CURATED_CLASSICS[grp]:
            hay = f"{it['title']} {it['author']} {it.get('genre','')} {it.get('keywords','')}".lower().replace("-", " ")
            if all(t in hay for t in tokens_q):
                push(dict(it))

    # 2. Fire all open-library APIs concurrently so total search stays ~1-2.5s!
    def _search_dracor_corpus(corpus: str):
        scored = []
        for p in get_dracor_catalog(corpus):
            title_l = p["title"].lower()
            author_l = p["author"].lower()
            hay = f"{title_l} {author_l} {p.get('subtitle','').lower()}".replace("-", " ")
            if all(t in hay for t in tokens_q):
                score = (100 if title_l == q_low else 50 if title_l.startswith(q_low) else 30 if q_low in title_l else 15)
                if corpus == "ger":
                    score += 18
                elif corpus == "shake":
                    score += 10
                score += min(15, (p.get("words") or 0) / 3000.0)
                scored.append((score, p))
        scored.sort(key=lambda x: -x[0])
        return scored[:4]

    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as ex:
        fut_dc_ger = ex.submit(_search_dracor_corpus, "ger")
        fut_dc_shk = ex.submit(_search_dracor_corpus, "shake")
        fut_dc_eng = ex.submit(_search_dracor_corpus, "eng")
        fut_dc_fre = ex.submit(_search_dracor_corpus, "fre")
        fut_tg = ex.submit(search_textgrid, q, 6)
        fut_gx = ex.submit(search_gutendex, q, 7)
        fut_ol = ex.submit(search_openlibrary_gutenberg, q, 5)
        fut_ws_de = ex.submit(search_wikisource, q, "de", 4)
        fut_ws_en = ex.submit(search_wikisource, q, "en", 3)
        fut_ws_fr = ex.submit(search_wikisource, q, "fr", 2)

        dc_scored = []
        for fdc in (fut_dc_ger, fut_dc_shk, fut_dc_eng, fut_dc_fre):
            try:
                dc_scored.extend(fdc.result(timeout=5.5))
            except Exception:
                pass
        dc_scored.sort(key=lambda x: -x[0])
        for _, p in dc_scored[:6]:
            push(dict(p))

        for fut in (fut_tg, fut_gx, fut_ol, fut_ws_de, fut_ws_en, fut_ws_fr):
            try:
                for hit in fut.result(timeout=5.5):
                    push(hit)
            except Exception:
                pass

    final = results[:22]
    _search_cache[q_low] = {"ts": time.time(), "results": final}
    return final


# ==============================================================================
# PLAIN TEXT & FILE UPLOADS (EPUB + PDF + DOCX + TXT)
# ==============================================================================
def analyze_plain_text(text: str, title: str, author: str = "Eigener Text", source: str = "Lokaler Upload", genre: str = "Prosa / Text", doc_id: str = "custom") -> dict:
    act_splits = re.split(r"(?m)^\s*((?:Erster|Zweiter|Dritter|Vierter|Fünfter|\d+\.?)\s+(?:Akt|Aufzug|Kapitel|Teil)|Chapter\s+[IVX\d]+)\b.*$", text)
    sections_in = []
    if len(act_splits) >= 5 and len(act_splits) <= 21:
        for i in range(1, len(act_splits), 2):
            lbl = act_splits[i].strip()[:24]
            body = act_splits[i + 1].strip() if i + 1 < len(act_splits) else ""
            if len(tokenize(body)) >= 20:
                sections_in.append({"label": lbl, "dialog_text": body, "stage_text": ""})

    if len(sections_in) < 2:
        all_words_raw = re.findall(r"\S+", text)
        n_parts = 5 if len(all_words_raw) >= 250 else (3 if len(all_words_raw) >= 60 else 1)
        chunk = max(1, math.ceil(len(all_words_raw) / n_parts))
        sections_in = []
        for idx in range(n_parts):
            part_txt = " ".join(all_words_raw[idx * chunk:(idx + 1) * chunk])
            if part_txt.strip():
                sections_in.append({"label": f"Teil {idx + 1}" if n_parts > 1 else "Gesamttext", "dialog_text": part_txt, "stage_text": ""})

    return analyze_structured_corpus(
        meta={"id": doc_id, "title": title or "Eigener Text", "author": author, "year": "", "source": source, "genre": genre, "has_acts": False},
        sections_input=sections_in,
    )


def _extract_epub(raw_bytes: bytes) -> tuple[str, str, list[dict]]:
    """Parse EPUB (ZIP + OPF spine) into (title, author, chapters_list)."""
    title = ""
    author = ""
    chapters = []
    with zipfile.ZipFile(io.BytesIO(raw_bytes)) as zf:
        names = set(zf.namelist())
        opf_path = None
        if "META-INF/container.xml" in names:
            c_root = ET.fromstring(zf.read("META-INF/container.xml"))
            for el in c_root.iter():
                if el.tag.split("}")[-1] == "rootfile" and el.attrib.get("full-path"):
                    opf_path = el.attrib["full-path"]
                    break
        if not opf_path:
            opf_cands = [n for n in names if n.lower().endswith(".opf")]
            opf_path = opf_cands[0] if opf_cands else None

        spine_files = []
        if opf_path and opf_path in names:
            opf_dir = posixpath.dirname(opf_path)
            opf_root = ET.fromstring(zf.read(opf_path))
            manifest = {}
            for el in opf_root.iter():
                tag = el.tag.split("}")[-1]
                if tag == "title" and el.text and not title:
                    title = el.text.strip()
                elif tag == "creator" and el.text and not author:
                    author = el.text.strip()
                elif tag == "item" and el.attrib.get("id") and el.attrib.get("href"):
                    href = el.attrib["href"].split("#")[0]
                    full_h = posixpath.normpath(posixpath.join(opf_dir, href)) if opf_dir else href
                    manifest[el.attrib["id"]] = full_h
            for el in opf_root.iter():
                if el.tag.split("}")[-1] == "itemref":
                    idref = el.attrib.get("idref")
                    if idref in manifest and manifest[idref] in names:
                        spine_files.append(manifest[idref])

        if not spine_files:
            spine_files = sorted(n for n in names if n.lower().endswith((".xhtml", ".html", ".htm")))

        for idx, fn in enumerate(spine_files):
            try:
                html_raw = zf.read(fn).decode("utf-8", errors="replace")
            except Exception:
                continue
            plain = _strip_html(html_raw)
            if len(tokenize(plain)) >= 80:
                chapters.append({"label": f"Kapitel {len(chapters) + 1}", "dialog_text": plain, "stage_text": ""})

    return title, author, chapters


def analyze_uploaded_file(filename: str, raw_bytes: bytes, title_override: str = "", author_override: str = "") -> dict:
    ext = os.path.splitext(filename.lower())[1]
    base_title = title_override.strip() or os.path.splitext(filename)[0]
    base_author = author_override.strip() or "Lokales Dokument"

    if ext == ".epub":
        ep_title, ep_author, chapters = _extract_epub(raw_bytes)
        title = title_override.strip() or ep_title or base_title
        author = author_override.strip() or ep_author or "E-Book (EPUB)"
        if not chapters:
            raise ValueError("Aus dieser EPUB-Datei konnte kein Text ausgelesen werden (evtl. DRM-geschützt).")
        # Group into 5 balanced parts if book has many chapters so the chart stays super readable!
        if len(chapters) > 8:
            full_txt = "\n\n".join(c["dialog_text"] for c in chapters)
            return analyze_plain_text(full_txt, title=title, author=author, source=f"EPUB-Upload ({filename})", genre="E-Book (EPUB)")
        return analyze_structured_corpus(
            meta={"id": f"upload:{filename}", "title": title, "author": author, "year": "", "source": f"EPUB-Upload ({filename})", "genre": "E-Book (EPUB)", "has_acts": False},
            sections_input=chapters,
        )

    if ext == ".pdf":
        try:
            from pypdf import PdfReader
            reader = PdfReader(io.BytesIO(raw_bytes))
            text = "\n".join((p.extract_text() or "") for p in reader.pages)
        except ImportError:
            import pymupdf
            doc = pymupdf.open(stream=raw_bytes, filetype="pdf")
            text = "\n".join(page.get_text() for page in doc)
            doc.close()
    elif ext == ".docx":
        import docx
        d = docx.Document(io.BytesIO(raw_bytes))
        text = "\n".join(p.text for p in d.paragraphs if p.text.strip())
    else:
        text = None
        for enc in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
            try:
                text = raw_bytes.decode(enc)
                break
            except UnicodeDecodeError:
                continue
        if text is None:
            text = raw_bytes.decode("utf-8", errors="replace")

    if len(text.strip()) < 20:
        raise ValueError("Aus dieser Datei konnte kein auslesbarer Text extrahiert werden (evtl. reiner Bild-Scan).")
    return analyze_plain_text(text=text, title=base_title, author=base_author, source=f"Datei-Upload ({filename})")
