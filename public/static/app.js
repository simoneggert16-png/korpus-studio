/* KorpusStudio Client Logic – Complete Scientific Corpus Analysis Suite */

const SERIES_COLORS = ["#B91C1C", "#B45309", "#334155", "#0F766E", "#6D28D9", "#0369A1"];

let currentData = null;
let activeMotifs = [];
let activePosFilter = "CONTENT";
let tableSearch = "";
let sortCol = "total";
let sortDir = -1;
let pageIdx = 0;
const PAGE_SIZE = 40;
let searchTimer = null;

// Swiss number formatting (18'124 / 45,2 %)
function fmtInt(n) {
  return Math.round(Number(n) || 0).toString().replace(/\B(?=(\d{3})+(?!\d))/g, "'");
}
function fmtDec(n, d = 1) {
  return Number(n || 0).toFixed(d).replace(".", ",");
}

function setStatus(msg, isError = false) {
  const el = document.getElementById("status-bar");
  if (!msg) {
    el.className = "status-bar";
    el.textContent = "";
    return;
  }
  el.className = "status-bar visible" + (isError ? " error" : "");
  el.textContent = msg;
}

// =========================================================================
// LIVE BOOK SEARCH (125,000+ Public-Domain Works across 5 Open Libraries)
// =========================================================================
const searchInput = document.getElementById("book-search-input");
const searchDropdown = document.getElementById("search-dropdown");

async function runBookSearch(q) {
  try {
    const res = await fetch(`/api/search?q=${encodeURIComponent(q)}`);
    const data = await res.json();
    renderSearchDropdown(data.results || []);
  } catch (err) {
    searchDropdown.innerHTML = `<div style="padding:12px 14px;font-size:13px;color:var(--ink-muted)">Suche fehlgeschlagen.</div>`;
    searchDropdown.classList.add("open");
  }
}

function renderSearchDropdown(items) {
  if (!items.length) {
    searchDropdown.innerHTML = `
      <div style="padding:14px 16px;font-size:13px;color:var(--ink-secondary);line-height:1.45;">
        <div style="font-weight:500;color:var(--ink);margin-bottom:4px;">Kein gemeinfreier Online-Treffer gefunden</div>
        Moderne Bücher stehen bis 70 Jahre nach Tod der Autorin/des Autors unter Urheberrecht. Lade stattdessen eine eigene <strong>EPUB-, PDF- oder Word-Datei</strong> lokal hoch oder stöbere in der Bibliothek.
        <div style="display:flex;gap:8px;margin-top:10px;">
          <button type="button" class="btn btn-sm btn-accent" id="dd-open-upload">Eigene EPUB / PDF laden</button>
          <button type="button" class="btn btn-sm" id="dd-open-lib">Bibliothek öffnen</button>
        </div>
      </div>`;
    searchDropdown.classList.add("open");
    document.getElementById("dd-open-upload")?.addEventListener("click", () => {
      searchDropdown.classList.remove("open");
      openModal();
    });
    document.getElementById("dd-open-lib")?.addEventListener("click", () => {
      searchDropdown.classList.remove("open");
      openLibraryModal();
    });
    return;
  }
  searchDropdown.innerHTML = items.map(it => {
    const meta = [it.author, it.year, it.words ? `${fmtInt(it.words)} Wörter` : ""].filter(Boolean).join(" · ");
    const tagCls = it.source === "preset" ? "source-tag ref" : "source-tag";
    return `
      <button class="search-item" data-source="${escapeAttr(it.source)}" data-corpus="${escapeAttr(it.corpus || "ger")}" data-id="${escapeAttr(it.id)}" data-title="${escapeAttr(it.title)}" data-author="${escapeAttr(it.author || "")}">
        <div>
          <div class="search-item-title">${escapeHtml(it.title)}</div>
          <div class="search-item-meta">${escapeHtml(meta || it.genre || "")}</div>
        </div>
        <span class="${tagCls}">${escapeHtml(it.badge || it.source)}</span>
      </button>`;
  }).join("");
  searchDropdown.classList.add("open");

  searchDropdown.querySelectorAll(".search-item").forEach(btn => {
    btn.addEventListener("click", () => {
      searchDropdown.classList.remove("open");
      searchInput.value = btn.dataset.title;
      loadBook(btn.dataset.source, btn.dataset.id, btn.dataset.title, btn.dataset.corpus, btn.dataset.author);
    });
  });
}

searchInput.addEventListener("focus", () => runBookSearch(searchInput.value));
searchInput.addEventListener("input", () => {
  clearTimeout(searchTimer);
  searchTimer = setTimeout(() => runBookSearch(searchInput.value), 180);
});
searchInput.addEventListener("keydown", e => {
  if (e.key === "Enter") {
    e.preventDefault();
    const first = searchDropdown.querySelector(".search-item");
    if (first) first.click();
  } else if (e.key === "Escape") {
    searchDropdown.classList.remove("open");
    searchInput.blur();
  }
});
document.addEventListener("click", e => {
  if (!document.getElementById("search-wrap").contains(e.target)) {
    searchDropdown.classList.remove("open");
  }
});
document.addEventListener("keydown", e => {
  if (e.key === "/" && document.activeElement.tagName !== "INPUT" && document.activeElement.tagName !== "TEXTAREA") {
    e.preventDefault();
    searchInput.focus();
  }
});

// Quick classics buttons
document.querySelectorAll(".quick-chip").forEach(chip => {
  chip.addEventListener("click", () => {
    document.querySelectorAll(".quick-chip").forEach(c => c.classList.remove("active"));
    chip.classList.add("active");
    searchInput.value = "";
    loadBook(chip.dataset.source, chip.dataset.id, chip.textContent.trim(), chip.dataset.corpus || "ger", chip.dataset.author || "");
  });
});

// =========================================================================
// LOAD & RENDER COMPLETE ANALYSIS
// =========================================================================
async function loadBook(source, id, label = "", corpus = "ger", author = "") {
  setStatus(`Analysiere «${label || id}» — lade Volltext und berechne Wortarten, TTR/STTR, Zipf, Keyness & Figuren...`);
  try {
    const params = new URLSearchParams({ source, id, corpus, title: label || "", author: author || "" });
    const res = await fetch(`/api/analyze?${params.toString()}`);
    const data = await res.json();
    if (!res.ok || data.error) {
      setStatus(data.error || "Fehler bei der Analyse.", true);
      return;
    }
    setStatus("");
    applyAnalysisData(data);
    document.querySelectorAll(".quick-chip").forEach(c => {
      c.classList.toggle("active", c.dataset.source === source && c.dataset.id === id);
    });
  } catch (err) {
    setStatus(`Verbindungsfehler: ${err.message}`, true);
  }
}

function applyAnalysisData(data) {
  currentData = data;
  activeMotifs = (data.default_motifs || []).slice(0, 5);
  activePosFilter = "CONTENT";
  tableSearch = "";
  sortCol = "total";
  sortDir = -1;
  pageIdx = 0;

  document.getElementById("table-search").value = "";
  document.querySelectorAll("#pos-filter-pills .pill").forEach(p => {
    p.classList.toggle("active", p.dataset.pos === "CONTENT");
  });

  // Header
  document.getElementById("book-kicker").textContent = [data.genre, data.source].filter(Boolean).join(" · ");
  document.getElementById("book-title").textContent = data.title;
  document.getElementById("book-author").textContent = [data.author, data.year].filter(Boolean).join(" · ");

  // 6 Key Figures
  const T = data.totals || {};
  const PS = data.pos_summary || {};
  const LP = data.lexical_profile || {};
  const Z = data.zipf || {};

  document.getElementById("kpi-tokens").textContent = fmtInt(T.tokens);
  if (T.stage_tokens > 0) {
    const stgPct = fmtDec(T.stage_tokens / Math.max(1, T.tokens) * 100, 1);
    document.getElementById("kpi-tokens-sub").textContent = `${fmtInt(T.dialog_tokens)} Dialog · ${fmtInt(T.stage_tokens)} Regie (${stgPct} %) · Ø ${fmtDec(T.avg_word_len, 2)} Z.`;
  } else {
    document.getElementById("kpi-tokens-sub").textContent = `${(data.sections || []).length} Abschnitte · Ø ${fmtDec(T.avg_word_len, 2)} Zeichen/Wort`;
  }

  document.getElementById("kpi-content").textContent = `${fmtInt(PS.content_tokens)} (${fmtDec(PS.content_pct, 1)} %)`;
  document.getElementById("kpi-content-sub").textContent = `${fmtDec(PS.content_types_pct, 1)} % des Wortschatzes (${fmtInt(PS.content_types)} Types) · Funktionsw.: ${fmtDec(PS.func_pct, 1)} %`;

  document.getElementById("kpi-types").textContent = `${fmtInt(T.types)} · ${fmtDec(T.ttr, 1)} %`;
  const sttrText = LP.sttr ? `STTR: ${fmtDec(LP.sttr, 1)} % / 1'000 W` : `Guiraud-Index R = ${fmtDec(LP.guiraud_r, 2)}`;
  document.getElementById("kpi-types-sub").textContent = LP.sttr ? `${sttrText} · Guiraud R = ${fmtDec(LP.guiraud_r, 1)}` : `${sttrText} (längenbereinigte Vielfalt)`;

  document.getElementById("kpi-hapax").textContent = `${fmtInt(T.hapax)} (${fmtDec(T.hapax_pct, 1)} %)`;
  document.getElementById("kpi-hapax-sub").textContent = `Einmalwörter (1×) · Dis Legomena (2×): ${fmtInt(LP.dis_legomena)} (${fmtDec(LP.dis_pct, 1)} %)`;

  document.getElementById("kpi-cov").textContent = `Top 100 = ${fmtDec(LP.top100_cov, 1)} %`;
  document.getElementById("kpi-cov-sub").textContent = `Top 10 decken ${fmtDec(LP.top10_cov, 1)} % · Top 500 decken ${fmtDec(LP.top500_cov, 1)} % aller Wörter`;

  document.getElementById("kpi-zipf").textContent = Z.r2_core ? `R² = ${fmtDec(Z.r2_core, 3)}` : "–";
  document.getElementById("kpi-zipf-sub").textContent = `Zipf α = ${fmtDec(Z.alpha_core, 2)} · ${LP.nominal_verbal_label || "Stil"} (${fmtDec(LP.nominal_verbal_ratio, 2)}:1 N/V)`;

  renderInsights();
  renderPosArchitecture();
  renderMacroAndZipf();
  renderMotifSection();
  renderNvaColumns();
  renderTop18Chart();
  renderWordTable();
  renderKeyness();
  renderGrammarCharts();
  renderSpeakersAndProfiles();
  renderStageAndBigrams();
}

