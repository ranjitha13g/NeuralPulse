/* ═══════════════════════════════════════════════════════════════
   NeuralPulse — Real-Time AI Intelligence Dashboard
   All data fetching, rendering, charts, CRUD interactions
   ═══════════════════════════════════════════════════════════════ */

"use strict";

// ─── State ───────────────────────────────────────────────────────────────
const state = {
  models:   [],
  datasets: [],
  arxiv:    [],
  pwc:      [],
  files:    {},
  currentFile: null,
};

// ─── Chart instances ──────────────────────────────────────────────────────
let downloadsChart = null;
let pipelineChart  = null;

// ─── Bootstrap toast helper ───────────────────────────────────────────────
function showToast(msg, type = "success") {
  const el  = document.getElementById("toastEl");
  const msgEl = document.getElementById("toast-msg");
  msgEl.textContent = msg;
  el.className = `toast align-items-center text-bg-${type} border-0`;
  bootstrap.Toast.getOrCreateInstance(el, { delay: 3000 }).show();
}

// ─── Clock ────────────────────────────────────────────────────────────────
function updateClock() {
  const el = document.getElementById("clock");
  if (el) el.textContent = new Date().toUTCString().replace(" GMT", " UTC");
}
setInterval(updateClock, 1000);
updateClock();

// ─── Last-updated badge ───────────────────────────────────────────────────
function markUpdated() {
  const el = document.getElementById("last-updated");
  if (el) el.textContent = "Updated " + new Date().toLocaleTimeString();
}

// ─── Pipeline colour map (NeuralPulse light palette) ────────────────────────
const PIPELINE_COLORS = {
  "text-generation":        "#2563eb",
  "text-classification":    "#16a34a",
  "image-classification":   "#d97706",
  "image-to-text":          "#7c3aed",
  "fill-mask":              "#dc2626",
  "token-classification":   "#0891b2",
  "question-answering":     "#059669",
  "translation":            "#ca8a04",
  "summarization":          "#db2777",
  "feature-extraction":     "#475569",
  "text2text-generation":   "#0d9488",
  "unknown":                "#94a3b8",
};

function pipelineColor(tag) {
  return PIPELINE_COLORS[tag] || "#8b949e";
}

function pipelineBadge(tag) {
  const color = pipelineColor(tag || "unknown");
  return `<span class="pipeline-badge" style="background:${color}22;color:${color};border:1px solid ${color}44">${tag || "unknown"}</span>`;
}

function tagBadges(tags) {
  return (tags || []).slice(0, 4).map(t =>
    `<span class="tag-badge">${t}</span>`
  ).join("");
}

function fmt(n) {
  if (n === undefined || n === null) return "—";
  if (n >= 1_000_000) return (n / 1_000_000).toFixed(1) + "M";
  if (n >= 1_000)     return (n / 1_000).toFixed(1) + "K";
  return n.toLocaleString();
}

function shortDate(iso) {
  if (!iso) return "—";
  try { return new Date(iso).toLocaleDateString(); } catch { return iso.slice(0, 10); }
}

// ═══════════════════════════════════════════════════════════════════════════
// TRENDING MODELS
// ═══════════════════════════════════════════════════════════════════════════

async function loadModels() {
  try {
    const data = await apiFetch("/api/trending-models?limit=15");
    state.models = data.models || [];
    renderModels();
    renderDownloadsChart();
    renderPipelineChart();
    document.getElementById("stat-models").textContent = state.models.length;
  } catch (e) {
    document.getElementById("models-tbody").innerHTML =
      `<tr><td colspan="5" class="text-center text-danger py-3">${e.message}</td></tr>`;
  }
}

function rankBadge(i) {
  if (i === 0) return `<span class="rank-badge gold">#1</span>`;
  if (i === 1) return `<span class="rank-badge silver">#2</span>`;
  if (i === 2) return `<span class="rank-badge bronze">#3</span>`;
  return `<span class="rank-badge">#${i + 1}</span>`;
}

