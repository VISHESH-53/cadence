"""Tracker CRUD, progress history, analytics, notifications, IDOR isolation, uploads, and migrations tests."""

from __future__ import annotations

import io
from datetime import UTC, datetime, timedelta

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import create_engine, inspect

from app.core.config import Settings
from app.workers.tasks import run_deadline_reminder_scan
from tests.conftest import get_csrf_headers, make_second_client, register_user


def test_unauthorized_api_requests_blocked(client: TestClient) -> None:
    for path in (
        "/api/v1/users/me",
        "/api/v1/trackers",
        "/api/v1/categories",
        "/api/v1/tags",
        "/api/v1/dashboard",
        "/api/v1/analytics",
        "/api/v1/activity",
        "/api/v1/notifications",
    ):
        assert client.get(path).status_code == 401


def test_full_tracker_lifecycle_progress_and_analytics(client: TestClient, test_settings: Settings) -> None:
    register_user(client, email="owner@example.com")
    headers = get_csrf_headers(client)

    cats = client.get("/api/v1/categories").json()
    cat_id = cats[0]["id"]

    tag_resp = client.post("/api/v1/tags", json={"name": "Q4", "color": "blue"}, headers=headers)
    assert tag_resp.status_code == 201
    tag_id = tag_resp.json()["id"]

    due_soon = (datetime.now(UTC) + timedelta(hours=12)).isoformat()
    create_resp = client.post(
        "/api/v1/trackers",
        json={
            "title": "Launch Billing API",
            "description": "Ship Stripe webhook verification and invoice PDFs.",
            "category_id": cat_id,
            "tag_ids": [tag_id],
            "priority": "high",
            "metric_unit": "count",
            "target_value": 10,
            "current_value": 2,
            "due_date": due_soon,
        },
        headers=headers,
    )
    assert create_resp.status_code == 201, create_resp.text
    tracker = create_resp.json()
    tid = tracker["id"]
    assert tracker["progress_pct"] == 20.0
    assert tracker["status"] == "in_progress"
    assert tracker["category"]["id"] == cat_id
    assert tracker["tags"][0]["name"] == "q4"

    # Log historical progress entry (+3 -> 5 / 10 = 50%)
    p1 = client.post(
        f"/api/v1/trackers/{tid}/progress",
        json={
            "mode": "increment",
            "value": 3,
            "note": "Completed webhook signature verification",
            "entry_date": datetime.now(UTC).date().isoformat(),
        },
        headers=headers,
    )
    assert p1.status_code == 201
    assert p1.json()["tracker"]["current_value"] == 5.0
    assert p1.json()["tracker"]["progress_pct"] == 50.0
    entry_p1_id = p1.json()["entry"]["id"]

    # Log completion entry (set 10 -> 100%, auto-completes + triggers notification)
    p2 = client.post(
        f"/api/v1/trackers/{tid}/progress",
        json={"mode": "set", "value": 10, "note": "Shipped to production"},
        headers=headers,
    )
    assert p2.status_code == 201
    assert p2.json()["tracker"]["status"] == "completed"
    assert p2.json()["tracker"]["progress_pct"] == 100.0
    entry_p2_id = p2.json()["entry"]["id"]

    # Delete latest progress entry -> exact recalculation back to 5 / 10 (50%, in_progress)
    recalc = client.delete(f"/api/v1/trackers/{tid}/progress/{entry_p2_id}", headers=headers)
    assert recalc.status_code == 200
    assert recalc.json()["current_value"] == 5.0
    assert recalc.json()["progress_pct"] == 50.0
    assert recalc.json()["status"] == "in_progress"

    # Confirm history contains remaining entries & summaries
    hist = client.get(f"/api/v1/trackers/{tid}/progress").json()
    assert hist["total"] == 2
    assert any(item["id"] == entry_p1_id for item in hist["items"])
    assert len(hist["weekly_summary"]) >= 1
    assert len(hist["monthly_summary"]) >= 1

    # Create an overdue tracker
    overdue_due = (datetime.now(UTC) - timedelta(days=2)).isoformat()
    overdue_resp = client.post(
        "/api/v1/trackers",
        json={"title": "Overdue Audit", "priority": "urgent", "due_date": overdue_due},
        headers=headers,
    )
    assert overdue_resp.status_code == 201
    assert overdue_resp.json()["is_overdue"] is True

    # Verify deadline reminder worker creates deduped notifications (running twice does not duplicate!)
    res1 = run_deadline_reminder_scan(test_settings)
    res2 = run_deadline_reminder_scan(test_settings)
    assert res1["reminders"] == 1
    assert res1["overdue"] == 1
    assert res2["reminders"] == 0
    assert res2["overdue"] == 0

    # Dashboard KPIs strictly reflect database state
    dash = client.get("/api/v1/dashboard").json()
    assert dash["kpis"]["total_trackers"] == 2
    assert dash["kpis"]["overdue_trackers"] == 1
    assert dash["kpis"]["completed_trackers"] == 0
    assert dash["kpis"]["average_progress_pct"] == 25.0

    # Analytics endpoint reflects real entries
    analytics = client.get("/api/v1/analytics?range=30d").json()
    assert analytics["total_entries_in_range"] == 2
    assert len(analytics["completion_trend"]) == 30
    assert len(analytics["weekday_patterns"]) == 7

    # Search, filter, sort
    filtered = client.get("/api/v1/trackers?q=Billing&priority=high&sort_by=progress_pct&sort_dir=desc").json()
    assert filtered["meta"]["total"] == 1
    assert filtered["items"][0]["id"] == tid

    # Archive & restore
    arch = client.post(f"/api/v1/trackers/{tid}/archive", headers=headers)
    assert arch.status_code == 200 and arch.json()["is_archived"] is True
    assert client.get("/api/v1/trackers?archived=false").json()["meta"]["total"] == 1
    assert client.get("/api/v1/trackers?archived=true").json()["meta"]["total"] == 1

    rest = client.post(f"/api/v1/trackers/{tid}/restore", headers=headers)
    assert rest.status_code == 200 and rest.json()["is_archived"] is False

    # Notifications read/mark-all
    notes = client.get("/api/v1/notifications").json()
    assert notes["unread_count"] >= 2
    mark_one = client.patch(
        f"/api/v1/notifications/{notes['items'][0]['id']}",
        json={"is_read": True},
        headers=headers,
    )
    assert mark_one.status_code == 200 and mark_one.json()["is_read"] is True
    assert client.post("/api/v1/notifications/read-all", headers=headers).status_code == 200
    assert client.get("/api/v1/notifications").json()["unread_count"] == 0

    # Delete tracker (soft delete)
    assert client.delete(f"/api/v1/trackers/{tid}", headers=headers).status_code == 200
    assert client.get(f"/api/v1/trackers/{tid}").status_code == 404


