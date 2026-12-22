function fmtDuration(seconds) {
  const s = Math.max(0, Math.floor(seconds || 0));
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  if (h > 0) return `${h}h ${m}m`;
  if (m > 0) return `${m}m`;
  return `${s}s`;
}

function send(msg) {
  return new Promise((resolve) => {
    chrome.runtime.sendMessage(msg, (res) => resolve(res));
  });
}

const mainView = document.getElementById("mainView");
const settingsView = document.getElementById("settingsView");
const togglePauseBtn = document.getElementById("togglePauseBtn");
const openSettingsBtn = document.getElementById("openSettingsBtn");
const cancelSettingsBtn = document.getElementById("cancelSettingsBtn");
const saveSettingsBtn = document.getElementById("saveSettingsBtn");
const syncBtn = document.getElementById("syncBtn");
const totalTimeEl = document.getElementById("totalTime");
const connStatusEl = document.getElementById("connStatus");
const domainListEl = document.getElementById("domainList");
const eventsSectionEl = document.getElementById("eventsSection");
const eventsListEl = document.getElementById("eventsList");
const syncMetaEl = document.getElementById("syncMeta");
const apiBaseInput = document.getElementById("apiBaseInput");
const tokenInput = document.getElementById("tokenInput");
const ignoredInput = document.getElementById("ignoredInput");
const settingsFeedback = document.getElementById("settingsFeedback");

function renderState(st) {
  if (!st) return;
  togglePauseBtn.textContent = st.paused ? "Resume" : "Pause";

  if (st.paused) {
    connStatusEl.textContent = "Paused";
    connStatusEl.className = "status-pill warn";
  } else if (st.lastError) {
    connStatusEl.textContent = "Attention";
    connStatusEl.className = "status-pill warn";
  } else if (st.syncToken) {
    connStatusEl.textContent = "Connected";
    connStatusEl.className = "status-pill ok";
  } else {
    connStatusEl.textContent = "Not linked";
    connStatusEl.className = "status-pill";
  }

  const totals = st.todayTotals || {};
  const entries = Object.entries(totals).sort((a, b) => b[1] - a[1]);
  const totalSec = entries.reduce((acc, [, v]) => acc + Number(v || 0), 0);
  totalTimeEl.textContent = fmtDuration(totalSec);

  domainListEl.innerHTML = "";
  if (entries.length === 0) {
    const p = document.createElement("p");
    p.className = "muted empty";
    p.textContent = "Browse normally — active domains appear here automatically.";
    domainListEl.appendChild(p);
  } else {
    const maxSec = Math.max(1, entries[0][1]);
    for (const [domain, sec] of entries.slice(0, 6)) {
      const wrap = document.createElement("div");
      wrap.className = "domain-item";
      const row = document.createElement("div");
      row.className = "domain-row";
      const name = document.createElement("span");
      name.className = "domain-name";
      name.textContent = domain;
      const time = document.createElement("span");
      time.className = "domain-time";
      time.textContent = fmtDuration(sec);
      row.append(name, time);

      const track = document.createElement("div");
      track.className = "bar-track";
      const fill = document.createElement("div");
      fill.className = "bar-fill";
      fill.style.width = `${Math.max(4, Math.round((sec / maxSec) * 100))}%`;
      track.appendChild(fill);

      wrap.append(row, track);
      domainListEl.appendChild(wrap);
    }
  }

  const evs = st.recentEvents || [];
  eventsListEl.innerHTML = "";
  if (evs.length > 0) {
    eventsSectionEl.classList.remove("hidden");
    for (const ev of evs.slice(0, 4)) {
      const row = document.createElement("div");
      row.className = "event-row";
      row.textContent = ev.title || ev.trigger_type;
      eventsListEl.appendChild(row);
    }
  } else {
    eventsSectionEl.classList.add("hidden");
  }

  if (st.lastError) {
    syncMetaEl.textContent = st.lastError;
  } else if (st.lastSyncAt) {
    syncMetaEl.textContent = `Last synced ${new Date(st.lastSyncAt).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}`;
  } else {
    syncMetaEl.textContent = st.syncToken ? "Syncing every minute while active." : "Open Setup to link your Cadence account.";
  }

  apiBaseInput.value = st.apiBase || "";
  tokenInput.value = st.syncToken || "";
  ignoredInput.value = (st.ignoredDomains || []).join(", ");
}

async function load() {
  const st = await send({ type: "CADENCE_GET_POPUP_STATE" });
  renderState(st);
}

openSettingsBtn.addEventListener("click", () => {
  mainView.classList.add("hidden");
  settingsView.classList.remove("hidden");
  settingsFeedback.textContent = "";
});

cancelSettingsBtn.addEventListener("click", () => {
  settingsView.classList.add("hidden");
  mainView.classList.remove("hidden");
});

saveSettingsBtn.addEventListener("click", async () => {
  settingsFeedback.textContent = "Saving & syncing...";
  const res = await send({
    type: "CADENCE_SAVE_CONFIG",
    apiBase: apiBaseInput.value,
    syncToken: tokenInput.value,
    ignoredDomains: ignoredInput.value,
  });
  if (res?.flushed?.ok) {
    settingsFeedback.textContent = "Connected and synced!";
  } else {
    settingsFeedback.textContent = res?.flushed?.error || "Saved. Add a token to start syncing.";
  }
  await load();
});

togglePauseBtn.addEventListener("click", async () => {
  await send({ type: "CADENCE_TOGGLE_PAUSE" });
  await load();
});

syncBtn.addEventListener("click", async () => {
  syncBtn.textContent = "Syncing...";
  await send({ type: "CADENCE_FLUSH_NOW" });
  syncBtn.textContent = "Sync now";
  await load();
});

void load();