function renderModels(rows) {
  const data = rows || state.models;
  const tbody = document.getElementById("models-tbody");
  if (!data.length) {
    tbody.innerHTML = `<tr><td colspan="6" class="text-center py-3" style="color:var(--text-muted)">No data</td></tr>`;
    return;
  }
  tbody.innerHTML = data.map((m, i) => `
    <tr>
      <td>${rankBadge(i)}</td>
      <td><a href="https://huggingface.co/${m.id}" target="_blank" class="model-link">${m.id}</a></td>
      <td>${pipelineBadge(m.pipeline_tag)}</td>
      <td><span class="num">${fmt(m.likes)}</span></td>
      <td><span class="num">${fmt(m.downloads)}</span></td>
      <td>${tagBadges(m.tags)}</td>
    </tr>`).join("");
}

function renderDownloadsChart() {
  const top = [...state.models].sort((a, b) => (b.downloads || 0) - (a.downloads || 0)).slice(0, 10);
  const labels = top.map(m => m.id.split("/").pop());
  const values = top.map(m => m.downloads || 0);

  const ctx = document.getElementById("downloadsChart").getContext("2d");
  if (downloadsChart) downloadsChart.destroy();
  downloadsChart = new Chart(ctx, {
    type: "bar",
    data: {
      labels,
      datasets: [{
        label: "Downloads",
        data: values,
        backgroundColor: "rgba(37,99,235,0.75)",
        borderColor: "rgba(37,99,235,1)",
        borderWidth: 1,
        borderRadius: 8,
        hoverBackgroundColor: "rgba(124,58,237,0.8)",
      }],
    },
    options: {
      responsive: true, maintainAspectRatio: false,
      plugins: { legend: { display: false },
        tooltip: { callbacks: { label: ctx => " " + fmt(ctx.parsed.y) } } },
      scales: {
        x: { ticks: { color: "#475569", font: { size: 11, family: "JetBrains Mono" }, maxRotation: 30 }, grid: { color: "rgba(203,213,225,.6)" } },
        y: { ticks: { color: "#475569", font: { family: "JetBrains Mono" }, callback: v => fmt(v) }, grid: { color: "rgba(203,213,225,.6)" } },
      },
    },
  });
}

function renderPipelineChart() {
  const counts = {};
  state.models.forEach(m => {
    const tag = m.pipeline_tag || "unknown";
    counts[tag] = (counts[tag] || 0) + 1;
  });
  const labels = Object.keys(counts);
  const values = Object.values(counts);
  const colors = labels.map(pipelineColor);

  const ctx = document.getElementById("pipelineChart").getContext("2d");
  if (pipelineChart) pipelineChart.destroy();
  pipelineChart = new Chart(ctx, {
    type: "doughnut",
    data: {
      labels,
      datasets: [{
        data: values,
        backgroundColor: colors.map(c => c + "cc"),
        borderColor: colors,
        borderWidth: 1,
      }],
    },
    options: {
      responsive: true, maintainAspectRatio: false,
      plugins: {
        legend: { position: "bottom", labels: { color: "#334155", font: { size: 11, family: "Inter" }, padding: 10, boxWidth: 10, borderRadius: 3 } },
        tooltip: { callbacks: { label: ctx => " " + ctx.label + ": " + ctx.parsed } },
      },
      cutout: "65%",
    },
  });
}

// ═══════════════════════════════════════════════════════════════════════════
// DATASETS
// ═══════════════════════════════════════════════════════════════════════════

async function loadDatasets() {
  try {
    const data = await apiFetch("/api/trending-datasets?limit=15");
    state.datasets = data.datasets || [];
    renderDatasets();
    document.getElementById("stat-datasets").textContent = state.datasets.length;
  } catch (e) {
    document.getElementById("datasets-tbody").innerHTML =
      `<tr><td colspan="4" class="text-center text-danger py-3">${e.message}</td></tr>`;
  }
}

