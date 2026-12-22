"""Tests for Chrome extension sync tokens, screen time analytics, auto-completion rules, dedupe, undo, and IDOR."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from tests.conftest import get_csrf_headers, register_user


def test_alembic_upgrade_downgrade_0005() -> None:
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    try:
        cfg = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
        cfg.set_main_option("sqlalchemy.url", f"sqlite:///{Path(path).as_posix()}")
        command.upgrade(cfg, "head")
        command.downgrade(cfg, "20261221_0004")
        command.upgrade(cfg, "head")
    finally:
        for suf in ("", "-wal", "-shm"):
            try:
                Path(f"{path}{suf}").unlink(missing_ok=True)
            except OSError:
                pass


def test_extension_screentime_leetcode_lecture_dedupe_undo_and_idor(client: TestClient) -> None:
    register_user(client, email="ext@example.com")
    csrf = get_csrf_headers(client)

    # Create habit, task, and tracker targets
    habit = client.post(
        "/api/v1/habits",
        json={"name": "1 LeetCode a day", "tracking_type": "boolean"},
        headers=csrf,
    ).json()
    task = client.post(
        "/api/v1/tasks",
        json={"title": "Watch 1 ML lecture", "priority": "high"},
        headers=csrf,
    ).json()
    tracker = client.post(
        "/api/v1/trackers",
        json={
            "title": "DSA Problems",
            "metric_unit": "count",
            "target_value": 100,
            "current_value": 0,
        },
        headers=csrf,
    ).json()

    # Create scoped sync token (raw token returned once, never in list)
    tok_resp = client.post(
        "/api/v1/extension/tokens",
        json={"label": "Test Chrome"},
        headers=csrf,
    )
    assert tok_resp.status_code == 201
    tok_data = tok_resp.json()
    raw_token = tok_data["raw_token"]
    assert raw_token.startswith("cad_ext_")
    listed = client.get("/api/v1/extension/tokens").json()
    assert "raw_token" not in listed[0]
    auth_hdr = {"Authorization": f"Bearer {raw_token}"}

    # Create 3 rules: LeetCode -> Habit (auto), LeetCode -> Tracker (+1, auto), Lecture -> Task (keyword filtered, pending approval!)
    r1 = client.post(
        "/api/v1/extension/rules",
        json={
            "name": "LC Habit",
            "trigger_type": "leetcode_accepted",
            "target_type": "habit",
            "target_id": habit["id"],
            "increment_value": 1,
            "auto_apply": True,
        },
        headers=csrf,
    )
    assert r1.status_code == 201
    r2 = client.post(
        "/api/v1/extension/rules",
        json={
            "name": "LC Tracker",
            "trigger_type": "leetcode_accepted",
            "target_type": "tracker",
            "target_id": tracker["id"],
            "increment_value": 1,
            "auto_apply": True,
        },
        headers=csrf,
    )
    assert r2.status_code == 201
    r3 = client.post(
        "/api/v1/extension/rules",
        json={
            "name": "ML Lecture Task",
            "trigger_type": "video_completed",
            "domain_filter": "youtube.com",
            "keyword_filter": "lecture, machine learning",
            "threshold_minutes": 10,
            "target_type": "task",
            "target_id": task["id"],
            "increment_value": 1,
            "auto_apply": False,
        },
        headers=csrf,
    )
    assert r3.status_code == 201

    # Domain heartbeat records normalized domains + classifies correctly
    hb = client.post(
        "/api/v1/extension/sync/heartbeat",
        json={
            "entries": [
                {"domain": "https://www.youtube.com/watch?v=abc", "seconds": 180},
                {"domain": "leetcode.com", "seconds": 240},
            ]
        },
        headers=auth_hdr,
    )
    assert hb.status_code == 200
    assert hb.json()["recorded_domains"] == 2

    summary = client.get("/api/v1/extension/summary?days=7").json()
    assert summary["total_seconds"] == 420
    assert summary["productive_seconds"] == 240
    assert summary["distracting_seconds"] == 180

    # Daily Digital Wellbeing breakdown + category override
    daily = client.get("/api/v1/extension/daily").json()
    assert daily["total_seconds"] == 420
    assert len(daily["week_strip"]) == 7
    assert daily["domains"][0]["domain"] == "leetcode.com"
    assert daily["domains"][0]["share_pct"] == 57.1
    cat_upd = client.patch(
        "/api/v1/extension/domains/category",
        json={"domain": "youtube.com", "category": "productive"},
        headers=csrf,
    )
    assert cat_upd.status_code == 200
    assert cat_upd.json()["updated_rows"] == 1
    assert client.get("/api/v1/extension/daily").json()["focus_ratio_pct"] == 100.0

    # Sync status works with Bearer token
    st = client.get("/api/v1/extension/sync/status", headers=auth_hdr)
    assert st.status_code == 200
    assert st.json()["active_rules"] == 3

    # Fire LeetCode Accepted twice -> second call MUST dedupe!
    ev1 = client.post(
        "/api/v1/extension/sync/event",
        json={
            "trigger_type": "leetcode_accepted",
            "external_ref": "leetcode:two-sum",
            "title": "LeetCode Accepted: Two Sum",
            "domain": "leetcode.com",
        },
        headers=auth_hdr,
    )
    assert ev1.status_code == 200
    assert ev1.json()["applied"] == 2

    ev_dup = client.post(
        "/api/v1/extension/sync/event",
        json={
            "trigger_type": "leetcode_accepted",
            "external_ref": "leetcode:two-sum",
            "title": "LeetCode Accepted: Two Sum",
            "domain": "leetcode.com",
        },
        headers=auth_hdr,
    )
    assert ev_dup.status_code == 200
    assert ev_dup.json()["applied"] == 0
    assert ev_dup.json()["skipped_duplicates"] == 2

    # Confirm habit & tracker actually updated in DB
    h_after = client.get(f"/api/v1/habits/{habit['id']}").json()
    assert h_after["completed_today"] is True
    t_after = client.get(f"/api/v1/trackers/{tracker['id']}").json()
    assert t_after["current_value"] == 1.0

    # Random YouTube meme does NOT match keyword filter
    meme = client.post(
        "/api/v1/extension/sync/event",
        json={
            "trigger_type": "video_completed",
            "external_ref": "youtube:meme123",
            "title": "Funny cats compilation",
            "domain": "youtube.com",
            "duration_watched_seconds": 900,
        },
        headers=auth_hdr,
    )
    assert meme.json()["matched_rules"] == 0

    # Matching ML lecture creates a pending approval event, then approve -> task done!
    lec = client.post(
        "/api/v1/extension/sync/event",
        json={
            "trigger_type": "video_completed",
            "external_ref": "youtube:ml01",
            "title": "Machine Learning Lecture 1",
            "domain": "youtube.com",
            "duration_watched_seconds": 1200,
        },
        headers=auth_hdr,
    )
    assert lec.json()["pending"] == 1
    lec_ev_id = lec.json()["events"][0]["id"]
    assert client.get(f"/api/v1/tasks/{task['id']}").json()["status"] != "done"
    assert client.post(f"/api/v1/extension/events/{lec_ev_id}/approve", headers=csrf).status_code == 200
    assert client.get(f"/api/v1/tasks/{task['id']}").json()["status"] == "done"

    # Undo reverses all 3 entity types cleanly
    for ev in ev1.json()["events"]:
        assert client.post(f"/api/v1/extension/events/{ev['id']}/undo", headers=csrf).status_code == 200
    assert client.post(f"/api/v1/extension/events/{lec_ev_id}/undo", headers=csrf).status_code == 200
    assert client.get(f"/api/v1/habits/{habit['id']}").json()["completed_today"] is False
    assert client.get(f"/api/v1/trackers/{tracker['id']}").json()["current_value"] == 0.0
    assert client.get(f"/api/v1/tasks/{task['id']}").json()["status"] != "done"

    # Second user cannot target owner's habit or revoke owner's token
    client.cookies.clear()
    register_user(client, email="other_ext@example.com")
    csrf2 = get_csrf_headers(client)
    assert (
        client.post(
            "/api/v1/extension/rules",
            json={
                "name": "IDOR Rule",
                "trigger_type": "leetcode_accepted",
                "target_type": "habit",
                "target_id": habit["id"],
            },
            headers=csrf2,
        ).status_code
        == 400
    )
    assert client.delete(f"/api/v1/extension/tokens/{tok_data['id']}", headers=csrf2).status_code == 404

    # Owner revokes token -> Bearer request rejected with 401
    client.cookies.clear()
    client.post(
        "/api/v1/auth/login",
        json={"email": "ext@example.com", "password": "StrongPass!2026"},
        headers=get_csrf_headers(client),
    )
    csrf_owner = get_csrf_headers(client)
    assert client.delete(f"/api/v1/extension/tokens/{tok_data['id']}", headers=csrf_owner).status_code == 204
    assert client.get("/api/v1/extension/sync/status", headers=auth_hdr).status_code == 401
