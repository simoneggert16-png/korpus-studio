# KorpusStudio – Literarische Korpusanalyse

**Live-App:** https://korpus-studio.vercel.app

KorpusStudio ist ein Web-Tool zur quantitativen literarischen Wort- und Textanalyse nach der **Schweizer Schulgrammatik** (saubere Trennung zwischen **Inhaltswörtern** – Nomen, Vollverben, Adjektive – und **Funktionswörtern** – Pronomen, Artikel, Partikeln, Hilfs-/Modalverben).

## Funktionen
- **Wortarten-Architektur:** Getrennte Auswertung von Inhaltswörtern (Nomen, Vollverben, Adjektive) und Funktionswörtern (Pronomen/Artikel, Partikeln, Hilfsverben) für Tokens und Types.
- **Leitmotiv- & Wortverlauf:** Interaktives SVG-Verlaufsdiagramm (normalisiert pro 1'000 Wörter je Akt oder Werkabschnitt).
- **Statistische Schlüsselwörter (Log-Likelihood $G^2$):** Signifikante Überrepräsentation je Akt/Abschnitt ($G^2 > 6{,}63 \Rightarrow p < 0{,}01$).
- **Figuren-Redeanteile, Pronomen-/Modalverb-Profile, Bigramme & Zipf-Sprachgesetz ($R^2$, $\alpha$).**
- **Excel-CSV-Export (UTF-8 BOM) & Druck-/PDF-Ansicht.**

## Angeschlossene legale Bibliotheken (125'000+ gemeinfreie Werke)
- **Referenzanalyse:** Friedrich Dürrenmatt – *Der Besuch der alten Dame* (rein statistische Wortzählung, 18'124 Tokens, 4'050 Types)
- **DraCor (European Drama Corpora):** 3'520+ Dramen als strukturiertes TEI-XML (`ger` 790, `shake` 37, `eng` 753, `fre` 1'940) mit Akten und Sprecheranteilen
- **TextGrid Repository:** 50'000+ deutschsprachige Volltexte (u. a. Kafka, Fontane, Storm, Keller, Goethe, Schiller, Freud sowie deutsche Übersetzungen von Jules Verne, Stevenson, Dumas, Homer)
- **Project Gutenberg:** 75'000+ internationale Klassiker (u. a. *Moby-Dick*, *Frankenstein*, *Dracula*, *Sherlock Holmes*, *Pride and Prejudice*, *Don Quixote*)
- **Wikisource (DE / EN / FR):** Freie Volltexte und Novellen
- **Eigener Upload:** Lokale Analyse eigener `.epub`-, `.pdf`-, `.docx`- oder `.txt`-Dateien sowie direkter Texteingabe (für moderne urheberrechtlich geschützte Werke)

## Lokaler Start
```bash
pip install -r requirements.txt
python server.py
# http://127.0.0.1:8765
```

## Vercel Deployment
Die App läuft auf Vercel mit statischem CDN-Frontend (`public/`) und Python-Flask-Backend (`api/index.py`).
```bash
vercel deploy --prod
```