// =========================================================================
// AUTO-GENERATED 4-POINT INSIGHTS
// =========================================================================
function renderInsights() {
  const arr = currentData.insights || [];
  document.getElementById("insights-grid").innerHTML = arr.map(ins => `
    <div class="insight-card">
      <div class="insight-title">${escapeHtml(ins.title)}</div>
      <div class="insight-text">${escapeHtml(ins.text)}</div>
    </div>`).join("");
}

// =========================================================================
// 1. WORD-CLASS ARCHITECTURE (SWISS GRAMMAR) + SUB-POS BREAKDOWN
// =========================================================================
function renderPosArchitecture() {
  const m = currentData.pos_summary.by_major;
  const PS = currentData.pos_summary;
  const groups = [
    { key: "NOMEN", label: "Nomen (Inhalt)", color: "#B91C1C", light: false },
    { key: "VERB", label: "Vollverben (Inhalt)", color: "#B45309", light: false },
    { key: "ADJEKTIV", label: "Adjektive (Inhalt)", color: "#334155", light: false },
    { key: "PRONOMEN", label: "Pronomen & Artikel", color: "#94A3B8", light: true },
    { key: "PARTIKEL", label: "Partikeln (Präp./Konj./Adv.)", color: "#CBD5E1", light: true },
    { key: "OTHER", label: "Hilfsverben & Zahlwörter", color: "#E4E4E7", light: true },
  ];

  const getVals = (g) => {
    if (g.key === "OTHER") {
      return {
        tokPct: (m.HILFSVERB?.pct || 0) + (m.ZAHLWORT?.pct || 0),
        typPct: (m.HILFSVERB?.types_pct || 0) + (m.ZAHLWORT?.types_pct || 0),
        toks: (m.HILFSVERB?.tokens || 0) + (m.ZAHLWORT?.tokens || 0),
        types: (m.HILFSVERB?.types || 0) + (m.ZAHLWORT?.types || 0),
      };
    }
    const o = m[g.key] || { pct: 0, types_pct: 0, tokens: 0, types: 0 };
    return { tokPct: o.pct, typPct: o.types_pct, toks: o.tokens, types: o.types };
  };

  const buildBar = (title, meta, prop) => {
    const segs = groups.map(g => {
      const v = getVals(g)[prop];
      const txt = v >= 6.5 ? `${fmtDec(v, 0)}%` : "";
      return `<div class="stacked-seg ${g.light ? "light-text" : ""}" style="width:${v}%;background:${g.color}" title="${g.label}: ${fmtDec(v, 1)} %">${txt}</div>`;
    }).join("");
    return `
      <div>
        <div class="pos-row-head">
          <span style="font-weight:500">${title}</span>
          <span class="mono" style="color:var(--ink-muted)">${meta}</span>
        </div>
        <div class="stacked-bar">${segs}</div>
      </div>`;
  };

  document.getElementById("pos-bars").innerHTML =
    buildBar("Alle laufenden Wörter (Tokens)", `Inhaltswörter: ${fmtDec(PS.content_pct, 1)} % · Funktionswörter: ${fmtDec(PS.func_pct, 1)} %`, "tokPct") +
    buildBar("Verschiedene Wörter im Wortschatz (Types)", `Inhaltswörter: ${fmtDec(PS.content_types_pct, 1)} % · Funktionswörter: ${fmtDec(100 - PS.content_types_pct, 1)} %`, "typPct");

  document.getElementById("pos-legend").innerHTML = groups.map(g => {
    const v = getVals(g);
    return `<span class="legend-item"><span class="legend-dot" style="background:${g.color}"></span><span>${g.label}: <strong class="mono">${fmtInt(v.toks)}</strong> (${fmtDec(v.tokPct, 1)} %)</span></span>`;
  }).join("");

  // Fine-grained sub-POS breakdown (shows exact counts of Pronomen, Artikel, Präpositionen, Konjunktionen, Adverbien, Interjektionen, Hilfsverben!)
  const bySub = PS.by_sub || {};
  const subEntries = Object.entries(bySub);
  document.getElementById("subpos-grid").innerHTML = subEntries.map(([name, info]) => `
    <div class="subpos-card">
      <span class="subpos-name">${escapeHtml(name)}</span>
      <span class="subpos-val">${fmtInt(info.tokens)} (${fmtDec(info.pct, 1)} %)</span>
    </div>`).join("");

  document.getElementById("pos-explain").innerHTML =
    `<strong>Einfach erklärt:</strong> Funktionswörter wie Artikel (<em>die, der, ein</em>), Pronomen (<em>ich, sie, sich</em>) und Partikeln (<em>und, in, nicht, zu</em>) sind der sprachliche «Klebstoff»: Sie machen zwar <strong>${fmtDec(PS.func_pct, 1)} %</strong> aller gezählten Wörter aus, wiederholen sich aber ständig. Der eigentliche Inhalt steckt in den <strong>Nomen, Vollverben und Adjektiven</strong> – sie tragen <strong>${fmtDec(PS.content_types_pct, 1)} %</strong> des gesamten Wortschatzes. Personalpronomen (wie <em>er</em> oder <em>sie</em>) ersetzen zwar Nomen, werden aber sauber getrennt gezählt, damit die Inhaltslisten klar bleiben.`;
}