function renderDatasets() {
  const tbody = document.getElementById("datasets-tbody");
  if (!state.datasets.length) {
    tbody.innerHTML = `<tr><td colspan="5" class="text-center py-3" style="color:var(--text-muted)">No data</td></tr>`;
    return;
  }
  tbody.innerHTML = state.datasets.map((d, i) => `
    <tr>
      <td>${rankBadge(i)}</td>
      <td><a href="https://huggingface.co/datasets/${d.id}" target="_blank" class="model-link">${d.id}</a></td>
      <td><span class="num">${fmt(d.likes)}</span></td>
      <td><span class="num">${fmt(d.downloads)}</span></td>
      <td>${tagBadges(d.tags)}</td>
    </tr>`).join("");
}

// ═══════════════════════════════════════════════════════════════════════════
// ARXIV PAPERS
// ═══════════════════════════════════════════════════════════════════════════

async function loadArxiv() {
  const query = document.getElementById("arxiv-query")?.value || "large language model";
  const tbody = document.getElementById("arxiv-tbody");
  tbody.innerHTML = `<tr><td colspan="4" class="text-center py-4 text-muted"><div class="spinner-border spinner-border-sm me-2"></div>Loading…</td></tr>`;
  try {
    const data = await apiFetch(`/api/arxiv?query=${encodeURIComponent(query)}&max_results=20&hours_back=48`);
    state.arxiv = data.papers || [];
    renderArxiv();
    document.getElementById("stat-papers").textContent = state.arxiv.length;
  } catch (e) {
    tbody.innerHTML = `<tr><td colspan="4" class="text-center text-danger py-3">${e.message}</td></tr>`;
  }
}

function renderArxiv() {
  const tbody = document.getElementById("arxiv-tbody");
  if (!state.arxiv.length) {
    tbody.innerHTML = `<tr><td colspan="4" class="text-center text-muted py-3">No papers found for this query in the last 48h</td></tr>`;
    return;
  }
  tbody.innerHTML = state.arxiv.map(p => `
    <tr>
      <td>
        <a href="${p.link}" target="_blank" class="model-link d-block mb-1" style="font-size:.84rem">${p.title}</a>
        <div style="font-size:.75rem;color:var(--text-muted);line-height:1.45">${(p.summary || "").slice(0,130)}…</div>
      </td>
      <td style="font-size:.78rem;color:var(--text-secondary)">${(p.authors || []).slice(0, 2).join(", ")}${(p.authors || []).length > 2 ? " et al." : ""}</td>
      <td style="font-size:.78rem;white-space:nowrap">${shortDate(p.published)}</td>
      <td>${(p.categories || []).slice(0, 2).map(c => `<span class="source-pill arxiv" style="font-size:.65rem">${c}</span>`).join(" ")}</td>
    </tr>`).join("");
}

// ═══════════════════════════════════════════════════════════════════════════
// PAPERS WITH CODE
// ═══════════════════════════════════════════════════════════════════════════

async function loadPWC() {
  try {
    const data = await apiFetch("/api/papers-with-code?limit=10");
    state.pwc = data.papers || [];
    renderPWC();
  } catch (e) {
    document.getElementById("pwc-tbody").innerHTML =
      `<tr><td colspan="4" class="text-center text-danger py-3">${e.message}</td></tr>`;
  }
}

