/**
 * Cadence Chrome Extension (Manifest V3) Background Service Worker.
 * Tracks domain-only active focused time (idle-aware) and syncs buffered
 * deltas + verified LeetCode/lecture events to Cadence via scoped Bearer token.
 */

const DEFAULT_API_BASE = "https://cadence-roan-delta.vercel.app/api/v1";
const ALARM_FLUSH = "cadence_flush_screentime";
const IDLE_CUTOFF_SECONDS = 90;
const MAX_DELTA_CHUNK = 300;

function todayKey() {
  const d = new Date();
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${y}-${m}-${day}`;
}

function extractDomain(rawUrl) {
  if (!rawUrl) return null;
  try {
    const u = new URL(rawUrl);
    if (!["http:", "https:"].includes(u.protocol)) return null;
    let host = u.hostname.toLowerCase().replace(/^www\./, "");
    if (!host || !host.includes(".")) return null;
    return host;
  } catch {
    return null;
  }
}

async function getState() {
  const data = await chrome.storage.local.get([
    "apiBase",
    "syncToken",
    "paused",
    "ignoredDomains",
    "activeDomain",
    "activeSinceMs",
    "pendingDeltas",
    "todayDate",
    "todayTotals",
    "lastSyncAt",
    "lastError",
    "recentEvents",
  ]);
  const today = todayKey();
  const todayTotals = data.todayDate === today ? data.todayTotals || {} : {};
  return {
    apiBase: (data.apiBase || DEFAULT_API_BASE).replace(/\/$/, ""),
    syncToken: data.syncToken || "",
    paused: Boolean(data.paused),
    ignoredDomains: Array.isArray(data.ignoredDomains) ? data.ignoredDomains : [],
    activeDomain: data.activeDomain || null,
    activeSinceMs: Number(data.activeSinceMs || 0),
    pendingDeltas: data.pendingDeltas || {},
    todayDate: today,
    todayTotals,
    lastSyncAt: data.lastSyncAt || null,
    lastError: data.lastError || null,
    recentEvents: Array.isArray(data.recentEvents) ? data.recentEvents : [],
  };
}

function isIgnored(domain, ignoredList) {
  return ignoredList.some((raw) => {
    const clean = String(raw || "").trim().toLowerCase().replace(/^www\./, "");
    return clean && (domain === clean || domain.endsWith(`.${clean}`));
  });
}

async function commitElapsed(nextDomain = undefined) {
  const st = await getState();
  const now = Date.now();
  const updates = { todayDate: st.todayDate };

  if (!st.paused && st.activeDomain && st.activeSinceMs > 0) {
    const elapsedSec = Math.floor((now - st.activeSinceMs) / 1000);
    // Guard against huge jumps after laptop sleep.
    if (elapsedSec >= 1 && elapsedSec <= 600 && !isIgnored(st.activeDomain, st.ignoredDomains)) {
      const pending = { ...st.pendingDeltas };
      const totals = { ...st.todayTotals };
      pending[st.activeDomain] = (pending[st.activeDomain] || 0) + elapsedSec;
      totals[st.activeDomain] = (totals[st.activeDomain] || 0) + elapsedSec;
      updates.pendingDeltas = pending;
      updates.todayTotals = totals;
    }
  }

  if (nextDomain !== undefined) {
    if (!nextDomain || st.paused || isIgnored(nextDomain, st.ignoredDomains)) {
      updates.activeDomain = null;
      updates.activeSinceMs = 0;
    } else {
      updates.activeDomain = nextDomain;
      updates.activeSinceMs = now;
    }
  } else if (st.activeDomain && !st.paused) {
    updates.activeSinceMs = now;
  } else {
    updates.activeSinceMs = 0;
  }

  await chrome.storage.local.set(updates);
}

async function refreshActiveTab() {
  const st = await getState();
  if (st.paused) {
    await commitElapsed(null);
    return;
  }
  try {
    const win = await chrome.windows.getLastFocused({ populate: false });
    if (!win || !win.focused || win.incognito) {
      await commitElapsed(null);
      return;
    }
    const tabs = await chrome.tabs.query({ active: true, windowId: win.id });
    const tab = tabs && tabs[0];
    if (!tab || tab.incognito) {
      await commitElapsed(null);
      return;
    }
    const domain = extractDomain(tab.url);
    await commitElapsed(domain);
  } catch {
    await commitElapsed(null);
  }
}

async function flushToBackend() {
  await commitElapsed(undefined);
  const st = await getState();
  if (!st.syncToken) return { ok: false, error: "Not connected" };

  const entries = [];
  const remainder = {};
  for (const [domain, secs] of Object.entries(st.pendingDeltas)) {
    const val = Math.floor(Number(secs) || 0);
    if (val <= 0) continue;
    let left = val;
    while (left > 0 && entries.length < 40) {
      const chunk = Math.min(left, MAX_DELTA_CHUNK);
      entries.push({ domain, seconds: chunk });
      left -= chunk;
    }
    if (left > 0) remainder[domain] = left;
  }

  if (entries.length === 0) {
    try {
      const check = await fetch(`${st.apiBase}/extension/sync/status`, {
        method: "GET",
        headers: { Authorization: `Bearer ${st.syncToken}` },
      });
      if (!check.ok) {
        const msg = check.status === 401 ? "Invalid or revoked sync token." : `Status error (${check.status})`;
        await chrome.storage.local.set({ lastError: msg });
        return { ok: false, error: msg };
      }
      await chrome.storage.local.set({ lastSyncAt: new Date().toISOString(), lastError: null });
      return { ok: true, synced: 0 };
    } catch {
      return { ok: false, error: "Network error" };
    }
  }

  try {
    const res = await fetch(`${st.apiBase}/extension/sync/heartbeat`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${st.syncToken}`,
      },
      body: JSON.stringify({ entries, entry_date: st.todayDate }),
    });
    if (!res.ok) {
      const msg = res.status === 401 ? "Invalid or revoked sync token." : `Sync error (${res.status})`;
      await chrome.storage.local.set({ lastError: msg });
      return { ok: false, error: msg };
    }
    const data = await res.json();
    const recent = [...(data.events || []), ...st.recentEvents].slice(0, 10);
    await chrome.storage.local.set({
      pendingDeltas: remainder,
      lastSyncAt: new Date().toISOString(),
      lastError: null,
      recentEvents: recent,
    });
    return { ok: true, synced: entries.length, applied: data.applied || 0 };
  } catch {
    await chrome.storage.local.set({ lastError: "Offline — buffered locally" });
    return { ok: false, error: "Network error" };
  }
}

