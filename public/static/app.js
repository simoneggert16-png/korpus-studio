/* KorpusStudio Client Logic */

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
  return Math.round(n).toString().replace(/\B(?=(\d{3})+(?!\d))/g, "'");
}
function fmtDec(n, d = 1) {
  return Number(n).toFixed(d).replace(".", ",");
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
// LIVE BOOK SEARCH (DraCor 650+ Dramas + Wikisource + Dürrenmatt Preset)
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

searchInput.addEventListener("focus", () => {
  runBookSearch(searchInput.value);
});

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
// LOAD & RENDER ANALYSIS
// =========================================================================
async function loadBook(source, id, label = "", corpus = "ger", author = "") {
  setStatus(`Analysiere «${label || id}» — lade Volltext und berechne Wortarten, Keyness & Verläufe...`);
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

  // KPIs
  const T = data.totals;
  const PS = data.pos_summary;
  document.getElementById("kpi-tokens").textContent = fmtInt(T.tokens);
  if (T.stage_tokens > 0) {
    const stgPct = fmtDec(T.stage_tokens / T.tokens * 100, 1);
    document.getElementById("kpi-tokens-sub").textContent = `${fmtInt(T.dialog_tokens)} Dialog · ${fmtInt(T.stage_tokens)} Regie (${stgPct} %)`;
  } else {
    document.getElementById("kpi-tokens-sub").textContent = `${data.sections.length} Abschnitte · Ø ${fmtDec(T.avg_word_len, 2)} Zeichen/Wort`;
  }

  document.getElementById("kpi-content").textContent = `${fmtInt(PS.content_tokens)} (${fmtDec(PS.content_pct, 1)} %)`;
  document.getElementById("kpi-content-sub").textContent = `${fmtDec(PS.content_types_pct, 1)} % des gesamten Wortschatzes (${fmtInt(PS.content_types)} Types)`;

  document.getElementById("kpi-types").textContent = `${fmtInt(T.types)} · ${fmtDec(T.ttr, 1)} %`;
  document.getElementById("kpi-types-sub").textContent = `${fmtInt(T.hapax)} Einmalwörter (${fmtDec(T.hapax_pct, 1)} % Hapax)`;

  const z = data.zipf || {};
  document.getElementById("kpi-zipf").textContent = z.r2_core ? `R² = ${fmtDec(z.r2_core, 3)}` : "–";
  document.getElementById("kpi-zipf-sub").textContent = z.alpha_core ? `Exponent α = ${fmtDec(z.alpha_core, 2)} (Ideal ≈ 1,00)` : "Sprachökonomie-Fit";

  renderPosArchitecture();
  renderMotifSection();
  renderNvaColumns();
  renderWordTable();
  renderKeyness();
  renderSpeakers();
  renderGrammarAndBigrams();
}

// =========================================================================
// 1. WORD-CLASS ARCHITECTURE (SWISS GRAMMAR)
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

  document.getElementById("pos-explain").innerHTML =
    `<strong>Einfach erklärt:</strong> Funktionswörter wie Artikel (<em>die, der, ein</em>), Pronomen (<em>ich, sie, sich</em>) und Partikeln (<em>und, in, nicht, zu</em>) machen zwar <strong>${fmtDec(PS.func_pct, 1)} %</strong> aller gezählten Wörter aus, wiederholen sich aber ständig. Der eigentliche Inhalt steckt in den <strong>Nomen, Vollverben und Adjektiven</strong> – sie tragen <strong>${fmtDec(PS.content_types_pct, 1)} %</strong> des gesamten Wortschatzes. Personalpronomen (wie <em>er</em> oder <em>sie</em>) ersetzen zwar Nomen, werden aber getrennt ausgewiesen, damit die Inhaltslisten klar bleiben.`;
}