function renderPWC() {
  const tbody = document.getElementById("pwc-tbody");
  if (!state.pwc.length) {
    tbody.innerHTML = `<tr><td colspan="4" class="text-center text-muted py-3">No data</td></tr>`;
    return;
  }
  tbody.innerHTML = state.pwc.map((p, i) => `
    <tr>
      <td>
        <div class="model-link" style="font-size:.85rem;margin-bottom:4px">${p.title}</div>
        <div style="font-size:.75rem;color:var(--text-muted)">${(p.abstract || "").slice(0,110)}…</div>
      </td>
      <td><span class="stars-count"><i class="bi bi-star-fill me-1"></i>${fmt(p.github_stars)}</span></td>
      <td style="font-size:.78rem;white-space:nowrap">${shortDate(p.published)}</td>
      <td>${p.arxiv_id ? `<a href="https://arxiv.org/abs/${p.arxiv_id}" target="_blank" class="source-pill arxiv" style="font-size:.68rem;text-decoration:none">${p.arxiv_id}</a>` : "—"}</td>
    </tr>`).join("");
}

// ═══════════════════════════════════════════════════════════════════════════
// FILE MANAGER  (CRUD)
// ═══════════════════════════════════════════════════════════════════════════

async function loadFiles() {
  try {
    const data = await apiFetch("/api/files");
    state.files = data.files || {};
    renderFiles();
    document.getElementById("stat-files").textContent = data.count || 0;
  } catch (e) {
    document.getElementById("files-tbody").innerHTML =
      `<tr><td colspan="6" class="text-center text-danger py-3">${e.message}</td></tr>`;
  }
}

function renderFiles() {
  const tbody = document.getElementById("files-tbody");
  const entries = Object.entries(state.files);
  if (!entries.length) {
    tbody.innerHTML = `<tr><td colspan="6" class="text-center text-muted py-4">No saved files yet. Use the MCP tools or click "New File" to create one.</td></tr>`;
    return;
  }
  tbody.innerHTML = entries.map(([name, meta]) => `
    <tr>
      <td style="font-family:'JetBrains Mono',monospace;font-size:.8rem;color:var(--accent-cyan)">${name}</td>
      <td><span class="tag-badge">${meta.category || "general"}</span></td>
      <td style="font-size:.8rem;color:var(--text-muted)">${meta.description || "—"}</td>
      <td style="font-size:.8rem;font-family:'JetBrains Mono',monospace">${meta.size_bytes ? fmt(meta.size_bytes) + " B" : "—"}</td>
      <td style="font-size:.78rem;white-space:nowrap">${shortDate(meta.updated_at)}</td>
      <td>
        <button class="btn btn-sm btn-outline-info me-1" onclick="viewFile('${name}')" title="View / Edit">
          <i class="bi bi-eye"></i>
        </button>
        <button class="btn btn-sm btn-outline-danger" onclick="confirmDelete('${name}')" title="Delete">
          <i class="bi bi-trash"></i>
        </button>
      </td>
    </tr>`).join("");
}

// CREATE
async function createFile() {
  const filename    = document.getElementById("new-filename").value.trim();
  const content     = document.getElementById("new-content").value;
  const category    = document.getElementById("new-category").value;
  const description = document.getElementById("new-description").value;

  if (!filename) { showToast("Filename is required", "danger"); return; }

  try {
    await apiFetch("/api/files", {
      method: "POST",
      body: JSON.stringify({ filename, content, category, description }),
    });
    bootstrap.Modal.getOrCreateInstance(document.getElementById("createFileModal")).hide();
    showToast(`File '${filename}' created!`);
    loadFiles();
  } catch (e) {
    showToast("Error: " + e.message, "danger");
  }
}

// READ
async function viewFile(name) {
  try {
    const data = await apiFetch(`/api/files/${name}`);
    state.currentFile = name;
    document.getElementById("view-filename-title").textContent = name;
    document.getElementById("view-content").value = data.content;
    bootstrap.Modal.getOrCreateInstance(document.getElementById("viewFileModal")).show();
  } catch (e) {
    showToast("Error reading file: " + e.message, "danger");
  }
}