// =========================================================================
// 2. MACROSTRUCTURE TABLE, ZIPF LOG-LOG SVG, WORD LENGTHS & LONGEST WORDS
// =========================================================================
function renderMacroAndZipf() {
  const levels = currentData.levels || [];
  const secs = currentData.sections || [];
  const LP = currentData.lexical_profile || {};
  const T = currentData.totals || {};
  const Z = currentData.zipf || {};

  // 2A. Macrostructure Table (Tabelle 2 from PDF!)
  const rowsHtml = [
    ...levels.map((lv, idx) => `
      <tr style="${idx === 0 ? "font-weight:600;background:var(--bg)" : ""}">
        <td>${escapeHtml(lv.label)}</td>
        <td class="num">${fmtInt(lv.tokens)}</td>
        <td class="num">${fmtDec(lv.pct, 1)} %</td>
        <td class="num">${fmtInt(lv.types)}</td>
        <td class="num">${fmtDec(lv.ttr, 1)} %</td>
        <td class="num">${lv.hapax ? `${fmtInt(lv.hapax)} (${fmtDec(lv.hapax_pct, 0)}%)` : "–"}</td>
      </tr>`),
    ...secs.map(s => `
      <tr>
        <td style="padding-left:18px;color:var(--ink-secondary)">${escapeHtml(s.label)}</td>
        <td class="num">${fmtInt(s.tokens)}</td>
        <td class="num">${fmtDec(s.pct, 1)} %</td>
        <td class="num">${fmtInt(s.types)}</td>
        <td class="num">${fmtDec(s.ttr, 1)} %</td>
        <td class="num">${s.hapax ? `${fmtInt(s.hapax)} (${fmtDec(s.hapax_pct, 0)}%)` : "–"}</td>
      </tr>`),
  ].join("");
  document.getElementById("macro-tbody").innerHTML = rowsHtml;

  // 2B. Real Zipf Log-Log SVG Plot (Abb. 2B from PDF!)
  const zEl = document.getElementById("zipf-chart");
  const pts = Z.points || [];
  if (pts.length < 5) {
    zEl.innerHTML = `<div style="padding:20px;color:var(--ink-muted);font-size:13px;">Text zu kurz für Zipf-Diagramm.</div>`;
  } else {
    const W = 480, H = 250, padL = 50, padR = 18, padT = 18, padB = 38;
    const pW = W - padL - padR, pH = H - padT - padB;
    const maxLogR = Math.max(1, Math.log10(pts[pts.length - 1].r));
    const maxLogF = Math.max(1, Math.log10(Math.max(pts[0].f, pts[0].ideal || 1))) * 1.06;
    const xP = r => padL + (Math.log10(Math.max(1, r)) / maxLogR) * pW;
    const yP = f => padT + pH - (Math.log10(Math.max(1, f)) / maxLogF) * pH;

    let grid = "";
    // Y ticks (powers of 10)
    for (let e = 0; e <= Math.ceil(maxLogF); e++) {
      if (e > maxLogF) break;
      const y = yP(Math.pow(10, e));
      grid += `<line x1="${padL}" y1="${y}" x2="${W - padR}" y2="${y}" stroke="rgba(24,24,27,0.08)"/>`;
      grid += `<text x="${padL - 7}" y="${y + 4}" text-anchor="end" font-size="10.5" fill="#71717A" font-family="var(--font-mono)">${fmtInt(Math.pow(10, e))}</text>`;
    }
    // X ticks (powers of 10)
    for (let e = 0; e <= Math.ceil(maxLogR); e++) {
      if (e > maxLogR) break;
      const x = xP(Math.pow(10, e));
      grid += `<line x1="${x}" y1="${padT}" x2="${x}" y2="${H - padB}" stroke="rgba(24,24,27,0.05)" stroke-dasharray="3 3"/>`;
      grid += `<text x="${x}" y="${H - padB + 16}" text-anchor="middle" font-size="10.5" fill="#71717A" font-family="var(--font-mono)">${fmtInt(Math.pow(10, e))}</text>`;
    }

    const idealPts = pts.map(p => `${xP(p.r).toFixed(1)},${yP(p.ideal).toFixed(1)}`).join(" ");
    const realPts = pts.map(p => `${xP(p.r).toFixed(1)},${yP(p.f).toFixed(1)}`).join(" ");
    const dots = pts.map(p => `
      <circle cx="${xP(p.r).toFixed(1)}" cy="${yP(p.f).toFixed(1)}" r="3.4" fill="#B91C1C" stroke="#FFFFFF" stroke-width="1">
        <title>Rang #${fmtInt(p.r)}: «${escapeHtml(p.w)}» · ${fmtInt(p.f)}× (Ideal: ${fmtDec(p.ideal, 1)}×)</title>
      </circle>`).join("");

    zEl.innerHTML = `
      <svg viewBox="0 0 ${W} ${H}" style="width:100%;height:auto;max-height:260px;display:block;border:1px solid var(--border);border-radius:var(--radius-md);background:var(--bg);">
        ${grid}
        <polyline fill="none" stroke="#334155" stroke-width="1.6" stroke-dasharray="5 4" points="${idealPts}"/>
        <polyline fill="none" stroke="#B91C1C" stroke-width="2.2" stroke-linejoin="round" points="${realPts}"/>
        ${dots}
        <text x="${padL + pW / 2}" y="${H - 5}" text-anchor="middle" font-size="10.5" fill="#71717A">Wortrang (logarithmisch)</text>
        <text x="13" y="${padT + pH / 2}" transform="rotate(-90 13 ${padT + pH / 2})" text-anchor="middle" font-size="10.5" fill="#71717A">Häufigkeit (log)</text>
        <text x="${W - padR - 4}" y="${padT + 14}" text-anchor="end" font-size="11" fill="#18181B" font-family="var(--font-mono)">R² = ${fmtDec(Z.r2_core, 4)} · α = ${fmtDec(Z.alpha_core, 2)}</text>
      </svg>
      <div style="display:flex;gap:14px;margin-top:6px;font-size:11.5px;color:var(--ink-muted);">
        <span><strong style="color:#B91C1C">━━</strong> Gemessener Wortschatz</span>
        <span><strong style="color:#334155">╌╌</strong> Ideale Zipf-Gerade (α = ${fmtDec(Z.alpha_core, 2)})</span>
      </div>`;
  }

  // 2C. Word Length Distribution SVG Histogram
  const dist = LP.word_len_dist || [];
  const wlEl = document.getElementById("wordlen-chart");
  if (dist.length) {
    const W = 480, H = 220, padL = 42, padR = 14, padT = 18, padB = 34;
    const pW = W - padL - padR, pH = H - padT - padB;
    const maxPct = Math.max(5, ...dist.map(d => d.pct)) * 1.15;
    const bw = pW / dist.length;

    let bars = "";
    dist.forEach((d, i) => {
      const h = (d.pct / maxPct) * pH;
      const x = padL + i * bw + 3;
      const y = padT + pH - h;
      const col = i >= 9 ? "#B91C1C" : (i >= 5 ? "#B45309" : "#334155");
      bars += `
        <rect x="${x.toFixed(1)}" y="${y.toFixed(1)}" width="${Math.max(4, bw - 6).toFixed(1)}" height="${Math.max(1, h).toFixed(1)}" rx="2.5" fill="${col}">
          <title>${d.len} Buchstaben: ${fmtInt(d.count)} Wörter (${fmtDec(d.pct, 1)} %)</title>
        </rect>
        <text x="${(x + (bw - 6) / 2).toFixed(1)}" y="${H - padB + 14}" text-anchor="middle" font-size="10.5" fill="#52525B" font-family="var(--font-mono)">${d.len}</text>`;
    });

    let yGrid = "";
    for (let t = 0; t <= 3; t++) {
      const val = (maxPct / 3) * t;
      const y = padT + pH - (val / maxPct) * pH;
      yGrid += `<line x1="${padL}" y1="${y}" x2="${W - padR}" y2="${y}" stroke="rgba(24,24,27,0.07)"/>`;
      yGrid += `<text x="${padL - 6}" y="${y + 4}" text-anchor="end" font-size="10" fill="#71717A" font-family="var(--font-mono)">${fmtDec(val, 0)}%</text>`;
    }

    wlEl.innerHTML = `
      <svg viewBox="0 0 ${W} ${H}" style="width:100%;height:auto;max-height:230px;display:block;border:1px solid var(--border);border-radius:var(--radius-md);background:var(--bg);">
        ${yGrid}${bars}
        <text x="${padL + pW / 2}" y="${H - 5}" text-anchor="middle" font-size="10.5" fill="#71717A">Wortlänge in Buchstaben (Ø ${fmtDec(T.avg_word_len, 2)} Zeichen)</text>
      </svg>`;
  }

  // 2D. Top 12 Longest Content Words / Komposita
  const longs = LP.longest_words || [];
  const longEl = document.getElementById("longest-list");
  longEl.innerHTML = longs.length ? longs.map((w, i) => `
    <div class="comp-row" data-word="${escapeAttr(w.word)}" title="Klicken, um «${escapeAttr(w.word)}» oben im Verlauf zu prüfen">
      <span class="mono" style="color:var(--ink-muted);text-align:right">${i + 1}.</span>
      <span style="font-weight:500;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${escapeHtml(w.word)}</span>
      <span class="mono" style="text-align:right;color:var(--accent)">${w.len} Z.</span>
      <span class="mono" style="text-align:right;color:var(--ink-muted)">${w.count}×</span>
    </div>`).join("") : `<div style="padding:12px;font-size:12.5px;color:var(--ink-muted)">Keine langen Inhaltswörter (≥ 9 Zeichen) gefunden.</div>`;

  longEl.querySelectorAll(".comp-row").forEach(row => {
    row.addEventListener("click", () => {
      addMotif(row.dataset.word);
      document.getElementById("motif-chart").scrollIntoView({ behavior: "smooth", block: "center" });
    });
  });

  const sttrPart = LP.sttr
    ? ` Weil lange Romane Wörter öfter wiederholen als kurze Stücke, misst die <strong>STTR (${fmtDec(LP.sttr, 1)} %)</strong> fair immer 1'000-Wörter-Blöcke.`
    : ` Der <strong>Guiraud-Index (R = ${fmtDec(LP.guiraud_r, 2)})</strong> korrigiert die Textlänge, damit man kurze und lange Bücher fair vergleichen kann.`;
  document.getElementById("macro-explain").innerHTML =
    `<strong>Einfach erklärt – Abwechslung, Einmalwörter &amp; Zipfsches Gesetz:</strong> ` +
    `• <strong>TTR (${fmtDec(T.ttr, 2)} %):</strong> Zeigt, wie viele verschiedene Wörter (Types) auf 100 laufende Wörter (Tokens) kommen.${sttrPart} ` +
    `• <strong>Hapax Legomena (${fmtDec(T.hapax_pct, 1)} %):</strong> «Einmalwörter», die im ganzen Buch genau einmal vorkommen – oft erfinderische Zusammensetzungen (Komposita) wie <em>${escapeHtml(longs[0]?.word || "–")}</em>. ` +
    `• <strong>Zipfsches Gesetz (R² = ${fmtDec(Z.r2_core, 3)}):</strong> Das häufigste Wort kommt in jeder natürlichen Sprache rund doppelt so oft vor wie Platz 2 und dreimal so oft wie Platz 3 – hier trifft der Text diese Naturkurve zu <strong>${fmtDec((Z.r2_core || 0) * 100, 1)} %</strong>.`;
}

// =========================================================================
// 3. HERO INTERACTIVE MOTIF PROGRESSION CHART (PURE SVG)
// =========================================================================
document.getElementById("motif-form").addEventListener("submit", e => {
  e.preventDefault();
  const inp = document.getElementById("motif-input");
  const raw = inp.value.trim();
  if (!raw) return;
  raw.split(",").map(s => s.trim()).filter(Boolean).forEach(w => addMotif(w));
  inp.value = "";
});

