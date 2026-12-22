/**
 * Playback-aware lecture/video detector for YouTube, Coursera, and Udemy.
 * Counts ONLY real active playback seconds (ignores paused videos & hidden tabs),
 * and sends a `video_completed` event once watched >=75% or >=15 minutes.
 */

(() => {
  const watchedMap = new Map();
  const sentSet = new Set();

  function todayKey() {
    const d = new Date();
    return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  }

  function extractVideoInfo() {
    const host = window.location.hostname.toLowerCase().replace(/^www\./, "");
    if (host.includes("youtube.com")) {
      const params = new URLSearchParams(window.location.search);
      const vid = params.get("v");
      if (!vid) return null;
      const titleEl = document.querySelector("h1.ytd-watch-metadata yt-formatted-string, h1.title");
      const channelEl = document.querySelector("ytd-channel-name a, #owner #channel-name a");
      return {
        domain: "youtube.com",
        ref: `youtube:${vid}`,
        title: (titleEl?.textContent || document.title || "YouTube Video").replace(/\s+-\s+YouTube$/, "").trim(),
        channel: (channelEl?.textContent || "").trim(),
      };
    }
    if (host.includes("coursera.org")) {
      return {
        domain: "coursera.org",
        ref: `coursera:${window.location.pathname.slice(0, 140)}`,
        title: (document.querySelector("h1")?.textContent || document.title || "Coursera Lecture").trim(),
        channel: "Coursera",
      };
    }
    if (host.includes("udemy.com")) {
      return {
        domain: "udemy.com",
        ref: `udemy:${window.location.pathname.slice(0, 140)}`,
        title: (document.querySelector("h1")?.textContent || document.title || "Udemy Lecture").trim(),
        channel: "Udemy",
      };
    }
    return null;
  }

  setInterval(() => {
    if (document.visibilityState !== "visible") return;
    const video = document.querySelector("video");
    if (!video || video.paused || video.ended || video.readyState < 2) return;

    const info = extractVideoInfo();
    if (!info) return;

    const key = `${todayKey()}:${info.ref}`;
    const watched = (watchedMap.get(key) || 0) + 5;
    watchedMap.set(key, watched);

    if (sentSet.has(key)) return;
    const duration = Number.isFinite(video.duration) && video.duration > 30 ? video.duration : 0;
    const pct = duration > 0 ? Math.min(100, Math.round((watched / duration) * 100)) : 0;
    const qualified = (duration > 0 && pct >= 75 && watched >= 120) || watched >= 900;
    if (!qualified) return;

    sentSet.add(key);
    chrome.runtime.sendMessage(
      {
        type: "CADENCE_EVENT",
        payload: {
          trigger_type: "video_completed",
          external_ref: info.ref,
          title: info.title.slice(0, 190),
          domain: info.domain,
          channel: info.channel.slice(0, 150),
          duration_watched_seconds: watched,
          completion_pct: pct,
        },
      },
      () => void chrome.runtime.lastError
    );
  }, 5000);
})();