// UPDATE
async function updateFile() {
  if (!state.currentFile) return;
  const content = document.getElementById("view-content").value;
  try {
    await apiFetch(`/api/files/${state.currentFile}`, {
      method: "PUT",
      body: JSON.stringify({ content }),
    });
    bootstrap.Modal.getOrCreateInstance(document.getElementById("viewFileModal")).hide();
    showToast(`File '${state.currentFile}' updated!`);
    loadFiles();
  } catch (e) {
    showToast("Error updating file: " + e.message, "danger");
  }
}

// DELETE
function confirmDelete(name) {
  if (confirm(`Delete '${name}'? This cannot be undone.`)) deleteFile(name);
}

async function deleteFile(name) {
  const target = name || state.currentFile;
  if (!target) return;
  try {
    await apiFetch(`/api/files/${target}`, { method: "DELETE" });
    bootstrap.Modal.getOrCreateInstance(document.getElementById("viewFileModal"))?.hide();
    showToast(`File '${target}' deleted.`, "warning");
    state.currentFile = null;
    loadFiles();
  } catch (e) {
    showToast("Error deleting file: " + e.message, "danger");
  }
}

// ═══════════════════════════════════════════════════════════════════════════
// GEMINI ANALYSIS
// ═══════════════════════════════════════════════════════════════════════════

async function runGeminiAnalysis() {
  const content  = document.getElementById("analysis-content").value.trim();
  const question = document.getElementById("analysis-question").value.trim();
  const output   = document.getElementById("analysis-output");

  if (!content) {
    showToast("Paste some data into the content box first.", "warning");
    return;
  }

  output.innerHTML = `<div class="text-center mt-4"><div class="spinner-border text-primary"></div><p class="mt-3 text-muted">Asking Gemini…</p></div>`;

  try {
    const data = await apiFetch("/api/analyze", {
      method: "POST",
      body: JSON.stringify({ content, question }),
    });
    if (data.error) {
      output.innerHTML = `<div class="text-danger">${data.error}</div>`;
      return;
    }
    // Render markdown
    output.innerHTML = typeof marked !== "undefined"
      ? marked.parse(data.analysis || "")
      : `<pre>${data.analysis}</pre>`;
  } catch (e) {
    output.innerHTML = `<div class="text-danger">${e.message}</div>`;
  }
}

// ═══════════════════════════════════════════════════════════════════════════
// SAVE CURRENT DATA TO FILE  (MCP-compatible format)
// ═══════════════════════════════════════════════════════════════════════════

async function saveCurrentData(section) {
  const timestamp = new Date().toISOString().slice(0, 10);
  let filename, content, category;

  switch (section) {
    case "models":
      filename = `hf_trending_models_${timestamp}.json`;
      content  = JSON.stringify({ timestamp: new Date().toISOString(), models: state.models }, null, 2);
      category = "models";
      break;
    case "datasets":
      filename = `hf_trending_datasets_${timestamp}.json`;
      content  = JSON.stringify({ timestamp: new Date().toISOString(), datasets: state.datasets }, null, 2);
      category = "datasets";
      break;
    case "arxiv":
      filename = `arxiv_papers_${timestamp}.json`;
      content  = JSON.stringify({ timestamp: new Date().toISOString(), papers: state.arxiv }, null, 2);
      category = "papers";
      break;
    case "pwc":
      filename = `pwc_trending_${timestamp}.json`;
      content  = JSON.stringify({ timestamp: new Date().toISOString(), papers: state.pwc }, null, 2);
      category = "papers";
      break;
    default:
      return;
  }

  // Also populate analysis panel with this data
  document.getElementById("analysis-content").value = content;

  try {
    await apiFetch("/api/files", {
      method: "POST",
      body: JSON.stringify({ filename, content, category, description: `Auto-saved ${section} data` }),
    });
    showToast(`Saved as '${filename}'`);
    loadFiles();
  } catch (e) {
    showToast("Save failed: " + e.message, "danger");
  }
}

// ═══════════════════════════════════════════════════════════════════════════
// TABLE FILTERING
// ═══════════════════════════════════════════════════════════════════════════