def test_strict_cross_user_isolation_idor(client: TestClient, test_settings: Settings) -> None:
    register_user(client, email="alice@example.com", full_name="Alice")
    alice_headers = get_csrf_headers(client)
    alice_cat_id = client.get("/api/v1/categories").json()[0]["id"]
    alice_tracker = client.post(
        "/api/v1/trackers",
        json={"title": "Alice Secret Roadmap", "category_id": alice_cat_id},
        headers=alice_headers,
    ).json()
    alice_tid = alice_tracker["id"]
    alice_note_id = client.get("/api/v1/notifications").json()["items"][0]["id"]

    with make_second_client(test_settings) as bob:
        register_user(bob, email="bob@example.com", full_name="Bob")
        bob_headers = get_csrf_headers(bob)

        # Bob cannot read, update, archive, delete, or log progress on Alice's tracker
        assert bob.get(f"/api/v1/trackers/{alice_tid}").status_code == 404
        assert (
            bob.patch(f"/api/v1/trackers/{alice_tid}", json={"title": "Hacked"}, headers=bob_headers).status_code
            == 404
        )
        assert bob.post(f"/api/v1/trackers/{alice_tid}/archive", headers=bob_headers).status_code == 404
        assert bob.delete(f"/api/v1/trackers/{alice_tid}", headers=bob_headers).status_code == 404
        assert (
            bob.post(
                f"/api/v1/trackers/{alice_tid}/progress",
                json={"mode": "set", "value": 99},
                headers=bob_headers,
            ).status_code
            == 404
        )
        assert bob.get(f"/api/v1/trackers/{alice_tid}/progress").status_code == 404

        # Bob cannot attach Alice's category to his tracker
        bad_cat = bob.post(
            "/api/v1/trackers",
            json={"title": "Bob Item", "category_id": alice_cat_id},
            headers=bob_headers,
        )
        assert bad_cat.status_code == 400

        # Bob cannot read/modify Alice's notification
        assert (
            bob.patch(
                f"/api/v1/notifications/{alice_note_id}",
                json={"is_read": True},
                headers=bob_headers,
            ).status_code
            == 404
        )
        # Bob's tracker list and dashboard do not include Alice's items
        assert bob.get("/api/v1/trackers").json()["meta"]["total"] == 0
        assert bob.get("/api/v1/dashboard").json()["kpis"]["total_trackers"] == 0


