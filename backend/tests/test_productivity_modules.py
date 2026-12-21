"""Comprehensive tests for Calendar, My Day, Tasks, Habits, Goals, Projects, Focus, Search, Extended Analytics, and IDOR."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.timezone_utils import expand_recurrence_dates, local_wall_to_utc
from app.workers.tasks import run_deadline_reminder_scan
from tests.conftest import get_csrf_headers, make_second_client, register_user


def test_projects_and_milestones_lifecycle(client: TestClient) -> None:
    register_user(client, email="proj@example.com")
    h = get_csrf_headers(client)

    p = client.post(
        "/api/v1/projects",
        json={"name": "Website Redesign", "color": "blue", "priority": "high", "notes": "Kickoff notes"},
        headers=h,
    )
    assert p.status_code == 201, p.text
    pid = p.json()["id"]

    ms = client.post(
        f"/api/v1/projects/{pid}/milestones",
        json={"title": "Design Signoff", "due_date": (datetime.now(UTC) + timedelta(hours=10)).isoformat()},
        headers=h,
    )
    assert ms.status_code == 201
    mid = ms.json()["id"]

    # Link task to project and complete milestone
    t = client.post(
        "/api/v1/tasks",
        json={"title": "Wireframe home page", "project_id": pid, "status": "todo"},
        headers=h,
    ).json()
    assert t["project_id"] == pid

    upd_ms = client.patch(
        f"/api/v1/projects/{pid}/milestones/{mid}",
        json={"is_completed": True},
        headers=h,
    )
    assert upd_ms.status_code == 200 and upd_ms.json()["is_completed"] is True

    proj = client.get(f"/api/v1/projects/{pid}").json()
    assert proj["task_count"] == 1
    assert proj["milestone_count"] == 1
    assert proj["completed_milestone_count"] == 1
    assert proj["completion_pct"] == 50.0


def test_advanced_tasks_subtasks_deps_recurrence_bulk_templates(client: TestClient) -> None:
    register_user(client, email="tasks@example.com")
    h = get_csrf_headers(client)

    t1 = client.post(
        "/api/v1/tasks",
        json={
            "title": "Weekly Standup Prep",
            "status": "todo",
            "priority": "high",
            "estimated_minutes": 30,
            "subtasks": ["Pull metrics", "Draft blockers"],
            "is_recurring": True,
            "recurrence_frequency": "weekly",
            "recurrence_interval": 1,
            "recurrence_weekdays": [0, 3],
            "scheduled_start": datetime.now(UTC).isoformat(),
            "scheduled_end": (datetime.now(UTC) + timedelta(minutes=30)).isoformat(),
        },
        headers=h,
    )
    assert t1.status_code == 201, t1.text
    tid1 = t1.json()["id"]
    assert t1.json()["subtask_count"] == 2
    assert len(t1.json()["occurrences"]) >= 1

    # Complete first subtask & toggle occurrence
    sub_id = t1.json()["subtasks"][0]["id"]
    assert (
        client.patch(
            f"/api/v1/tasks/{tid1}/subtasks/{sub_id}",
            json={"is_completed": True},
            headers=h,
        ).json()["is_completed"]
        is True
    )
    occ_id = t1.json()["occurrences"][0]["id"]
    assert (
        client.patch(
            f"/api/v1/tasks/{tid1}/occurrences/{occ_id}",
            json={"done": True},
            headers=h,
        ).json()["status"]
        == "done"
    )

    # Second task depends on t1; circular dependency must be rejected!
    t2 = client.post(
        "/api/v1/tasks",
        json={"title": "Send Weekly Report", "status": "todo", "depends_on_ids": [tid1]},
        headers=h,
    ).json()
    tid2 = t2["id"]
    assert t2["blocked_by_count"] == 1

    cycle = client.post(
        f"/api/v1/tasks/{tid1}/dependencies",
        json={"depends_on_task_id": tid2},
        headers=h,
    )
    assert cycle.status_code == 400
    assert cycle.json()["error"]["code"] == "dependency_cycle"

    # Comment + Duplicate + Template + Saved Filter + Bulk update/delete
    c = client.post(f"/api/v1/tasks/{tid2}/comments", json={"body": "Waiting for Monday data"}, headers=h)
    assert c.status_code == 201

    dup = client.post(f"/api/v1/tasks/{tid1}/duplicate", headers=h)
    assert dup.status_code == 201 and "(copy)" in dup.json()["title"]
    dup_id = dup.json()["id"]

    tpl = client.post(
        "/api/v1/tasks/templates",
        json={"name": "Release Check", "title_template": "Run release checklist", "subtask_titles": ["Tag", "Verify"]},
        headers=h,
    )
    assert tpl.status_code == 201
    inst = client.post(f"/api/v1/tasks/templates/{tpl.json()['id']}/instantiate", headers=h)
    assert inst.status_code == 201 and inst.json()["subtask_count"] == 2

    sf = client.post(
        "/api/v1/tasks/filters",
        json={"name": "Urgent work", "criteria_json": {"priority": "high"}},
        headers=h,
    )
    assert sf.status_code == 201

    assert (
        client.post(
            "/api/v1/tasks/bulk-update",
            json={"task_ids": [tid1, tid2], "status": "done"},
            headers=h,
        ).status_code
        == 200
    )
    assert client.get(f"/api/v1/tasks/{tid2}").json()["status"] == "done"

    assert (
        client.post("/api/v1/tasks/bulk-delete", json={"task_ids": [dup_id]}, headers=h).status_code == 200
    )
    assert client.get(f"/api/v1/tasks/{dup_id}").status_code == 404


def test_habits_schedule_streaks_and_schedule_change_preserves_history(client: TestClient) -> None:
    register_user(client, email="habits@example.com")
    h = get_csrf_headers(client)

    today = datetime.now(UTC).date()
    start = (today - timedelta(days=10)).isoformat()
    habit = client.post(
        "/api/v1/habits",
        json={
            "name": "Morning Run",
            "tracking_type": "duration",
            "target_value": 30,
            "unit_label": "min",
            "frequency_type": "daily",
            "rest_weekdays": [6],  # Sunday rest day
            "start_date": start,
            "reminder_time": f"{datetime.now(UTC).hour:02d}:00",
        },
        headers=h,
    )
    assert habit.status_code == 201, habit.text
    hid = habit.json()["id"]

    # Log 3 consecutive days ending today
    for delta in (2, 1, 0):
        d = (today - timedelta(days=delta)).isoformat()
        resp = client.post(
            f"/api/v1/habits/{hid}/log",
            json={"log_date": d, "value": 35},
            headers=h,
        )
        assert resp.status_code == 200

    detail = client.get(f"/api/v1/habits/{hid}?days=30").json()
    assert detail["current_streak"] >= 2
    assert len(detail["logs"]) == 3
    assert len(detail["heatmap"]) == 30
    assert len(detail["weekly_report"]) == 8

    # Change schedule -> historical logs MUST remain untouched
    updated = client.patch(
        f"/api/v1/habits/{hid}",
        json={"frequency_type": "weekdays"},
        headers=h,
    )
    assert updated.status_code == 200
    after = client.get(f"/api/v1/habits/{hid}").json()
    assert len(after["logs"]) == 3

    # Pause / resume
    assert client.patch(f"/api/v1/habits/{hid}", json={"is_paused": True}, headers=h).json()["is_paused"] is True
    assert client.patch(f"/api/v1/habits/{hid}", json={"is_paused": False}, headers=h).json()["is_paused"] is False


def test_goals_calendar_dst_recurrence_my_day_focus_search_analytics(
    client: TestClient, test_settings: Settings
) -> None:
    register_user(client, email="full@example.com")
    h = get_csrf_headers(client)

    # Set DST-observing timezone
    client.patch("/api/v1/users/me", json={"timezone": "America/New_York"}, headers=h)

    # Verify DST transition preserves wall-clock time (09:00 local before & after spring-forward 2026-03-08)
    from datetime import time as dt_time

    before_dst = local_wall_to_utc(date(2026, 3, 7), dt_time(9, 0), "America/New_York")
    after_dst = local_wall_to_utc(date(2026, 3, 9), dt_time(9, 0), "America/New_York")
    assert before_dst.hour == 14  # EST UTC-5
    assert after_dst.hour == 13  # EDT UTC-4

    occ_dates = expand_recurrence_dates(
        start_date=date(2026, 3, 7),
        range_start=date(2026, 3, 7),
        range_end=date(2026, 3, 10),
        frequency="daily",
    )
    assert len(occ_dates) == 4

    proj = client.post("/api/v1/projects", json={"name": "Alpha Launch"}, headers=h).json()
    task = client.post(
        "/api/v1/tasks",
        json={
            "title": "Finalize Alpha Docs",
            "project_id": proj["id"],
            "due_at": (datetime.now(UTC) + timedelta(hours=2)).isoformat(),
            "reminder_at": (datetime.now(UTC) - timedelta(minutes=5)).isoformat(),
        },
        headers=h,
    ).json()
    habit = client.post("/api/v1/habits", json={"name": "Read 20 pages"}, headers=h).json()

    goal = client.post(
        "/api/v1/goals",
        json={
            "title": "Ship Alpha",
            "target_value": 100,
            "task_ids": [task["id"]],
            "habit_ids": [habit["id"]],
            "due_date": (datetime.now(UTC) + timedelta(hours=8)).isoformat(),
        },
        headers=h,
    ).json()
    gid = goal["id"]
    assert len(goal["linked_tasks"]) == 1
    assert len(goal["linked_habits"]) == 1

    ms = client.post(f"/api/v1/goals/{gid}/milestones", json={"title": "Beta Ready"}, headers=h)
    assert ms.status_code == 201
    g_upd = client.post(f"/api/v1/goals/{gid}/progress", json={"mode": "set", "value": 60}, headers=h)
    assert g_upd.json()["progress_pct"] == 60.0

    # Calendar recurring event create, feed, reschedule
    now = datetime.now(UTC)
    ev = client.post(
        "/api/v1/calendar/events",
        json={
            "title": "Deep Work Block",
            "event_type": "event",
            "color": "blue",
            "start_at": now.isoformat(),
            "end_at": (now + timedelta(hours=1)).isoformat(),
            "recurrence": {"frequency": "daily", "interval": 1, "count_limit": 5},
        },
        headers=h,
    )
    assert ev.status_code == 201
    ev_id = ev.json()["source_id"]

    feed = client.get(
        f"/api/v1/calendar/feed?start={(now - timedelta(days=1)).isoformat().replace('+', '%2B')}&end={(now + timedelta(days=7)).isoformat().replace('+', '%2B')}"
    )
    assert feed.status_code == 200
    event_hits = [x for x in feed.json() if x["source_id"] == ev_id]
    assert len(event_hits) == 5

    resched = client.patch(
        f"/api/v1/calendar/events/{ev_id}",
        json={
            "start_at": (now + timedelta(hours=2)).isoformat(),
            "end_at": (now + timedelta(hours=3)).isoformat(),
        },
        headers=h,
    )
    assert resched.status_code == 200

    # My Day plan
    md = client.patch(
        "/api/v1/my-day",
        json={
            "daily_goals_text": "Finish Alpha docs and focus 2h",
            "note_content": "Quiet morning session.",
            "priorities": [
                {"rank": 1, "title": "Finalize Alpha Docs", "task_id": task["id"], "is_completed": False},
                {"rank": 2, "title": "Review PR queue", "is_completed": True},
            ],
        },
        headers=h,
    )
    assert md.status_code == 200
    assert len(md.json()["priorities"]) == 2
    assert md.json()["note_content"] == "Quiet morning session."

    # Focus Timer lifecycle (start -> pause -> resume -> interrupt -> complete)
    fs = client.post(
        "/api/v1/focus/start",
        json={"mode": "pomodoro", "planned_minutes": 25, "task_id": task["id"], "label": "Docs sprint"},
        headers=h,
    )
    assert fs.status_code == 201
    fid = fs.json()["id"]
    assert client.get("/api/v1/focus/active").json()["id"] == fid
    assert client.post(f"/api/v1/focus/{fid}/pause", headers=h).json()["status"] == "paused"
    assert client.post(f"/api/v1/focus/{fid}/resume", headers=h).json()["status"] == "running"
    assert client.post(f"/api/v1/focus/{fid}/interrupt", headers=h).json()["interruptions"] == 1
    done_fs = client.post(
        f"/api/v1/focus/{fid}/complete",
        json={"notes": "Solid session"},
        headers=h,
    )
    assert done_fs.json()["status"] == "completed"
    assert client.get("/api/v1/focus/active").json() is None

    # Reminder scan creates task + goal notifications deduped
    r1 = run_deadline_reminder_scan(test_settings)
    r2 = run_deadline_reminder_scan(test_settings)
    assert r1["task_reminders"] == 1
    assert r1["goal_alerts"] == 1
    assert r2["task_reminders"] == 0
    assert r2["goal_alerts"] == 0

    # Global search finds task, project, goal, event, habit
    sr = client.get("/api/v1/search?q=Alpha").json()
    found_types = {r["entity_type"] for r in sr["results"]}
    assert {"project", "task", "goal"}.issubset(found_types)

    # Extended analytics & transparent productivity score
    ea = client.get("/api/v1/analytics/extended").json()
    assert 0 <= ea["productivity_score"]["score"] <= 100
    assert "40%" in ea["productivity_score"]["explanation"]
    assert ea["goal_analytics"]["milestones_total"] == 1
    assert ea["focus_analytics"]["completed_sessions"] == 1


def test_cross_user_isolation_all_new_modules(client: TestClient, test_settings: Settings) -> None:
    register_user(client, email="a_prod@example.com")
    ha = get_csrf_headers(client)
    p = client.post("/api/v1/projects", json={"name": "Alice Project"}, headers=ha).json()
    t = client.post("/api/v1/tasks", json={"title": "Alice Task"}, headers=ha).json()
    hb = client.post("/api/v1/habits", json={"name": "Alice Habit"}, headers=ha).json()
    g = client.post("/api/v1/goals", json={"title": "Alice Goal"}, headers=ha).json()
    now = datetime.now(UTC)
    ev = client.post(
        "/api/v1/calendar/events",
        json={"title": "Alice Event", "start_at": now.isoformat(), "end_at": (now + timedelta(hours=1)).isoformat()},
        headers=ha,
    ).json()

    with make_second_client(test_settings) as bob:
        register_user(bob, email="b_prod@example.com")
        hbob = get_csrf_headers(bob)

        assert bob.get(f"/api/v1/projects/{p['id']}").status_code == 404
        assert bob.patch(f"/api/v1/projects/{p['id']}", json={"name": "X"}, headers=hbob).status_code == 404
        assert bob.get(f"/api/v1/tasks/{t['id']}").status_code == 404
        assert bob.delete(f"/api/v1/tasks/{t['id']}", headers=hbob).status_code == 404
        assert bob.get(f"/api/v1/habits/{hb['id']}").status_code == 404
        assert bob.post(f"/api/v1/habits/{hb['id']}/log", json={"value": 1}, headers=hbob).status_code == 404
        assert bob.get(f"/api/v1/goals/{g['id']}").status_code == 404
        assert bob.patch(f"/api/v1/calendar/events/{ev['source_id']}", json={"title": "X"}, headers=hbob).status_code == 404
        assert bob.get("/api/v1/search?q=Alice").json()["results"] == []


def test_alembic_upgrade_downgrade_0002(tmp_path) -> None:
    db_file = tmp_path / "mig_0002.db"
    cfg = Config("alembic.ini")
    cfg.set_main_option("sqlalchemy.url", f"sqlite:///{db_file.as_posix()}")
    command.upgrade(cfg, "head")
    command.downgrade(cfg, "20261219_0001")
    command.upgrade(cfg, "head")
