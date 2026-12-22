# Cadence Chrome Extension (Manifest V3)

Tracks active domain-only screen time (idle-aware, Incognito excluded) and automatically updates matching Cadence **Habits**, **Tasks**, and **Trackers** when you:
- Solve a problem on **LeetCode** (`Accepted` verdict)
- Watch a lecture video on **YouTube**, **Coursera**, or **Udemy** (real active playback only, filtered by optional keywords & minimum minutes)
- Spend a target number of active minutes on any domain (e.g., `github.com`, `docs.python.org`)

## Install in 30 Seconds
1. Open `chrome://extensions` in Chrome, Edge, or Brave.
2. Enable **Developer mode** (top-right toggle).
3. Click **Load unpacked** and select this `extension/` folder.
4. In Cadence, go to **Settings → Browser Extension**, create a sync token, and copy it.
5. Click the **Cadence** extension icon → **Setup**, paste the token, and click **Save & Sync**.

## Privacy Notes
- Records **hostnames only** (`youtube.com`, `leetcode.com`, etc.), never full URLs with query strings.
- Uses a dedicated, revocable Bearer token — never reads your login password or cookies.
- Automatically stops counting when your window loses focus, enters Incognito, or stays idle for 90 seconds.
- Click **Pause** in the popup anytime to stop recording immediately.