function filterTable(tableId, query) {
  const rows = document.querySelectorAll(`#${tableId} tbody tr`);
  const q = query.toLowerCase();
  rows.forEach(row => {
    row.style.display = row.textContent.toLowerCase().includes(q) ? "" : "none";
  });
}

// ═══════════════════════════════════════════════════════════════════════════
// NAVIGATION (sidebar section highlighting)
// ═══════════════════════════════════════════════════════════════════════════

function initNav() {
  document.querySelectorAll(".sidebar-nav .nav-link").forEach(link => {
    link.addEventListener("click", e => {
      document.querySelectorAll(".sidebar-nav .nav-link").forEach(l => l.classList.remove("active"));
      link.classList.add("active");
    });
  });

  // Highlight active section on scroll
  const sections = document.querySelectorAll("section[id]");
  const observer = new IntersectionObserver(entries => {
    entries.forEach(entry => {
      if (entry.isIntersecting) {
        document.querySelectorAll(".sidebar-nav .nav-link").forEach(l => l.classList.remove("active"));
        const link = document.querySelector(`.sidebar-nav .nav-link[data-section="${entry.target.id}"]`);
        if (link) link.classList.add("active");
      }
    });
  }, { rootMargin: "-30% 0px -60% 0px" });

  sections.forEach(s => observer.observe(s));
}

// ═══════════════════════════════════════════════════════════════════════════
// GENERIC API FETCH HELPER
// ═══════════════════════════════════════════════════════════════════════════

async function apiFetch(url, options = {}) {
  const defaults = {
    headers: { "Content-Type": "application/json" },
  };
  const merged = { ...defaults, ...options };
  if (merged.headers && options.headers) {
    merged.headers = { ...defaults.headers, ...options.headers };
  }
  const resp = await fetch(url, merged);
  if (!resp.ok) {
    const txt = await resp.text();
    throw new Error(`${resp.status} ${resp.statusText}: ${txt.slice(0, 100)}`);
  }
  return resp.json();
}

// ═══════════════════════════════════════════════════════════════════════════
// REFRESH ALL
// ═══════════════════════════════════════════════════════════════════════════

async function refreshAll() {
  markUpdated();
  await Promise.allSettled([
    loadModels(),
    loadDatasets(),
    loadArxiv(),
    loadPWC(),
    loadFiles(),
  ]);
}

// ═══════════════════════════════════════════════════════════════════════════
// AGENT LIVE FEED  (SSE + rendering)
// ═══════════════════════════════════════════════════════════════════════════

/**
 * Render an agent result payload into the Agent Live Feed panel.
 * Called both from the SSE listener and on initial page load (GET /api/agent-result).
 */
function renderAgentResult(payload) {
  if (!payload || payload.status === "no_result") return;

  // Show meta row
  const metaEl = document.getElementById("agent-meta");
  if (metaEl) {
    metaEl.classList.remove("d-none");

    const queryEl = document.getElementById("agent-query");
    if (queryEl) queryEl.textContent = payload.query || "";

    const sourcesEl = document.getElementById("agent-sources");
    if (sourcesEl) {
      sourcesEl.innerHTML = (payload.sources || [])
        .map(s => `<span class="tag-badge">${s.replace(/_/g," ")}</span>`)
        .join("");
    }
  }

  // Render Gemini analysis (Markdown)
  const analysisEl = document.getElementById("agent-analysis");
  if (analysisEl) {
    const html = typeof marked !== "undefined"
      ? marked.parse(payload.analysis || "")
      : `<pre style="white-space:pre-wrap">${payload.analysis || ""}</pre>`;
    analysisEl.innerHTML = html;

    // Pulse animation to signal fresh content
    analysisEl.classList.remove("agent-received");
    void analysisEl.offsetWidth;                // reflow to restart animation
    analysisEl.classList.add("agent-received");
  }

  // Update status dot to green
  const dotEl = document.getElementById("agent-status-dot");
  if (dotEl) {
    dotEl.innerHTML = `<i class="bi bi-circle-fill text-success" title="Agent connected"></i>`;
  }

  // Timestamp badge
  const tsEl = document.getElementById("agent-last-received");
  if (tsEl) {
    const ts = payload.received_at || payload.timestamp || new Date().toISOString();
    tsEl.textContent = "Received " + new Date(ts).toLocaleTimeString();
  }

  // If a filename was returned, refresh file list and highlight it
  if (payload.filename) {
    loadFiles().then(() => renderAgentFileList(payload.filename));
  }

  // Scroll the Agent section into view
  document.getElementById("agent")?.scrollIntoView({ behavior: "smooth", block: "start" });
}