function addMotif(word) {
  const low = word.toLowerCase();
  if (activeMotifs.some(m => m.toLowerCase() === low)) return;
  if (activeMotifs.length >= 6) activeMotifs.shift();
  const found = currentData.words.find(r => r[1] === low);
  activeMotifs.push(found ? found[0] : word);
  renderMotifSection();
}

function removeMotif(word) {
  activeMotifs = activeMotifs.filter(m => m !== word);
  renderMotifSection();
}

function renderMotifSection() {
  const chipsEl = document.getElementById("motif-chips");
  chipsEl.innerHTML = activeMotifs.map((m, idx) => {
    const col = SERIES_COLORS[idx % SERIES_COLORS.length];
    return `
      <span class="motif-chip">
        <span class="legend-dot" style="background:${col}"></span>
        <span>${escapeHtml(m)}</span>
        <button type="button" data-remove="${escapeAttr(m)}" aria-label="Entfernen">×</button>
      </span>`;
  }).join("");
  chipsEl.querySelectorAll("button").forEach(b => {
    b.addEventListener("click", () => removeMotif(b.dataset.remove));
  });

  const secs = currentData.sections || [];
  const nSec = secs.length;
  const chartEl = document.getElementById("motif-chart");
  if (nSec < 2 || activeMotifs.length === 0) {
    chartEl.innerHTML = `<div style="padding:28px;text-align:center;color:var(--ink-muted);font-size:13px;">Mindestens ein Wort hinzufügen, um den Verlauf durch das Werk anzuzeigen.</div>`;
    return;
  }

  const series = activeMotifs.map((label, idx) => {
    const low = label.toLowerCase();
    const exact = currentData.words.find(r => r[1] === low);
    let secCounts = new Array(nSec).fill(0);
    if (exact) {
      secCounts = exact[5].slice();
    } else {
      currentData.words.forEach(r => {
        if (r[1].startsWith(low)) {
          for (let i = 0; i < nSec; i++) secCounts[i] += r[5][i];
        }
      });
    }
    const rel = secCounts.map((c, i) => Number((c / Math.max(1, secs[i].tokens) * 1000).toFixed(2)));
    return { label, color: SERIES_COLORS[idx % SERIES_COLORS.length], abs: secCounts, rel, total: secCounts.reduce((a, b) => a + b, 0) };
  });

  chartEl.innerHTML = buildMultiLineSvg(series, secs, 920, 290, true);
}

function buildMultiLineSvg(series, secs, W = 480, H = 240, showWordCounts = false) {
  const nSec = secs.length;
  if (nSec < 2 || !series.length) {
    return `<div style="padding:20px;text-align:center;color:var(--ink-muted);font-size:12.5px;">Mindestens 2 Werkabschnitte benötigt.</div>`;
  }
  const maxVal = Math.max(1.5, ...series.flatMap(s => s.rel)) * 1.18;
  const padL = 48, padR = 22, padT = 16, padB = showWordCounts ? 40 : 30;
  const plotW = W - padL - padR;
  const plotH = H - padT - padB;
  const xPos = i => padL + (nSec === 1 ? plotW / 2 : (i / (nSec - 1)) * plotW);
  const yPos = v => padT + plotH - (v / maxVal) * plotH;

  let gridSvg = "";
  for (let t = 0; t <= 4; t++) {
    const val = (maxVal / 4) * t;
    const y = yPos(val);
    gridSvg += `<line x1="${padL}" y1="${y}" x2="${W - padR}" y2="${y}" stroke="rgba(24,24,27,0.08)" stroke-width="1"/>`;
    gridSvg += `<text x="${padL - 8}" y="${y + 4}" text-anchor="end" font-size="10.5" fill="#71717A" font-family="var(--font-mono)">${fmtDec(val, 1)}</text>`;
  }

  let xSvg = "";
  secs.forEach((s, i) => {
    const x = xPos(i);
    const lbl = s.label.length > 13 ? s.label.slice(0, 12) + "…" : s.label;
    xSvg += `<line x1="${x}" y1="${padT}" x2="${x}" y2="${H - padB}" stroke="rgba(24,24,27,0.05)" stroke-dasharray="3 3"/>`;
    xSvg += `<text x="${x}" y="${H - padB + 16}" text-anchor="middle" font-size="11" fill="#52525B">${escapeHtml(lbl)}</text>`;
    if (showWordCounts) {
      xSvg += `<text x="${x}" y="${H - padB + 30}" text-anchor="middle" font-size="10" fill="#A1A1AA" font-family="var(--font-mono)">${fmtInt(s.tokens)} W</text>`;
    }
  });

  let linesSvg = "";
  series.forEach(s => {
    const pts = s.rel.map((v, i) => `${xPos(i).toFixed(1)},${yPos(v).toFixed(1)}`).join(" ");
    linesSvg += `<polyline fill="none" stroke="${s.color}" stroke-width="2.3" stroke-linejoin="round" stroke-linecap="round" points="${pts}"/>`;
    s.rel.forEach((v, i) => {
      const cx = xPos(i), cy = yPos(v);
      linesSvg += `
        <circle cx="${cx.toFixed(1)}" cy="${cy.toFixed(1)}" r="4.2" fill="#FFFFFF" stroke="${s.color}" stroke-width="2.1">
          <title>${escapeHtml(s.label)} · ${escapeHtml(secs[i].label)}: ${s.abs[i]}× (${fmtDec(v, 2)} pro 1'000 Wörter)</title>
        </circle>`;
    });
  });

  const yLabel = `<text x="13" y="${padT + plotH / 2}" transform="rotate(-90 13 ${padT + plotH / 2})" text-anchor="middle" font-size="10.5" fill="#71717A">pro 1'000 W</text>`;

  return `
    <svg viewBox="0 0 ${W} ${H}" style="width:100%;height:auto;max-height:${H + 16}px;display:block;border:1px solid var(--border);border-radius:var(--radius-md);background:var(--bg);">
      ${gridSvg}${xSvg}${linesSvg}${yLabel}
    </svg>
    <div style="display:flex;flex-wrap:wrap;gap:10px 14px;margin-top:8px;font-size:11.5px;color:var(--ink-muted);">
      ${series.map(s => `<span><strong style="color:${s.color}">● ${escapeHtml(s.label)}</strong>: ${fmtInt(s.total)}× (${s.rel.map(v => fmtDec(v, 1)).join(" → ")})</span>`).join("")}
    </div>`;
}

// =========================================================================
// 4. TOP 12 NOMEN / VOLLVERBEN / ADJEKTIVE + TOP 18 CONTENT CHART (ABB. 2A)
// =========================================================================
function renderNvaColumns() {
  const words = currentData.words;
  const fillCol = (posKey, listId, metaId, color) => {
    const items = words.filter(r => r[6] === posKey).slice(0, 12);
    const info = currentData.pos_summary.by_major[posKey] || { tokens: 0, types: 0 };
    document.getElementById(metaId).textContent = `${fmtInt(info.types)} Types · ${fmtInt(info.tokens)}×`;
    const maxC = items.length ? items[0][2] : 1;
    const el = document.getElementById(listId);
    el.innerHTML = items.map((r, i) => `
      <div class="nva-row" data-word="${escapeAttr(r[0])}" title="Klicken, um «${escapeAttr(r[0])}» oben im Verlauf anzuzeigen">
        <span class="nva-rank">${i + 1}.</span>
        <span class="nva-word">${escapeHtml(r[0])}</span>
        <div class="mini-track"><div class="mini-fill" style="width:${(r[2] / maxC * 100).toFixed(1)}%;background:${color}"></div></div>
        <span class="nva-count">${r[2]}</span>
      </div>`).join("");
    el.querySelectorAll(".nva-row").forEach(row => {
      row.addEventListener("click", () => {
        addMotif(row.dataset.word);
        document.getElementById("motif-chart").scrollIntoView({ behavior: "smooth", block: "center" });
      });
    });
  };

  fillCol("NOMEN", "nva-nomen-list", "nva-nomen-meta", "#B91C1C");
  fillCol("VERB", "nva-verb-list", "nva-verb-meta", "#B45309");
  fillCol("ADJEKTIV", "nva-adj-list", "nva-adj-meta", "#334155");
}

