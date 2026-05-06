// AI World Tracker — Chrome Extension Service Worker
// Periodically fetches fresh data from the local dashboard and updates
// the extension badge with the count of recent ArXiv papers.

const DASHBOARD_URL = "http://localhost:5000";
const ALARM_NAME    = "ai-tracker-refresh";
const REFRESH_MINS  = 10;

// Set up periodic alarm on install / browser start
chrome.runtime.onInstalled.addListener(() => {
  chrome.alarms.create(ALARM_NAME, {
    delayInMinutes: 1,
    periodInMinutes: REFRESH_MINS,
  });
  refreshBadge();
});

chrome.runtime.onStartup.addListener(refreshBadge);

chrome.alarms.onAlarm.addListener((alarm) => {
  if (alarm.name === ALARM_NAME) refreshBadge();
});

async function refreshBadge() {
  try {
    const resp = await fetch(`${DASHBOARD_URL}/api/arxiv?max_results=20&hours_back=24&query=AI`);
    if (!resp.ok) return setBadge("!", "#f85149");

    const data = await resp.json();
    const count = (data.papers || []).length;

    // Store count in extension storage for popup
    chrome.storage.local.set({ paperCount: count, lastRefresh: Date.now() });

    setBadge(count > 0 ? String(count) : "", "#3fb950");
  } catch {
    // Dashboard server not running — show offline indicator
    setBadge("·", "#d29922");
  }
}

function setBadge(text, color) {
  chrome.action.setBadgeText({ text });
  chrome.action.setBadgeBackgroundColor({ color });
}