// =========================================================================
// 2. HERO INTERACTIVE MOTIF PROGRESSION CHART (PURE SVG)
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
  // Match canonical display form if present in corpus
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

  // Compute series (normalized per 1,000 words per section; supports prefix match if exact word missing!)
  const series = activeMotifs.map((label, idx) => {
    const low = label.toLowerCase();
    const exact = currentData.words.find(r => r[1] === low);
    let secCounts = new Array(nSec).fill(0);
    if (exact) {
      secCounts = exact[5].slice();
    } else {
      // Prefix fallback (e.g. "gerecht" matches Gerechtigkeit, gerechtes)
      currentData.words.forEach(r => {
        if (r[1].startsWith(low)) {
          for (let i = 0; i < nSec; i++) secCounts[i] += r[5][i];
        }
      });
    }
    const rel = secCounts.map((c, i) => Number((c / Math.max(1, secs[i].tokens) * 1000).toFixed(2)));
    return { label, color: SERIES_COLORS[idx % SERIES_COLORS.length], abs: secCounts, rel, total: secCounts.reduce((a, b) => a + b, 0) };
  });

  const maxVal = Math.max(1.5, ...series.flatMap(s => s.rel)) * 1.18;
  const W = 920, H = 290;
  const padL = 54, padR = 26, padT = 18, padB = 40;
  const plotW = W - padL - padR;
  const plotH = H - padT - padB;

  const xPos = i => padL + (nSec === 1 ? plotW / 2 : (i / (nSec - 1)) * plotW);
  const yPos = v => padT + plotH - (v / maxVal) * plotH;

  // Horizontal grid lines
  const ticks = 4;
  let gridSvg = "";
  for (let t = 0; t <= ticks; t++) {
    const val = (maxVal / ticks) * t;
    const y = yPos(val);
    gridSvg += `<line x1="${padL}" y1="${y}" x2="${W - padR}" y2="${y}" stroke="rgba(24,24,27,0.08)" stroke-width="1"/>`;
    gridSvg += `<text x="${padL - 8}" y="${y + 4}" text-anchor="end" font-size="11" fill="#71717A" font-family="var(--font-mono)">${fmtDec(val, 1)}</text>`;
  }

  // X axis labels
  let xSvg = "";
  secs.forEach((s, i) => {
    const x = xPos(i);
    xSvg += `<line x1="${x}" y1="${padT}" x2="${x}" y2="${H - padB}" stroke="rgba(24,24,27,0.05)" stroke-dasharray="3 3"/>`;
    xSvg += `<text x="${x}" y="${H - padB + 18}" text-anchor="middle" font-size="11.5" fill="#52525B">${escapeHtml(s.label)}</text>`;
    xSvg += `<text x="${x}" y="${H - padB + 32}" text-anchor="middle" font-size="10.5" fill="#A1A1AA" font-family="var(--font-mono)">${fmtInt(s.tokens)} W</text>`;
  });

  // Lines & points
  let linesSvg = "";
  series.forEach(s => {
    const pts = s.rel.map((v, i) => `${xPos(i).toFixed(1)},${yPos(v).toFixed(1)}`).join(" ");
    linesSvg += `<polyline fill="none" stroke="${s.color}" stroke-width="2.4" stroke-linejoin="round" stroke-linecap="round" points="${pts}"/>`;
    s.rel.forEach((v, i) => {
      const cx = xPos(i), cy = yPos(v);
      linesSvg += `
        <g>
          <circle cx="${cx}" cy="${cy}" r="4.5" fill="#FFFFFF" stroke="${s.color}" stroke-width="2.2">
            <title>${escapeHtml(s.label)} · ${escapeHtml(secs[i].label)}: ${s.abs[i]}× (${fmtDec(v, 2)} pro 1'000 Wörter)</title>
          </circle>
        </g>`;
    });
  });

  // Y axis label
  const yLabel = `<text x="14" y="${padT + plotH / 2}" transform="rotate(-90 14 ${padT + plotH / 2})" text-anchor="middle" font-size="11" fill="#71717A">pro 1'000 Wörter</text>`;

  chartEl.innerHTML = `
    <svg viewBox="0 0 ${W} ${H}" style="width:100%;height:auto;max-height:310px;display:block;">
      ${gridSvg}${xSvg}${linesSvg}${yLabel}
    </svg>
    <div style="display:flex;flex-wrap:wrap;gap:14px;margin-top:8px;font-size:12px;color:var(--ink-muted);">
      ${series.map(s => `<span><strong style="color:${s.color}">${escapeHtml(s.label)}</strong>: ${s.total}× gesamt (${s.abs.join(" · ")})</span>`).join("")}
    </div>`;
}

// =========================================================================
// 3. TOP 12 NOMEN / VOLLVERBEN / ADJEKTIVE (ZERO PARTIKELN / PRONOMEN)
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

// =========================================================================
// 4. FULL SEARCHABLE & SORTABLE WORD TABLE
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
    tr.addEventListener("click", () => addMotif(tr.dataset.word));
  });

  const start = rows.length ? pageIdx * PAGE_SIZE + 1 : 0;
  const end = Math.min(rows.length, (pageIdx + 1) * PAGE_SIZE);
  document.getElementById("table-info").textContent = `Zeige ${fmtInt(start)}–${fmtInt(end)} von ${fmtInt(rows.length)} gefilterten Wörtern (Gesamt: ${fmtInt(currentData.words.length)} Types)`;
  document.getElementById("btn-prev-page").disabled = pageIdx === 0;
  document.getElementById("btn-next-page").disabled = pageIdx >= maxPage;
}