function renderTop18Chart() {
  const items = currentData.lexical_profile?.top18_content || [];
  const hasStage = (currentData.totals?.stage_tokens || 0) > 0;
  const el = document.getElementById("top18-chart");
  document.getElementById("top18-sub").textContent = hasStage
    ? "Die 18 häufigsten Inhaltswörter (Nomen, Vollverben, Adjektive), getrennt nach gesprochenem Dialog und Regieanweisungen (Nebentext)"
    : "Die 18 häufigsten Inhaltswörter farblich nach Wortart (Nomen, Vollverben, Adjektive – komplett ohne Partikeln und Pronomen)";

  if (!items.length) {
    el.innerHTML = "";
    return;
  }
  const maxV = Math.max(1, items[0].total);
  const posCol = { NOMEN: "#B91C1C", VERB: "#B45309", ADJEKTIV: "#334155" };

  const legend = hasStage
    ? `<div style="display:flex;gap:14px;margin-bottom:10px;font-size:12px;color:var(--ink-secondary);">
         <span class="legend-item"><span class="legend-dot" style="background:#B91C1C"></span>Gesprochener Dialog</span>
         <span class="legend-item"><span class="legend-dot" style="background:#94A3B8"></span>Regieanweisungen (Nebentext)</span>
       </div>`
    : `<div style="display:flex;gap:14px;margin-bottom:10px;font-size:12px;color:var(--ink-secondary);">
         <span class="legend-item"><span class="legend-dot" style="background:#B91C1C"></span>Nomen</span>
         <span class="legend-item"><span class="legend-dot" style="background:#B45309"></span>Vollverb</span>
         <span class="legend-item"><span class="legend-dot" style="background:#334155"></span>Adjektiv</span>
       </div>`;

  const gridRows = items.map((it, i) => {
    const pctAll = (it.total / maxV) * 100;
    let barInner = "";
    if (hasStage) {
      const dW = (it.dialog / Math.max(1, it.total)) * pctAll;
      const sW = (it.stage / Math.max(1, it.total)) * pctAll;
      barInner = `<div style="width:${dW.toFixed(1)}%;background:#B91C1C;height:100%"></div><div style="width:${sW.toFixed(1)}%;background:#94A3B8;height:100%"></div>`;
    } else {
      barInner = `<div style="width:${pctAll.toFixed(1)}%;background:${posCol[it.major] || "#334155"};height:100%"></div>`;
    }
    const detail = hasStage ? `${fmtInt(it.total)} (D:${it.dialog} · R:${it.stage})` : `${fmtInt(it.total)}×`;
    return `
      <div class="nva-row" data-word="${escapeAttr(it.word)}" style="grid-template-columns:24px 135px 1fr ${hasStage ? "125px" : "56px"};padding:4px 6px;">
        <span class="nva-rank">${i + 1}.</span>
        <span class="nva-word">${escapeHtml(it.word)}</span>
        <div class="mini-track" style="height:10px;display:flex;">${barInner}</div>
        <span class="nva-count" style="font-size:11.5px">${detail}</span>
      </div>`;
  }).join("");

  el.innerHTML = `${legend}<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(360px,1fr));gap:2px 24px;">${gridRows}</div>`;
  el.querySelectorAll(".nva-row").forEach(row => {
    row.addEventListener("click", () => {
      addMotif(row.dataset.word);
      document.getElementById("motif-chart").scrollIntoView({ behavior: "smooth", block: "center" });
    });
  });
}

// =========================================================================
// 5. FULL SEARCHABLE & SORTABLE WORD TABLE
// =========================================================================
document.querySelectorAll("#pos-filter-pills .pill").forEach(pill => {
  pill.addEventListener("click", () => {
    document.querySelectorAll("#pos-filter-pills .pill").forEach(p => p.classList.remove("active"));
    pill.classList.add("active");
    activePosFilter = pill.dataset.pos;
    pageIdx = 0;
    renderWordTable();
  });
});

document.getElementById("table-search").addEventListener("input", e => {
  tableSearch = e.target.value.trim().toLowerCase();
  pageIdx = 0;
  renderWordTable();
});
document.getElementById("btn-prev-page").addEventListener("click", () => {
  if (pageIdx > 0) { pageIdx--; renderWordTable(); }
});
document.getElementById("btn-next-page").addEventListener("click", () => {
  pageIdx++; renderWordTable();
});

function renderWordTable() {
  const secs = currentData.section_labels || [];
  const hasStage = currentData.totals.stage_tokens > 0;
  const thead = document.getElementById("word-thead");
  const cols = [
    { key: "word", label: "Wort", num: false },
    { key: "pos", label: "Wortart", num: false },
    { key: "total", label: "Gesamt", num: true },
  ];
  if (hasStage) {
    cols.push({ key: "dialog", label: "Dialog", num: true });
    cols.push({ key: "stage", label: "Regie", num: true });
  }
  secs.slice(0, 5).forEach((lbl, idx) => {
    cols.push({ key: `s_${idx}`, label: lbl.length > 12 ? `Abs. ${idx + 1}` : lbl, num: true });
  });

  thead.innerHTML = `<tr><th class="num" style="width:44px">#</th>${cols.map(c => {
    const arrow = sortCol === c.key ? (sortDir < 0 ? " ↓" : " ↑") : "";
    return `<th class="${c.num ? "num" : ""}" data-sort="${c.key}">${escapeHtml(c.label)}${arrow}</th>`;
  }).join("")}<th style="width:92px">Verlauf</th></tr>`;

  thead.querySelectorAll("th[data-sort]").forEach(th => {
    th.addEventListener("click", () => {
      const k = th.dataset.sort;
      if (sortCol === k) sortDir *= -1;
      else { sortCol = k; sortDir = (k === "word" || k === "pos") ? 1 : -1; }
      pageIdx = 0;
      renderWordTable();
    });
  });

  let rows = currentData.words.filter(r => {
    if (activePosFilter === "CONTENT" && !["NOMEN", "VERB", "ADJEKTIV"].includes(r[6])) return false;
    else if (activePosFilter !== "ALL" && activePosFilter !== "CONTENT" && r[6] !== activePosFilter) return false;
    if (tableSearch && !r[0].toLowerCase().includes(tableSearch) && !r[1].includes(tableSearch)) return false;
    return true;
  });

  rows.sort((a, b) => {
    if (sortCol === "word") return a[0].localeCompare(b[0], "de") * sortDir;
    if (sortCol === "pos") return a[6].localeCompare(b[6], "de") * sortDir;
    if (sortCol === "total") return (a[2] - b[2]) * sortDir;
    if (sortCol === "dialog") return (a[3] - b[3]) * sortDir;
    if (sortCol === "stage") return (a[4] - b[4]) * sortDir;
    if (sortCol.startsWith("s_")) {
      const idx = parseInt(sortCol.slice(2), 10);
      return ((a[5][idx] || 0) - (b[5][idx] || 0)) * sortDir;
    }
    return 0;
  });

  const maxPage = Math.max(0, Math.ceil(rows.length / PAGE_SIZE) - 1);
  if (pageIdx > maxPage) pageIdx = maxPage;
  const slice = rows.slice(pageIdx * PAGE_SIZE, (pageIdx + 1) * PAGE_SIZE);

  const tbody = document.getElementById("word-tbody");
  tbody.innerHTML = slice.map((r, i) => {
    const rankNum = pageIdx * PAGE_SIZE + i + 1;
    const sumSec = Math.max(1, r[5].reduce((x, y) => x + y, 0));
    const secCells = secs.slice(0, 5).map((_, idx) => `<td class="num">${r[5][idx] || 0}</td>`).join("");
    const barSegs = r[5].slice(0, 5).map((v, idx) =>
      `<div style="width:${(v / sumSec * 100).toFixed(1)}%;background:${SERIES_COLORS[idx % SERIES_COLORS.length]}"></div>`
    ).join("");
    return `
      <tr style="cursor:pointer" data-word="${escapeAttr(r[0])}" title="Klicken, um «${escapeAttr(r[0])}» im Verlauf zu vergleichen">
        <td class="num" style="color:var(--ink-muted)">${rankNum}</td>
        <td style="font-weight:500">${escapeHtml(r[0])}</td>
        <td><span class="pos-tag ${r[6]}">${escapeHtml(r[7])}</span></td>
        <td class="num" style="font-weight:600">${r[2]}</td>
        ${hasStage ? `<td class="num" style="color:var(--ink-secondary)">${r[3]}</td><td class="num" style="color:var(--ink-secondary)">${r[4]}</td>` : ""}
        ${secCells}
        <td><div style="height:8px;border-radius:3px;overflow:hidden;display:flex;background:var(--surface-subtle)">${barSegs}</div></td>
      </tr>`;
  }).join("");

  tbody.querySelectorAll("tr[data-word]").forEach(tr => {
    tr.addEventListener("click", () => {
      addMotif(tr.dataset.word);
      document.getElementById("motif-chart").scrollIntoView({ behavior: "smooth", block: "center" });
    });
  });

  const start = rows.length ? pageIdx * PAGE_SIZE + 1 : 0;
  const end = Math.min(rows.length, (pageIdx + 1) * PAGE_SIZE);
  document.getElementById("table-info").textContent = `Zeige ${fmtInt(start)}–${fmtInt(end)} von ${fmtInt(rows.length)} gefilterten Wörtern (Gesamt: ${fmtInt(currentData.totals.types)} Types)`;
  document.getElementById("btn-prev-page").disabled = pageIdx === 0;
  document.getElementById("btn-next-page").disabled = pageIdx >= maxPage;
}

