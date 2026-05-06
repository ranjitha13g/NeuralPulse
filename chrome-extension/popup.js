"use strict";

const DASHBOARD = "http://localhost:5000";

function fmt(n) {
  if (n === undefined || n === null) return "—";
  if (n >= 1_000_000) return (n / 1_000_000).toFixed(1) + "M";
  if (n >= 1_000)     return (n / 1_000).toFixed(1) + "K";
  return String(n);
}

async function apiFetch(path) {
  const resp = await fetch(DASHBOARD + path);
  if (!resp.ok) throw new Error(resp.statusText);
  return resp.json();
}

async function loadModels() {
  const el = document.getElementById("models-list");
  try {
    const data = await apiFetch("/api/trending-models?limit=5");
    const models = data.models || [];
    document.getElementById("s-models").textContent = models.length;
    el.innerHTML = models.map(m => `
      <div class="item">
        <span class="item-name" title="${m.id}">${m.id}</span>
        <span class="item-meta">♥ ${fmt(m.likes)}</span>
      </div>`).join("") || '<span class="error">No data</span>';
  } catch {
    el.innerHTML = '<span class="error">Dashboard offline. Start dashboard server.</span>';
    document.getElementById("s-models").textContent = "—";
  }
}

async function loadPapers() {
  const el = document.getElementById("papers-list");
  try {
    const data = await apiFetch("/api/arxiv?max_results=5&hours_back=48&query=large+language+model");
    const papers = data.papers || [];
    document.getElementById("s-papers").textContent = papers.length;
    el.innerHTML = papers.map(p => `
      <div class="paper-item">
        <div class="paper-title">${p.title}</div>
        <div class="paper-meta">${(p.authors || []).slice(0,2).join(", ")} · ${(p.published || "").slice(0,10)}</div>
      </div>`).join("") || '<span class="error">No papers found</span>';
  } catch {
    el.innerHTML = '<span class="error">Dashboard offline.</span>';
    document.getElementById("s-papers").textContent = "—";
  }
}

async function loadDatasets() {
  try {
    const data = await apiFetch("/api/trending-datasets?limit=5");
    document.getElementById("s-datasets").textContent = (data.datasets || []).length;
  } catch {
    document.getElementById("s-datasets").textContent = "—";
  }
}

async function loadFiles() {
  try {
    const data = await apiFetch("/api/files");
    document.getElementById("s-files").textContent = data.count || 0;
  } catch {
    document.getElementById("s-files").textContent = "—";
  }
}

async function loadAll() {
  document.getElementById("last-updated").textContent = "Refreshing…";
  await Promise.allSettled([loadModels(), loadPapers(), loadDatasets(), loadFiles()]);
  document.getElementById("last-updated").textContent =
    "Updated " + new Date().toLocaleTimeString();
}

document.addEventListener("DOMContentLoaded", loadAll);