/** Render a compact list of agent-category files in the side panel. */
function renderAgentFileList(highlight) {
  const el = document.getElementById("agent-file-list");
  if (!el) return;
  const agentFiles = Object.entries(state.files)
    .filter(([, meta]) => meta.category === "analysis")
    .sort(([, a], [, b]) => (b.updated_at || "").localeCompare(a.updated_at || ""))
    .slice(0, 10);

  if (!agentFiles.length) {
    el.innerHTML = `<span class="text-muted">No reports yet.</span>`;
    return;
  }

  el.innerHTML = agentFiles.map(([name, meta]) => `
    <div class="agent-file-item ${name === highlight ? "text-success fw-semibold" : ""}">
      <span class="text-truncate" style="max-width:190px" title="${name}">
        ${name === highlight ? '<i class="bi bi-star-fill me-1 text-warning" style="font-size:.7rem"></i>' : ""}
        ${name}
      </span>
      <button class="btn btn-xs btn-outline-info ms-1 flex-shrink-0" onclick="viewFile('${name}')">
        <i class="bi bi-eye"></i>
      </button>
    </div>`).join("");
}

/** Clear the live feed panel back to its placeholder state. */
function clearAgentFeed() {
  document.getElementById("agent-analysis").innerHTML = `
    <div class="text-muted text-center mt-4" id="agent-placeholder">
      <i class="bi bi-terminal display-4"></i>
      <p class="mt-3 mb-1">Waiting for the terminal agent…</p>
      <p class="small">Run <code>python agent.py</code> in a terminal and type a query.</p>
    </div>`;
  document.getElementById("agent-meta")?.classList.add("d-none");
  const dot = document.getElementById("agent-status-dot");
  if (dot) dot.innerHTML = `<i class="bi bi-circle text-muted" title="Cleared"></i>`;
  const ts = document.getElementById("agent-last-received");
  if (ts) ts.textContent = "";
}

/**
 * Connect to the SSE stream.  Auto-reconnects on error (exponential back-off).
 */
function connectAgentSSE(retryMs = 2000) {
  const sse = new EventSource("/api/agent-stream");

  sse.onmessage = (event) => {
    try {
      const payload = JSON.parse(event.data);
      renderAgentResult(payload);
    } catch { /* ignore malformed frames */ }
  };

  sse.onerror = () => {
    sse.close();
    // Retry with back-off (cap at 30 s)
    setTimeout(() => connectAgentSSE(Math.min(retryMs * 2, 30000)), retryMs);
  };
}

// ═══════════════════════════════════════════════════════════════════════════
// INIT
// ═══════════════════════════════════════════════════════════════════════════

document.addEventListener("DOMContentLoaded", () => {
  initNav();
  refreshAll();

  // Load the most recent agent result on page open (before SSE fires)
  apiFetch("/api/agent-result").then(renderAgentResult).catch(() => {});

  // Open persistent SSE connection for real-time agent pushes
  connectAgentSSE();

  // Auto-refresh every 5 minutes
  setInterval(refreshAll, 5 * 60 * 1000);
});