async function sendAutomationEvent(payload) {
  const st = await getState();
  if (st.paused || !st.syncToken) return { ok: false, skipped: true };
  try {
    const res = await fetch(`${st.apiBase}/extension/sync/event`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${st.syncToken}`,
      },
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      const msg = res.status === 401 ? "Invalid or revoked sync token." : `Event sync failed (${res.status})`;
      await chrome.storage.local.set({ lastError: msg });
      return { ok: false, error: msg };
    }
    const data = await res.json();
    const recent = [...(data.events || []), ...st.recentEvents].slice(0, 10);
    await chrome.storage.local.set({
      recentEvents: recent,
      lastSyncAt: new Date().toISOString(),
      lastError: null,
    });
    return { ok: true, data };
  } catch {
    return { ok: false, error: "Network error" };
  }
}

function setupAlarms() {
  chrome.alarms.create(ALARM_FLUSH, { periodInMinutes: 1 });
  chrome.idle.setDetectionInterval(IDLE_CUTOFF_SECONDS);
}

chrome.runtime.onInstalled.addListener(() => {
  setupAlarms();
  void refreshActiveTab();
});

chrome.runtime.onStartup.addListener(() => {
  setupAlarms();
  void refreshActiveTab();
});

chrome.alarms.onAlarm.addListener((alarm) => {
  if (alarm.name === ALARM_FLUSH) {
    void flushToBackend();
  }
});

chrome.tabs.onActivated.addListener(() => {
  void refreshActiveTab();
});

chrome.tabs.onUpdated.addListener((_tabId, changeInfo, tab) => {
  if (tab.active && (changeInfo.url || changeInfo.status === "complete")) {
    void refreshActiveTab();
  }
});

chrome.windows.onFocusChanged.addListener((windowId) => {
  if (windowId === chrome.windows.WINDOW_ID_NONE) {
    void commitElapsed(null);
  } else {
    void refreshActiveTab();
  }
});

chrome.idle.onStateChanged.addListener((state) => {
  if (state === "active") {
    void refreshActiveTab();
  } else {
    void commitElapsed(null);
    void flushToBackend();
  }
});

chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
  if (!msg || typeof msg !== "object") return false;
  if (msg.type === "CADENCE_EVENT") {
    sendAutomationEvent(msg.payload).then(sendResponse);
    return true;
  }
  if (msg.type === "CADENCE_FLUSH_NOW") {
    flushToBackend().then(sendResponse);
    return true;
  }
  if (msg.type === "CADENCE_TOGGLE_PAUSE") {
    (async () => {
      const st = await getState();
      const next = !st.paused;
      await chrome.storage.local.set({ paused: next });
      await (next ? commitElapsed(null) : refreshActiveTab());
      sendResponse({ paused: next });
    })();
    return true;
  }
  if (msg.type === "CADENCE_SAVE_CONFIG") {
    (async () => {
      const cleanBase = (msg.apiBase || DEFAULT_API_BASE).trim().replace(/\/$/, "");
      const ignored = String(msg.ignoredDomains || "")
        .split(",")
        .map((s) => s.trim().toLowerCase())
        .filter(Boolean);
      await chrome.storage.local.set({
        apiBase: cleanBase,
        syncToken: String(msg.syncToken || "").trim(),
        ignoredDomains: ignored,
        lastError: null,
      });
      await refreshActiveTab();
      const flushed = await flushToBackend();
      sendResponse({ ok: true, flushed });
    })();
    return true;
  }
  if (msg.type === "CADENCE_GET_POPUP_STATE") {
    (async () => {
      await commitElapsed(undefined);
      sendResponse(await getState());
    })();
    return true;
  }
  return false;
});