// =========================================================================
// 5. KEYNESS (G²) PER SECTION / ACT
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
// 6. SPEAKERS & GRAMMAR / BIGRAMS
// =========================================================================
function renderSpeakers() {
  const spks = currentData.speakers || [];
  const el = document.getElementById("speakers-list");
  if (!spks.length) {
    document.getElementById("speakers-title").textContent = "Textabschnitte im Überblick";
    document.getElementById("speakers-sub").textContent = "Prosa-Text (keine dramatischen Sprecherrollen) – Umfang und Wortschatz je Abschnitt";
    const maxT = Math.max(1, ...currentData.sections.map(s => s.tokens));
    el.innerHTML = currentData.sections.map((s, i) => `
      <div style="display:grid;grid-template-columns:120px 1fr 110px;align-items:center;gap:10px;font-size:13px;">
        <span style="font-weight:500">${escapeHtml(s.label)}</span>
        <div class="mini-track" style="height:10px"><div class="mini-fill" style="width:${(s.tokens/maxT*100).toFixed(1)}%;background:${SERIES_COLORS[i % SERIES_COLORS.length]}"></div></div>
        <span class="mono" style="text-align:right;font-size:12px;color:var(--ink-secondary)">${fmtInt(s.tokens)} W</span>
      </div>`).join("");
    return;
  }

  document.getElementById("speakers-title").textContent = "Figuren-Redeanteile (Top 12 Sprecher)";
  document.getElementById("speakers-sub").textContent = `Gesprochene Dialogwörter, prozentualer Anteil und durchschnittliche Repliklänge`;
  const maxW = spks[0].words || 1;
  el.innerHTML = spks.slice(0, 12).map(s => `
    <div style="display:grid;grid-template-columns:150px 1fr 145px;align-items:center;gap:10px;font-size:12.5px;">
      <span style="font-weight:500;overflow:hidden;text-overflow:ellipsis;white-space:nowrap" title="${escapeAttr(s.name)}">${escapeHtml(s.name)}</span>
      <div class="mini-track" style="height:10px"><div class="mini-fill" style="width:${(s.words / maxW * 100).toFixed(1)}%;background:var(--slate)"></div></div>
      <span class="mono" style="text-align:right;font-size:12px;color:var(--ink-secondary)"><strong>${fmtInt(s.words)}</strong> (${fmtDec(s.pct, 1)}%) · Ø ${fmtDec(s.avg_replik, 1)}</span>
    </div>`).join("");
}

function renderGrammarAndBigrams() {
  const G = currentData.grammar || { pronouns: [], modals: [] };
  const secs = currentData.section_labels || [];
  const gBox = document.getElementById("grammar-box");

  const mkRows = (arr) => arr.map(item => `
    <div style="display:flex;justify-content:space-between;font-size:12.5px;padding:3px 0;border-bottom:1px solid var(--border)">
      <span>${escapeHtml(item.label)}</span>
      <span class="mono" style="color:var(--ink-secondary)"><strong>${fmtInt(item.total)}×</strong> (${item.rel.map(v => fmtDec(v, 1)).join(" → ")} /1k)</span>
    </div>`).join("");

  gBox.innerHTML = `
    <div style="font-size:12px;color:var(--ink-muted);margin-bottom:6px;">Pronomen (Gesamt · Verlauf pro 1'000 W über ${secs.length} Abschnitte)</div>
    ${mkRows(G.pronouns || [])}
    <div style="font-size:12px;color:var(--ink-muted);margin:12px 0 6px;">Modalverben (Begehren, Zwang, Möglichkeit)</div>
    ${mkRows(G.modals || [])}`;

  const bgs = currentData.bigrams || [];
  const maxB = bgs.length ? bgs[0][1] : 1;
  document.getElementById("bigrams-list").innerHTML = bgs.slice(0, 10).map(([pair, cnt]) => `
    <div style="display:grid;grid-template-columns:165px 1fr 34px;align-items:center;gap:10px;font-size:12.5px;">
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

function closeLibraryModal() {
  libModal.classList.remove("open");
}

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
  setStatus(`Lese «${file.name}» ein und berechne Korpusanalyse...`);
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