// =========================================================================
// 6. KEYNESS (G²) PER SECTION / ACT
// =========================================================================
function renderKeyness() {
  const kObj = currentData.keyness_by_section || {};
  const entries = Object.entries(kObj);
  const panel = document.getElementById("keyness-panel");
  if (!entries.length) {
    panel.style.display = "none";
    return;
  }
  panel.style.display = "block";
  document.getElementById("keyness-grid").innerHTML = entries.map(([secName, list], idx) => {
    const col = SERIES_COLORS[idx % SERIES_COLORS.length];
    const itemsHtml = list.length ? list.slice(0, 7).map(item => `
      <div class="keyness-item" style="cursor:pointer" data-word="${escapeAttr(item.word)}">
        <span><strong style="font-weight:500">${escapeHtml(item.word)}</strong> <span style="color:var(--ink-muted)">(${item.act_count}×)</span></span>
        <span class="mono" style="color:${col};font-size:12px">G² ${fmtDec(item.g2, 1)}</span>
      </div>`).join("") : `<div style="font-size:12.5px;color:var(--ink-muted)">Keine signifikanten Ausreisser.</div>`;
    return `<div class="keyness-card" style="border-top:2px solid ${col}"><h4>${escapeHtml(secName)}</h4>${itemsHtml}</div>`;
  }).join("");

  document.querySelectorAll(".keyness-item[data-word]").forEach(el => {
    el.addEventListener("click", () => {
      addMotif(el.dataset.word);
      document.getElementById("motif-chart").scrollIntoView({ behavior: "smooth", block: "center" });
    });
  });
}

// =========================================================================
// 7. GRAMMAR OF PERSPECTIVE: PRONOUN & MODAL SVG CURVES (ABB. 5!)
// =========================================================================
function renderGrammarCharts() {
  const G = currentData.grammar || { pronouns: [], modals: [] };
  const secs = currentData.sections || [];

  const pronSeries = (G.pronouns || []).map((p, i) => ({
    label: p.label, color: SERIES_COLORS[i % SERIES_COLORS.length],
    abs: p.abs, rel: p.rel, total: p.total,
  }));
  const modSeries = (G.modals || []).map((m, i) => ({
    label: m.label, color: SERIES_COLORS[i % SERIES_COLORS.length],
    abs: m.abs, rel: m.rel, total: m.total,
  }));

  document.getElementById("pronoun-chart").innerHTML = buildMultiLineSvg(pronSeries, secs, 480, 235, false);
  document.getElementById("modal-chart").innerHTML = buildMultiLineSvg(modSeries, secs, 480, 235, false);

  const p0 = pronSeries[0], p1 = pronSeries[1];
  const topM = modSeries.length ? [...modSeries].sort((a, b) => b.total - a.total)[0] : null;
  document.getElementById("grammar-explain").innerHTML =
    `<strong>Einfach erklärt – Was verraten Pronomen und Modalverben?</strong> ` +
    `Pronomen zeigen, <em>aus welcher Blickrichtung</em> gesprochen wird: Steigt <strong>Wir</strong> während <strong>Ich</strong> sinkt, verstecken sich Figuren oft hinter einer Gruppe. Überwiegt <strong>Sie/Ihnen</strong> gegenüber <strong>du</strong>, herrscht Kälte oder Respekt. ` +
    `Modalverben zeigen den inneren Antrieb: <strong>wollen</strong> steht für Begehren, <strong>müssen/sollen</strong> für Zwang oder Pflicht – in diesem Werk dominiert ${topM ? `<strong>«${escapeHtml(topM.label)}»</strong> (${fmtInt(topM.total)}×)` : "kein einzelnes Modalverb"}${p0 && p1 ? `, während ${escapeHtml(p0.label)} (${fmtInt(p0.total)}×) auf ${escapeHtml(p1.label)} (${fmtInt(p1.total)}×) trifft` : ""}.`;
}

