/**
 * Detects verified "Accepted" submissions on LeetCode problem pages
 * and notifies Cadence once per problem slug per day.
 */

(() => {
  const sentToday = new Set();
  let lastSlug = "";

  function todayKey() {
    const d = new Date();
    return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  }

  function currentSlug() {
    const m = window.location.pathname.match(/^\/problems\/([a-z0-9-]+)/i);
    return m ? m[1].toLowerCase() : null;
  }

  function prettyTitle(slug) {
    const h = document.querySelector('[data-cy="question-title"], a[href*="/problems/"]');
    const txt = (h && h.textContent ? h.textContent.trim() : "").replace(/\s+/g, " ");
    if (txt && txt.length >= 3 && txt.length <= 160 && !txt.toLowerCase().includes("problems")) {
      return txt;
    }
    return slug.replace(/-/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
  }

  function hasFreshAcceptedVerdict() {
    const el = document.querySelector('[data-e2e-locator="submission-result"]');
    if (el && (el.textContent || "").trim() === "Accepted") {
      return true;
    }
    const candidates = document.querySelectorAll("span, div");
    for (const node of candidates) {
      if (node.children.length > 0) continue;
      const t = (node.textContent || "").trim();
      if (t === "Accepted") {
        const cls = String(node.className || "").toLowerCase();
        if (cls.includes("green") || cls.includes("success")) {
          return true;
        }
      }
    }
    return false;
  }

  let checkTimer = null;
  function checkAccepted() {
    const slug = currentSlug();
    if (!slug) return;
    if (slug !== lastSlug) {
      lastSlug = slug;
    }
    const dedupeKey = `${todayKey()}:${slug}`;
    if (sentToday.has(dedupeKey)) return;
    if (!hasFreshAcceptedVerdict()) return;

    sentToday.add(dedupeKey);
    const title = prettyTitle(slug);
    chrome.runtime.sendMessage(
      {
        type: "CADENCE_EVENT",
        payload: {
          trigger_type: "leetcode_accepted",
          external_ref: `leetcode:${slug}`,
          title: `LeetCode Accepted: ${title}`,
          domain: "leetcode.com",
          metadata: { slug },
        },
      },
      () => void chrome.runtime.lastError
    );
  }

  const observer = new MutationObserver(() => {
    if (checkTimer) clearTimeout(checkTimer);
    checkTimer = setTimeout(checkAccepted, 600);
  });

  observer.observe(document.body, { childList: true, subtree: true });
})();