def test_avatar_upload_validation_and_security_headers(client: TestClient) -> None:
    register_user(client, email="media@example.com")
    headers = get_csrf_headers(client)

    # Check security headers on API responses
    me = client.get("/api/v1/users/me")
    assert me.headers["X-Content-Type-Options"] == "nosniff"
    assert me.headers["X-Frame-Options"] == "DENY"
    assert me.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"
    assert me.headers["Cache-Control"] == "no-store"
    assert "X-Request-ID" in me.headers

    # Reject spoofed executable pretending to be PNG
    bad = client.post(
        "/api/v1/users/me/avatar",
        files={"file": ("evil.png", b"MZ\x90\x00not-an-image", "image/png")},
        headers=headers,
    )
    assert bad.status_code == 400

    # Accept genuine PNG image, re-encode to WebP, and serve safely
    buf = io.BytesIO()
    Image.new("RGB", (64, 64), color=(37, 99, 235)).save(buf, format="PNG")
    ok = client.post(
        "/api/v1/users/me/avatar",
        files={"file": ("avatar.png", buf.getvalue(), "image/png")},
        headers=headers,
    )
    assert ok.status_code == 200
    avatar_url = ok.json()["profile"]["avatar_url"]
    assert avatar_url.endswith(".webp")

    served = client.get(avatar_url)
    assert served.status_code == 200
    assert served.headers["content-type"] == "image/webp"
    assert served.headers["X-Content-Type-Options"] == "nosniff"


def test_alembic_upgrade_and_downgrade(tmp_path) -> None:
    db_file = tmp_path / "alembic_check.db"
    url = f"sqlite:///{db_file.as_posix()}"
    cfg = Config("alembic.ini")
    cfg.set_main_option("sqlalchemy.url", url)

    command.upgrade(cfg, "head")
    eng = create_engine(url)
    tables = set(inspect(eng).get_table_names())
    expected = {
        "users",
        "user_profiles",
        "user_preferences",
        "user_sessions",
        "password_reset_tokens",
        "email_verification_tokens",
        "tracker_categories",
        "tracker_tags",
        "trackers",
        "tracker_tag_relations",
        "progress_entries",
        "activity_logs",
        "notifications",
    }
    assert expected.issubset(tables)
    eng.dispose()

    command.downgrade(cfg, "base")
    eng2 = create_engine(url)
    remaining = set(inspect(eng2).get_table_names()) - {"alembic_version"}
    assert remaining == set()
    eng2.dispose()