// =========================================================================
// 8. SPEAKERS STACKED BY SECTION + SPEECH STYLE SCATTER + CHAR PROFILES (ABB. 6!)
// =========================================================================
function renderSpeakersAndProfiles() {
  const spks = currentData.speakers || [];
  const secs = currentData.sections || [];
  const listEl = document.getElementById("speakers-list");
  const scatterEl = document.getElementById("speaker-scatter");
  const rightWrap = document.getElementById("spk-right-wrap");
  const profWrap = document.getElementById("char-profiles-wrap");
  const profGrid = document.getElementById("char-profiles-grid");
  const expEl = document.getElementById("speakers-explain");

  if (!spks.length) {
    document.getElementById("speakers-title").textContent = "8. Textabschnitte & Spannungsverlauf (Prosa)";
    document.getElementById("speakers-sub").textContent = "Prosa-Werk ohne dramatische Sprecherrollen – Umfang, Wortschatz und Wortlänge je Werkabschnitt";
    document.getElementById("spk-left-head").textContent = "Umfang je Abschnitt (Tokens)";
    document.getElementById("spk-right-head").textContent = "Wortschatz-Abwechslung (TTR %) je Abschnitt";
    rightWrap.style.display = "block";
    profWrap.style.display = "none";

    const maxT = Math.max(1, ...secs.map(s => s.tokens));
    listEl.innerHTML = secs.map((s, i) => `
      <div style="display:grid;grid-template-columns:125px 1fr 120px;align-items:center;gap:10px;font-size:12.5px;">
        <span style="font-weight:500">${escapeHtml(s.label)}</span>
        <div class="mini-track" style="height:10px"><div class="mini-fill" style="width:${(s.tokens / maxT * 100).toFixed(1)}%;background:${SERIES_COLORS[i % SERIES_COLORS.length]}"></div></div>
        <span class="mono" style="text-align:right;font-size:12px;color:var(--ink-secondary)">${fmtInt(s.tokens)} W (${fmtDec(s.pct, 1)}%)</span>
      </div>`).join("");

    // Render TTR by section bar chart on the right
    const maxTtr = Math.max(10, ...secs.map(s => s.ttr || 0));
    scatterEl.innerHTML = `<div style="display:flex;flex-direction:column;gap:9px;">` + secs.map((s, i) => `
      <div style="display:grid;grid-template-columns:125px 1fr 125px;align-items:center;gap:10px;font-size:12.5px;">
        <span style="font-weight:500">${escapeHtml(s.label)}</span>
        <div class="mini-track" style="height:10px"><div class="mini-fill" style="width:${((s.ttr || 0) / maxTtr * 100).toFixed(1)}%;background:#0F766E"></div></div>
        <span class="mono" style="text-align:right;font-size:12px;color:var(--ink-secondary)">TTR ${fmtDec(s.ttr, 1)}% · Ø ${fmtDec(s.avg_len, 2)} Z.</span>
      </div>`).join("") + `</div>`;

    expEl.innerHTML = `<strong>Einfach erklärt:</strong> Da es sich um einen Erzähltext (Roman/Novelle) handelt, teilt KorpusStudio das Werk in <strong>${secs.length} Abschnitte</strong> ein und vergleicht Umfang, Wortschatz-Vielfalt (TTR) und Wortlänge vom Anfang bis zum Schluss.`;
    return;
  }

  document.getElementById("speakers-title").textContent = "8. Figuren-, Sprechstil- & Diskursanalyse";
  document.getElementById("speakers-sub").textContent = `Die Top-4-Figuren tragen ${fmtDec(currentData.totals.top4_share_pct, 1)} % des gesamten Dialogs – links nach Akt/Abschnitt gestapelt, rechts Sprechstil (Replikzahl vs. Repliklänge)`;
  document.getElementById("spk-left-head").textContent = "Redeanteile nach Akt / Abschnitt (Top 12)";
  document.getElementById("spk-right-head").textContent = "Sprechstil: Anzahl Repliken vs. Ø Wörter pro Replik";
  rightWrap.style.display = "block";

  // Left: Section-stacked speaker bars (Abb. 6 left!)
  const maxW = spks[0].words || 1;
  const secLegend = secs.length >= 2
    ? `<div style="display:flex;flex-wrap:wrap;gap:10px;margin-bottom:6px;font-size:11.5px;color:var(--ink-muted);">${secs.slice(0, 5).map((s, i) => `<span class="legend-item"><span class="legend-dot" style="background:${SERIES_COLORS[i % SERIES_COLORS.length]}"></span>${escapeHtml(s.label)}</span>`).join("")}</div>`
    : "";

  listEl.innerHTML = secLegend + spks.slice(0, 12).map(s => {
    const byS = s.by_section && s.by_section.length ? s.by_section : [s.words];
    const barSegs = byS.slice(0, 5).map((w, i) =>
      `<div style="width:${(w / maxW * 100).toFixed(1)}%;background:${SERIES_COLORS[i % SERIES_COLORS.length]};height:100%" title="${escapeHtml(secs[i]?.label || `Teil ${i + 1}`)}: ${fmtInt(w)} W"></div>`
    ).join("");
    return `
      <div style="display:grid;grid-template-columns:138px 1fr 125px;align-items:center;gap:8px;font-size:12px;">
        <span style="font-weight:500;overflow:hidden;text-overflow:ellipsis;white-space:nowrap" title="${escapeAttr(s.name)}">${escapeHtml(s.name)}</span>
        <div class="mini-track" style="height:10px;display:flex;">${barSegs}</div>
        <span class="mono" style="text-align:right;font-size:11.5px;color:var(--ink-secondary)"><strong>${fmtInt(s.words)}</strong> (${fmtDec(s.pct, 1)}%)</span>
      </div>`;
  }).join("");

  // Right: Interactive Speech Style Scatter Plot (Abb. 6 right!)
  const top10 = spks.slice(0, 10);
  const W = 480, H = 290, padL = 48, padR = 26, padT = 22, padB = 40;
  const pW = W - padL - padR, pH = H - padT - padB;
  const maxRep = Math.max(10, ...top10.map(s => s.repliken || 1)) * 1.15;
  const maxAvg = Math.max(10, ...top10.map(s => s.avg_replik || 1)) * 1.18;
  const xS = r => padL + (r / maxRep) * pW;
  const yS = a => padT + pH - (a / maxAvg) * pH;

  let scGrid = "";
  for (let t = 0; t <= 4; t++) {
    const yv = (maxAvg / 4) * t;
    const y = yS(yv);
    scGrid += `<line x1="${padL}" y1="${y}" x2="${W - padR}" y2="${y}" stroke="rgba(24,24,27,0.08)"/>`;
    scGrid += `<text x="${padL - 7}" y="${y + 4}" text-anchor="end" font-size="10" fill="#71717A" font-family="var(--font-mono)">${fmtDec(yv, 0)}</text>`;
    const xv = (maxRep / 4) * t;
    const x = xS(xv);
    scGrid += `<line x1="${x}" y1="${padT}" x2="${x}" y2="${H - padB}" stroke="rgba(24,24,27,0.05)" stroke-dasharray="3 3"/>`;
    scGrid += `<text x="${x}" y="${H - padB + 15}" text-anchor="middle" font-size="10" fill="#71717A" font-family="var(--font-mono)">${fmtInt(xv)}</text>`;
  }

  let ptsSvg = "";
  const placedLabels = [];
  top10.forEach((s, i) => {
    const cx = xS(s.repliken || 1);
    const cy = yS(s.avg_replik || 1);
    const rad = Math.max(5.5, Math.min(16, Math.sqrt(s.words / maxW) * 15));
    const col = SERIES_COLORS[i % SERIES_COLORS.length];
    const shortN = s.name.length > 13 ? s.name.slice(0, 12) + "…" : s.name;
    const lblX = cx > W - 125 ? cx - rad - 5 : cx + rad + 5;
    const anchor = cx > W - 125 ? "end" : "start";
    let lblY = cy + 3.5;
    if (i < 6) {
      for (const prev of placedLabels) {
        if (Math.abs(prev.x - lblX) < 110 && Math.abs(prev.y - lblY) < 13) {
          lblY = lblY < prev.y ? prev.y - 14 : prev.y + 14;
        }
      }
      lblY = Math.max(padT + 10, Math.min(H - padB - 6, lblY));
      placedLabels.push({ x: lblX, y: lblY });
    }
    ptsSvg += `
      <circle cx="${cx.toFixed(1)}" cy="${cy.toFixed(1)}" r="${rad.toFixed(1)}" fill="${col}" fill-opacity="0.78" stroke="#FFFFFF" stroke-width="1.5">
        <title>${escapeHtml(s.name)}: ${fmtInt(s.words)} Wörter (${fmtDec(s.pct, 1)} %) · ${fmtInt(s.repliken)} Repliken · Ø ${fmtDec(s.avg_replik, 1)} W/Replik</title>
      </circle>
      ${i < 6 ? `<text x="${lblX.toFixed(1)}" y="${lblY.toFixed(1)}" text-anchor="${anchor}" font-size="10" font-weight="500" fill="#18181B">${escapeHtml(shortN)}</text>` : ""}`;
  });

  scatterEl.innerHTML = `
    <svg viewBox="0 0 ${W} ${H}" style="width:100%;height:auto;max-height:300px;display:block;border:1px solid var(--border);border-radius:var(--radius-md);background:var(--bg);">
      ${scGrid}${ptsSvg}
      <text x="${padL + pW / 2}" y="${H - 6}" text-anchor="middle" font-size="10.5" fill="#71717A">Anzahl Redebeiträge (Repliken)</text>
      <text x="13" y="${padT + pH / 2}" transform="rotate(-90 13 ${padT + pH / 2})" text-anchor="middle" font-size="10.5" fill="#71717A">Ø Wörter / Replik</text>
    </svg>`;

  // Character Vocabulary Profiles (Top 6-8 main characters)
  const profs = currentData.char_profiles || [];
  if (profs.length) {
    profWrap.style.display = "block";
    profGrid.innerHTML = profs.slice(0, 6).map(cp => {
      const tw = (cp.top_words || []).map(item => {
        const w = Array.isArray(item) ? item[0] : item.word;
        const c = Array.isArray(item) ? item[1] : item.count;
        return `<button type="button" class="char-pill" data-word="${escapeAttr(w)}">${escapeHtml(w)} <span class="mono" style="color:var(--ink-muted)">${c}×</span></button>`;
      }).join("");
      return `
        <div class="char-card">
          <div class="char-head">
            <span class="char-name">${escapeHtml(cp.speaker)}</span>
            <span class="mono" style="font-size:11.5px;color:var(--accent)">${fmtDec(cp.pct, 1)} %</span>
          </div>
          <div class="char-stat mono">${fmtInt(cp.words)} W · ${fmtInt(cp.repliken)} Repliken · Ø ${fmtDec(cp.avg_replik, 1)} W${cp.ttr ? ` · TTR ${fmtDec(cp.ttr, 1)}%` : ""}</div>
          <div class="char-words">${tw}</div>
        </div>`;
    }).join("");

    profGrid.querySelectorAll(".char-pill").forEach(btn => {
      btn.addEventListener("click", () => {
        addMotif(btn.dataset.word);
        document.getElementById("motif-chart").scrollIntoView({ behavior: "smooth", block: "center" });
      });
    });
  } else {
    profWrap.style.display = "none";
  }

  const mostFreq = [...top10].sort((a, b) => (b.repliken || 0) - (a.repliken || 0))[0];
  const longestSpk = [...top10].sort((a, b) => (b.avg_replik || 0) - (a.avg_replik || 0))[0];
  expEl.innerHTML =
    `<strong>Einfach erklärt – Wie liest man das Sprechstil-Diagramm?</strong> ` +
    `Weit <strong>rechts</strong> stehen Figuren, die sehr oft das Wort ergreifen (hier <strong>${escapeHtml(mostFreq.name)}</strong> mit ${fmtInt(mostFreq.repliken)} Repliken). ` +
    `Weit <strong>oben</strong> stehen Figuren, die lange Reden/Monologe halten (hier <strong>${escapeHtml(longestSpk.name)}</strong> mit Ø ${fmtDec(longestSpk.avg_replik, 1)} Wörtern pro Beitrag). ` +
    `Je grösser der Kreis, desto grösser der gesamte Redeanteil im Stück.`;
}

// =========================================================================
// 9. STAGE DIRECTIONS (NEBENTEXT) & CONTENT BIGRAMS
// =========================================================================
function renderStageAndBigrams() {
  const sp = currentData.stage_profile;
  const stagePanel = document.getElementById("stage-panel");
  const stageEl = document.getElementById("stage-content");

  if (!sp || !sp.tokens) {
    stagePanel.style.display = "none";
  } else {
    stagePanel.style.display = "block";
    document.getElementById("stage-sub").textContent = `${fmtInt(sp.tokens)} Wörter Nebentext (${fmtDec(sp.pct, 1)} % des gesamten Stücks) – häufigste Bühnenwörter & Regie-Wortpaare`;
    const maxS = sp.top_words.length ? sp.top_words[0].stage : 1;
    const wordsHtml = sp.top_words.slice(0, 8).map(w => `
      <div class="nva-row" data-word="${escapeAttr(w.word)}" style="grid-template-columns:130px 1fr 92px;padding:3px 4px;">
        <span class="nva-word">${escapeHtml(w.word)}</span>
        <div class="mini-track" style="height:7px"><div class="mini-fill" style="width:${(w.stage / maxS * 100).toFixed(1)}%;background:#334155"></div></div>
        <span class="mono" style="text-align:right;font-size:11.5px;color:var(--ink-secondary)">${w.stage}× (${fmtDec(w.stage_share, 0)}% R)</span>
      </div>`).join("");

    const bgHtml = (sp.bigrams || []).length
      ? `<div style="margin-top:12px;padding-top:10px;border-top:1px solid var(--border);display:flex;flex-wrap:wrap;gap:6px;">
           <span style="font-size:12px;color:var(--ink-muted);width:100%">Typische Regie-Wendungen:</span>
           ${sp.bigrams.slice(0, 8).map(([p, c]) => `<span class="source-tag">${escapeHtml(p)} (${c}×)</span>`).join("")}
         </div>`
      : "";

    stageEl.innerHTML = `<div style="display:flex;flex-direction:column;gap:4px;">${wordsHtml}</div>${bgHtml}`;
    stageEl.querySelectorAll(".nva-row").forEach(row => {
      row.addEventListener("click", () => {
        addMotif(row.dataset.word);
        document.getElementById("motif-chart").scrollIntoView({ behavior: "smooth", block: "center" });
      });
    });
  }

  const bgs = currentData.bigrams || [];
  const maxB = bgs.length ? bgs[0][1] : 1;
  document.getElementById("bigrams-list").innerHTML = bgs.slice(0, 12).map(([pair, cnt]) => `
    <div style="display:grid;grid-template-columns:185px 1fr 38px;align-items:center;gap:10px;font-size:12.5px;">
      <span style="font-weight:500;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${escapeHtml(pair)}</span>
      <div class="mini-track" style="height:7px"><div class="mini-fill" style="width:${(cnt / maxB * 100).toFixed(1)}%;background:var(--accent)"></div></div>
      <span class="mono" style="text-align:right;color:var(--ink-secondary)">${cnt}</span>
    </div>`).join("") || `<div style="font-size:12.5px;color:var(--ink-muted)">Keine häufigen Wortpaare.</div>`;
}

// =========================================================================
// EXPORT CSV (INSTANT CLIENT-SIDE UTF-8 BOM) & PRINT
// =========================================================================
document.getElementById("btn-export-csv").addEventListener("click", () => {
  if (!currentData) return;
  try {
    const csvCell = v => `"${String(v ?? "").replace(/"/g, '""')}"`;
    const header = ["Rang", "Wort", "Wortart", "Unterwortart", "Inhaltswort", "Gesamt", "Dialog", "Regie", ...(currentData.section_labels || [])];
    const lines = [header.map(csvCell).join(";")];
    (currentData.words || []).forEach((r, idx) => {
      const isC = ["NOMEN", "VERB", "ADJEKTIV"].includes(r[6]) ? "Ja" : "Nein";
      const row = [idx + 1, r[0], r[6], r[7], isC, r[2], r[3], r[4], ...(r[5] || [])];
      lines.push(row.map(csvCell).join(";"));
    });
    const blob = new Blob(["\ufeff" + lines.join("\r\n")], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${currentData.title.replace(/[^a-zA-Z0-9äöüÄÖÜß_-]/g, "_")}_Wortliste.csv`;
    a.click();
    URL.revokeObjectURL(url);
  } catch (err) {
    setStatus("CSV-Export fehlgeschlagen.", true);
  }
});

document.getElementById("btn-print").addEventListener("click", () => window.print());

// =========================================================================
// GLOSSARY MODAL
// =========================================================================
const glossModal = document.getElementById("glossary-modal");
document.getElementById("btn-open-glossary").addEventListener("click", () => glossModal.classList.add("open"));
document.getElementById("btn-close-glossary").addEventListener("click", () => glossModal.classList.remove("open"));
glossModal.addEventListener("click", e => { if (e.target === glossModal) glossModal.classList.remove("open"); });

// =========================================================================
// LIBRARY CATALOG MODAL
// =========================================================================
const libModal = document.getElementById("library-modal");
let libraryCache = null;
let activeLibTab = "schullektueren";

async function openLibraryModal() {
  libModal.classList.add("open");
  if (!libraryCache) {
    document.getElementById("lib-grid").innerHTML = `<div style="padding:20px;color:var(--ink-muted);font-size:13px;">Lade Bibliothekskatalog...</div>`;
    try {
      const res = await fetch("/api/library");
      libraryCache = await res.json();
      const cnt = libraryCache.dracor_ger_count || 0;
      const tabBtn = document.querySelector('#lib-tabs [data-libtab="dracor_ger"]');
      if (tabBtn && cnt) tabBtn.textContent = `Alle deutschen Dramen (${fmtInt(cnt)})`;
    } catch (e) {
      document.getElementById("lib-grid").innerHTML = `<div style="padding:20px;color:var(--accent);font-size:13px;">Katalog konnte nicht geladen werden.</div>`;
      return;
    }
  }
  renderLibraryGrid();
}

function closeLibraryModal() { libModal.classList.remove("open"); }

function renderLibraryGrid() {
  if (!libraryCache) return;
  const q = (document.getElementById("lib-filter").value || "").trim().toLowerCase();
  const list = (libraryCache[activeLibTab] || []).filter(it => {
    if (!q) return true;
    return `${it.title} ${it.author} ${it.genre || ""}`.toLowerCase().includes(q);
  });
  const grid = document.getElementById("lib-grid");
  if (!list.length) {
    grid.innerHTML = `<div style="padding:20px;color:var(--ink-muted);font-size:13px;">Keine Treffer in dieser Kategorie.</div>`;
    return;
  }
  grid.innerHTML = list.map(it => `
    <button type="button" class="lib-card" data-source="${escapeAttr(it.source)}" data-corpus="${escapeAttr(it.corpus || "ger")}" data-id="${escapeAttr(it.id)}" data-title="${escapeAttr(it.title)}" data-author="${escapeAttr(it.author || "")}">
      <div class="lib-card-title">${escapeHtml(it.title)}</div>
      <div class="lib-card-author">${escapeHtml(it.author || "")}</div>
      <div class="lib-card-meta">
        <span>${escapeHtml([it.year, it.genre].filter(Boolean).join(" · "))}</span>
        <span class="${it.source === "preset" ? "source-tag ref" : "source-tag"}">${escapeHtml(it.badge || it.source)}</span>
      </div>
    </button>`).join("");

  grid.querySelectorAll(".lib-card").forEach(card => {
    card.addEventListener("click", () => {
      closeLibraryModal();
      searchInput.value = card.dataset.title;
      loadBook(card.dataset.source, card.dataset.id, card.dataset.title, card.dataset.corpus, card.dataset.author);
    });
  });
}

document.getElementById("btn-open-library").addEventListener("click", openLibraryModal);
document.getElementById("btn-close-library").addEventListener("click", closeLibraryModal);
libModal.addEventListener("click", e => { if (e.target === libModal) closeLibraryModal(); });
document.querySelectorAll("#lib-tabs .pill").forEach(btn => {
  btn.addEventListener("click", () => {
    document.querySelectorAll("#lib-tabs .pill").forEach(b => b.classList.remove("active"));
    btn.classList.add("active");
    activeLibTab = btn.dataset.libtab;
    renderLibraryGrid();
  });
});
document.getElementById("lib-filter").addEventListener("input", renderLibraryGrid);

// =========================================================================
// UPLOAD MODAL (EPUB / PDF / DOCX / TXT / PASTE)
// =========================================================================
const modal = document.getElementById("upload-modal");
const fileInput = document.getElementById("file-input");
const dropzone = document.getElementById("dropzone");

const openModal = () => modal.classList.add("open");
const closeModal = () => modal.classList.remove("open");

document.getElementById("btn-open-upload").addEventListener("click", openModal);
document.getElementById("btn-close-upload").addEventListener("click", closeModal);
document.getElementById("btn-cancel-upload").addEventListener("click", closeModal);
modal.addEventListener("click", e => { if (e.target === modal) closeModal(); });

dropzone.addEventListener("click", () => fileInput.click());
dropzone.addEventListener("dragover", e => { e.preventDefault(); dropzone.classList.add("dragover"); });
dropzone.addEventListener("dragleave", () => dropzone.classList.remove("dragover"));
dropzone.addEventListener("drop", e => {
  e.preventDefault();
  dropzone.classList.remove("dragover");
  if (e.dataTransfer.files.length) handleFileUpload(e.dataTransfer.files[0]);
});
fileInput.addEventListener("change", () => {
  if (fileInput.files.length) handleFileUpload(fileInput.files[0]);
});

async function handleFileUpload(file) {
  closeModal();
  if (file.size > 3.2 * 1024 * 1024) {
    setStatus(`«${file.name}» ist grösser als 3,2 MB (${fmtDec(file.size / (1024 * 1024), 1)} MB). Bitte ein komprimiertes EPUB/DOCX/TXT hochladen oder den Text direkt einfügen.`, true);
    return;
  }
  setStatus(`Lese «${file.name}» ein und berechne komplette Korpusanalyse...`);
  try {
    const arrBuf = await file.arrayBuffer();
    const bytes = new Uint8Array(arrBuf);
    let binary = "";
    const chunk = 0x8000;
    for (let i = 0; i < bytes.length; i += chunk) {
      binary += String.fromCharCode.apply(null, bytes.subarray(i, i + chunk));
    }
    const b64 = btoa(binary);
    const res = await fetch("/api/analyze-file", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ filename: file.name, content_base64: b64 }),
    });
    const data = await res.json();
    if (!res.ok || data.error) {
      setStatus(data.error || "Datei konnte nicht analysiert werden.", true);
      return;
    }
    setStatus("");
    applyAnalysisData(data);
    document.querySelectorAll(".quick-chip").forEach(c => c.classList.remove("active"));
  } catch (err) {
    setStatus(`Upload-Fehler: ${err.message}`, true);
  }
}

document.getElementById("btn-run-paste").addEventListener("click", async () => {
  const title = document.getElementById("paste-title").value.trim() || "Eigener Text";
  const text = document.getElementById("paste-text").value.trim();
  if (text.length < 20) {
    setStatus("Bitte mindestens ein paar Sätze Text einfügen.", true);
    return;
  }
  closeModal();
  setStatus(`Analysiere «${title}»...`);
  try {
    const res = await fetch("/api/analyze-text", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ title, text }),
    });
    const data = await res.json();
    if (!res.ok || data.error) {
      setStatus(data.error || "Analyse fehlgeschlagen.", true);
      return;
    }
    setStatus("");
    applyAnalysisData(data);
    document.querySelectorAll(".quick-chip").forEach(c => c.classList.remove("active"));
  } catch (err) {
    setStatus(`Fehler: ${err.message}`, true);
  }
});

// Utilities
function escapeHtml(str) {
  return String(str ?? "").replace(/[&<>"']/g, m => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[m]));
}
function escapeAttr(str) {
  return escapeHtml(str);
}

// Initial load: Dürrenmatt reference analysis
loadBook("preset", "duerrenmatt-besuch", "Der Besuch der alten Dame");
