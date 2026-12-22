"""Tests for AI LifeOS: migration, encryption, onboarding, memory, planner, travel, assistant, reviews, IDOR."""

from __future__ import annotations

import os
import tempfile
from datetime import UTC, datetime, timedelta
from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.encryption import decrypt_sensitive_text, encrypt_sensitive_text
from app.models.ai_lifeos import UserSavedLocation
from app.workers.tasks import run_ai_lifeos_automation_scan
from tests.conftest import get_csrf_headers, register_user


def test_alembic_upgrade_downgrade_0003() -> None:
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    try:
        cfg = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
        cfg.set_main_option("sqlalchemy.url", f"sqlite:///{Path(path).as_posix()}")
        command.upgrade(cfg, "head")
        command.downgrade(cfg, "20261219_0002")
        command.upgrade(cfg, "head")
    finally:
        for suf in ("", "-wal", "-shm"):
            try:
                Path(f"{path}{suf}").unlink(missing_ok=True)
            except OSError:
                pass


def test_location_encryption_roundtrip() -> None:
    s = Settings(secret_key="a-very-strong-test-secret-key-for-encryption-123456")
    ct = encrypt_sensitive_text("221B Baker Street, Suite 4", s)
    assert ct is not None
    assert "Baker Street" not in ct
    assert decrypt_sensitive_text(ct, s) == "221B Baker Street, Suite 4"
    assert decrypt_sensitive_text(ct + "tampered", s) is None


def test_ai_onboarding_memory_and_encrypted_locations(client: TestClient) -> None:
    register_user(client, email="lifeos1@example.com")
    csrf = get_csrf_headers(client)

    # 1. Start onboarding
    r = client.post("/api/v1/ai/onboarding/start", headers=csrf)
    assert r.status_code == 200
    st = r.json()
    assert st["step"] == 0
    assert st["ai_mode"] == "deterministic"
    conv_id = st["conversation_id"]

    # 2. Answer step 0 (profile)
    r = client.post(
        "/api/v1/ai/onboarding/message",
        json={"conversation_id": conv_id, "message": "I am a CS student in Bengaluru, prefer concise style."},
        headers=csrf,
    )
    assert r.status_code == 200
    assert r.json()["step"] == 1
    assert len(r.json()["saved_memories"]) >= 1

    # 3. Answer step 1 (ambitions) & step 2 (routine)
    r = client.post(
        "/api/v1/ai/onboarding/message",
        json={"conversation_id": conv_id, "message": "Master DSA and build ML projects in the next 3 months."},
        headers=csrf,
    )
    assert r.status_code == 200
    r = client.post(
        "/api/v1/ai/onboarding/message",
        json={
            "conversation_id": conv_id,
            "message": "Wake at 7am, college 08:00-16:00, commute 45 min, gym at 19:00, sleep at 22:30.",
        },
        headers=csrf,
    )
    assert r.status_code == 200
    routine = r.json()["profile_snapshot"]["routine"]
    assert routine["work_hours"] == "08:00-16:00"
    assert routine["commute_minutes"] == 45

    # Skip remaining optional steps & complete onboarding
    for _ in range(3):
        r = client.post(
            "/api/v1/ai/onboarding/message",
            json={"conversation_id": conv_id, "skip": True},
            headers=csrf,
        )
        assert r.status_code == 200
    assert r.json()["done"] is True

    # Create a real goal & habit so sync_existing_data picks them up
    assert client.post("/api/v1/goals", json={"title": "Ace Algorithms", "target_value": 100}, headers=csrf).status_code == 201
    assert client.post("/api/v1/habits", json={"name": "Morning Run"}, headers=csrf).status_code == 201

    r = client.post("/api/v1/ai/onboarding/complete", json={"sync_existing_data": True}, headers=csrf)
    assert r.status_code == 200
    prof = r.json()
    assert prof["onboarding_completed"] is True
    assert any(m["source"] == "app_sync" for m in prof["memories"])

    # Manual memory CRUD + export
    r_mem = client.post(
        "/api/v1/ai/memories",
        json={"category": "productivity_preference", "memory_key": "study_slot", "memory_value": "Morning deep focus"},
        headers=csrf,
    )
    assert r_mem.status_code == 201
    mem_id = r_mem.json()["id"]
    assert client.patch(f"/api/v1/ai/memories/{mem_id}", json={"memory_value": "Early morning focus"}, headers=csrf).status_code == 200
    exp = client.get("/api/v1/ai/export")
    assert exp.status_code == 200
    assert "Early morning focus" in str(exp.json())
    assert client.delete(f"/api/v1/ai/memories/{mem_id}", headers=csrf).status_code == 200

    # Encrypted saved location: verify ciphertext in DB, plaintext only for owner API
    r_loc = client.post(
        "/api/v1/ai/locations",
        json={
            "label": "Home",
            "location_type": "home",
            "city": "Bengaluru",
            "address": "42 Private Lane, Apt 9B",
            "default_commute_minutes": 30,
            "preferred_mode": "transit",
        },
        headers=csrf,
    )
    assert r_loc.status_code == 201
    assert r_loc.json()["has_encrypted_address"] is True
    assert r_loc.json()["address"] == "42 Private Lane, Apt 9B"

    from app.core.database import get_session_factory
    with get_session_factory()() as db:
        row = db.query(UserSavedLocation).first()
        assert row is not None and row.encrypted_address is not None
        assert "Private Lane" not in row.encrypted_address

    # Reset AI memory clears profile & memories
    r_reset = client.post("/api/v1/ai/memories/reset", headers=csrf)
    assert r_reset.status_code == 200
    assert client.get("/api/v1/ai/memories").json() == []


def test_travel_planner_reschedule_assistant_and_reviews(client: TestClient) -> None:
    register_user(client, email="planner1@example.com")
    csrf = get_csrf_headers(client)

    # Seed task, fixed calendar event, and travel plan
    tomorrow = datetime.now(UTC).date() + timedelta(days=1)
    assert client.post(
        "/api/v1/tasks",
        json={
            "title": "Finish ML Assignment",
            "priority": "urgent",
            "estimated_minutes": 60,
            "due_at": datetime.combine(tomorrow, datetime.min.time(), tzinfo=UTC).isoformat(),
        },
        headers=csrf,
    ).status_code == 201
    ev_start = datetime.combine(tomorrow, datetime.min.time(), tzinfo=UTC).replace(hour=10)
    assert client.post(
        "/api/v1/calendar/events",
        json={
            "title": "Team Standup",
            "start_at": ev_start.isoformat(),
            "end_at": (ev_start + timedelta(minutes=60)).isoformat(),
        },
        headers=csrf,
    ).status_code == 201

    # Travel parse honestly reports unconfigured routing & missing duration
    rp = client.post(
        "/api/v1/ai/travel/parse",
        json={"text": "I'm travelling to Bhopal tomorrow by train morning"},
        headers=csrf,
    )
    assert rp.status_code == 200
    assert rp.json()["destination"] == "Bhopal"
    assert rp.json()["transport_mode"] == "train"
    assert rp.json()["route_duration_minutes"] is None
    assert rp.json()["duration_source"] == "estimate_unknown"

    # Travel plan overlapping standup reports conflict!
    rt = client.post(
        "/api/v1/ai/travel",
        json={
            "title": "Trip to Bhopal",
            "destination": "Bhopal",
            "departure_time": (ev_start - timedelta(minutes=30)).isoformat(),
            "transport_mode": "train",
        },
        headers=csrf,
    )
    assert rt.status_code == 201
    assert rt.json()["duration_source"] == "estimate_unknown"
    assert any(c["title"] == "Team Standup" for c in rt.json()["conflicts"])

    # Generate daily plan -> validates schedule & honors fixed events/travel
    rg = client.post("/api/v1/ai/planner/generate", json={"plan_date": tomorrow.isoformat()}, headers=csrf)
    assert rg.status_code == 200
    plan = rg.json()
    assert plan["status"] == "proposed"
    assert len(plan["blocks"]) >= 3
    assert any(b["activity_type"] == "travel" for b in plan["blocks"])
    assert any(w["code"] == "travel_duration_unknown" for w in plan["validation_warnings"])

    # Lock a block, then regenerate via reschedule ("woke up 2 hours late") -> produces diff & keeps locked block!
    first_block = plan["blocks"][0]
    ru = client.patch(
        f"/api/v1/ai/planner/{tomorrow.isoformat()}",
        json={"blocks": [{"id": first_block["id"], "is_locked": True}]},
        headers=csrf,
    )
    assert ru.status_code == 200
    rr = client.post(
        "/api/v1/ai/planner/reschedule",
        json={"plan_date": tomorrow.isoformat(), "reason": "I woke up two hours late and feel tired"},
        headers=csrf,
    )
    assert rr.status_code == 200
    assert rr.json()["latest_diff"] is not None

    # Approve plan
    ra = client.post(f"/api/v1/ai/planner/{tomorrow.isoformat()}/approve", headers=csrf)
    assert ra.status_code == 200
    assert ra.json()["status"] == "approved"

    # Assistant chat: preference detection proposes save_memory (never silent write!)
    rc = client.post("/api/v1/ai/chat", json={"message": "I prefer studying in the morning"}, headers=csrf)
    assert rc.status_code == 200
    assert len(rc.json()["proposed_actions"]) == 1
    act = rc.json()["proposed_actions"][0]
    assert act["action_type"] == "save_memory"
    assert client.get("/api/v1/ai/memories").json() == []  # not written until approved!
    rx = client.post(
        "/api/v1/ai/actions/execute",
        json={"action_type": act["action_type"], "payload": act["payload"]},
        headers=csrf,
    )
    assert rx.status_code == 200
    assert len(client.get("/api/v1/ai/memories").json()) == 1

    # Daily & Weekly reviews
    assert client.get("/api/v1/ai/briefing/today").status_code == 200
    dr = client.post(
        "/api/v1/ai/reviews/daily",
        json={"accomplished": "Built LifeOS", "energy_rating": 4, "tomorrow_adjustment": "Keep mornings light"},
        headers=csrf,
    )
    assert dr.status_code == 201
    wr = client.post("/api/v1/ai/reviews/weekly", json={"mode": "plan"}, headers=csrf)
    assert wr.status_code == 201
    assert len(client.get("/api/v1/ai/reviews/history").json()) >= 2

    # Privacy disable AI blocks generation/chat
    assert client.patch("/api/v1/ai/profile", json={"ai_enabled": False}, headers=csrf).status_code == 200
    assert client.post("/api/v1/ai/chat", json={"message": "Plan my day"}, headers=csrf).status_code == 400


def test_cross_user_isolation_and_automation_idempotency(client: TestClient, test_settings: Settings) -> None:
    register_user(client, email="owner_ai@example.com")
    csrf1 = get_csrf_headers(client)
    mem = client.post(
        "/api/v1/ai/memories",
        json={"category": "long_term_goal", "memory_key": "secret_goal", "memory_value": "Owner only"},
        headers=csrf1,
    ).json()
    loc = client.post(
        "/api/v1/ai/locations",
        json={"label": "Home", "location_type": "home", "address": "Owner Secret St"},
        headers=csrf1,
    ).json()
    tr = client.post(
        "/api/v1/ai/travel",
        json={"title": "Secret Trip", "destination": "Goa", "departure_time": (datetime.now(UTC) + timedelta(days=2)).isoformat()},
        headers=csrf1,
    ).json()
    conv = client.post("/api/v1/ai/chat", json={"message": "What should I focus on?"}, headers=csrf1).json()
    # Enable automation for owner at current UTC hour
    cur_hh = datetime.now(UTC).strftime("%H:00")
    assert client.patch(
        "/api/v1/ai/profile",
        json={"auto_morning_briefing": True, "morning_briefing_time": cur_hh, "auto_evening_review": True, "evening_review_time": cur_hh},
        headers=csrf1,
    ).status_code == 200

    # Automation is idempotent across duplicate runs
    c1 = run_ai_lifeos_automation_scan(test_settings)
    c2 = run_ai_lifeos_automation_scan(test_settings)
    assert c1["briefings"] == 1 and c1["evening_prompts"] == 1
    assert c2["briefings"] == 0 and c2["evening_prompts"] == 0

    # Second user CANNOT access, update, or delete owner's AI resources
    client.cookies.clear()
    register_user(client, email="other_ai@example.com")
    csrf2 = get_csrf_headers(client)
    assert client.get("/api/v1/ai/memories").json() == []
    assert client.delete(f"/api/v1/ai/memories/{mem['id']}", headers=csrf2).status_code == 404
    assert client.delete(f"/api/v1/ai/locations/{loc['id']}", headers=csrf2).status_code == 404
    assert client.delete(f"/api/v1/ai/travel/{tr['id']}", headers=csrf2).status_code == 404
    assert client.get(f"/api/v1/ai/conversations/{conv['conversation_id']}").status_code == 404
    assert client.delete(f"/api/v1/ai/conversations/{conv['conversation_id']}", headers=csrf2).status_code == 404


def test_one_prompt_workspace_bootstrap_preview_apply_and_dedupe(client: TestClient) -> None:
    register_user(client, email="bootstrap@example.com")
    csrf = get_csrf_headers(client)

    prompt = (
        "I'm a final-year CS student waking at 7am, college 09:00-16:00, commute 30 min, sleep at 11pm. "
        "I want to master DSA (150 problems in 3 months), build a SaaS Portfolio project, "
        "keep a daily Gym (60 min) and Reading (20 min) habit, track my GPA and ML coursework, "
        "and submit my ML assignment by Friday."
    )

    # 1. Preview makes ZERO database writes
    rp = client.post("/api/v1/ai/bootstrap/preview", json={"prompt": prompt}, headers=csrf)
    assert rp.status_code == 200
    bp = rp.json()["blueprint"]
    assert len(bp["trackers"]) >= 2
    assert len(bp["goals"]) >= 1
    assert len(bp["habits"]) >= 2
    assert len(bp["projects"]) >= 1
    assert len(bp["tasks"]) >= 1
    assert bp["profile_updates"]["work_hours"] == "09:00-16:00"
    assert bp["profile_updates"]["commute_minutes"] == 30

    assert client.get("/api/v1/trackers").json()["items"] == []
    assert client.get("/api/v1/goals").json() == []
    assert client.get("/api/v1/habits").json() == []
    assert client.get("/api/v1/projects").json() == []

    # 2. Apply creates everything atomically & builds daily plan including goals (verifies Goal.status fix!)
    ra = client.post("/api/v1/ai/bootstrap/apply", json={"blueprint": bp}, headers=csrf)
    assert ra.status_code == 201
    created = ra.json()["created"]
    assert created["trackers"] >= 2
    assert created["goals"] >= 1
    assert created["habits"] >= 2
    assert created["projects"] >= 1
    assert created["tasks"] >= 1
    assert ra.json()["daily_plan_id"] is not None

    # Confirm real DB persistence across all 5 modules + AI Daily Planner sees active goal
    assert len(client.get("/api/v1/trackers").json()["items"]) == created["trackers"]
    assert len(client.get("/api/v1/goals").json()) == created["goals"]
    assert len(client.get("/api/v1/habits").json()) == created["habits"]
    assert len(client.get("/api/v1/projects").json()) == created["projects"]
    assert len(client.get("/api/v1/tasks").json()["items"]) == created["tasks"]
    today_plan = client.get("/api/v1/ai/planner/today").json()
    assert today_plan is not None
    assert today_plan["context_snapshot"]["goals_count"] == created["goals"]

    # 3. Re-applying same blueprint skips duplicates cleanly
    ra2 = client.post("/api/v1/ai/bootstrap/apply", json={"blueprint": bp}, headers=csrf)
    assert ra2.status_code == 201
    assert ra2.json()["created"]["skipped_duplicates"] >= 5
    assert ra2.json()["created"]["trackers"] == 0
    assert ra2.json()["created"]["goals"] == 0


def test_full_day_hourly_planner_from_history_and_morning_prompt(client: TestClient) -> None:
    register_user(client, email="hourly@example.com")
    csrf = get_csrf_headers(client)

    assert (
        client.post(
            "/api/v1/tasks",
            json={"title": "Finish Algorithms Lab", "priority": "high", "estimated_minutes": 60},
            headers=csrf,
        ).status_code
        == 201
    )
    assert (
        client.post(
            "/api/v1/ai/reviews/daily",
            json={"energy_rating": 4, "accomplished": "Solid morning coding"},
            headers=csrf,
        ).status_code
        == 201
    )

    # 1. Auto-create today from history (every waking hour covered, zero overlaps)
    auto_res = client.get("/api/v1/ai/planner/today?auto_create=true")
    assert auto_res.status_code == 200
    auto_plan = auto_res.json()
    assert auto_plan["context_snapshot"]["plan_source"] == "user_history"
    assert auto_plan["context_snapshot"]["hour_by_hour"] is True
    assert auto_plan["context_snapshot"]["history_insights"]["avg_energy_rating"] == 4.0
    blocks = auto_plan["blocks"]
    assert len(blocks) >= 12
    assert not [w for w in auto_plan["validation_warnings"] if w.get("code") == "overlap"]

    for i in range(1, len(blocks)):
        prev_end = datetime.fromisoformat(blocks[i - 1]["end_time"].replace("Z", "+00:00"))
        cur_start = datetime.fromisoformat(blocks[i]["start_time"].replace("Z", "+00:00"))
        gap_mins = (cur_start - prev_end).total_seconds() / 60
        assert gap_mins <= 15, f"Unexpected gap of {gap_mins}m between blocks"

    # 2. Override with specialized morning prompt
    target_date = (datetime.now(UTC).date() + timedelta(days=1)).isoformat()
    prompt_res = client.post(
        "/api/v1/ai/planner/generate",
        json={
            "plan_date": target_date,
            "morning_prompt": "Wake at 8am, sleep at 11pm, 2 hours ML revision at 10am, lunch at 1pm, skip gym",
            "hour_by_hour": True,
        },
        headers=csrf,
    )
    assert prompt_res.status_code == 200
    p_plan = prompt_res.json()
    assert p_plan["context_snapshot"]["plan_source"] == "morning_prompt"
    p_blocks = p_plan["blocks"]
    titles_low = [b["title"].lower() for b in p_blocks]
    assert any("ml revision" in t for t in titles_low)
    assert any("lunch" in t for t in titles_low)
    assert not any("exercise" in t or "gym" in t for t in titles_low)
    assert not [w for w in p_plan["validation_warnings"] if w.get("code") == "overlap"]
    assert p_blocks[0]["start_time"].endswith("T08:00:00Z")
    assert p_blocks[-1]["end_time"].endswith("T23:00:00Z")


def test_weekly_plan_and_briefing_with_goals_json_safe(client: TestClient) -> None:
    register_user(client, email="weeklygoals@example.com")
    csrf = get_csrf_headers(client)

    g = client.post(
        "/api/v1/goals",
        json={"title": "Solve 150 DSA Problems", "target_value": 150, "current_value": 30},
        headers=csrf,
    )
    assert g.status_code == 201

    wp = client.post("/api/v1/ai/reviews/weekly", json={"mode": "plan"}, headers=csrf)
    assert wp.status_code == 201
    goals_payload = wp.json()["payload_json"]["goals"]
    assert len(goals_payload) == 1
    assert isinstance(goals_payload[0]["progress_pct"], (int, float))
    assert goals_payload[0]["progress_pct"] == 20.0

    br = client.get("/api/v1/ai/briefing/today")
    assert br.status_code == 200
    assert isinstance(br.json()["active_goals"][0]["progress_pct"], (int, float))


def test_ai_gateway_defaults_fallback_multiturn_tools_and_new_actions(
    client: TestClient,
    monkeypatch,
) -> None:
    from unittest.mock import MagicMock

    import httpx

    from app.services.ai_provider_service import _DEFAULT_MODELS, AIProviderService, AIResponse, AIToolCall

    assert _DEFAULT_MODELS["gemini"] == "gemini-2.5-flash"
    assert _DEFAULT_MODELS["openai"] == "gpt-4.1-mini"
    assert _DEFAULT_MODELS["anthropic"] == "claude-sonnet-4-20250514"

    register_user(client, email="aiupgrade@example.com")
    csrf = get_csrf_headers(client)

    # Seed task & execute new actions (create_habit, create_goal, complete_task)
    h_act = client.post(
        "/api/v1/ai/actions/execute",
        json={"action_type": "create_habit", "payload": {"name": "Read 20 pages", "frequency_type": "daily"}},
        headers=csrf,
    )
    assert h_act.status_code == 200
    assert h_act.json()["entity_type"] == "habit"

    g_act = client.post(
        "/api/v1/ai/actions/execute",
        json={"action_type": "create_goal", "payload": {"title": "Ship v5", "target_value": 50, "unit_label": "pts"}},
        headers=csrf,
    )
    assert g_act.status_code == 200
    assert g_act.json()["entity_type"] == "goal"

    task = client.post("/api/v1/tasks", json={"title": "Refactor cache"}, headers=csrf).json()
    c_act = client.post(
        "/api/v1/ai/actions/execute",
        json={"action_type": "complete_task", "payload": {"task_id": task["id"]}},
        headers=csrf,
    )
    assert c_act.status_code == 200
    assert client.get(f"/api/v1/tasks/{task['id']}").json()["status"] == "done"

    # Cross-user IDOR on complete_task
    client.cookies.clear()
    register_user(client, email="aiupgrade2@example.com")
    csrf2 = get_csrf_headers(client)
    assert (
        client.post(
            "/api/v1/ai/actions/execute",
            json={"action_type": "complete_task", "payload": {"task_id": task["id"]}},
            headers=csrf2,
        ).status_code
        == 404
    )

    # Verify fallback model failover when primary returns 503
    called_models: list[str] = []

    def fake_call_openai_compat(self, *, model_name, **kwargs):
        called_models.append(model_name)
        if model_name == "primary-model":
            req = httpx.Request("POST", "https://example.com/v1/chat/completions")
            resp = httpx.Response(503, request=req)
            raise httpx.HTTPStatusError("down", request=req, response=resp)
        return AIResponse(ok=True, mode="hybrid_llm", text="Fallback answered!", prompt_tokens=10, completion_tokens=5)

    from app.core.config import Settings

    fb_settings = Settings(
        environment="testing",
        ai_provider="openai",
        ai_api_key="test-key",
        ai_model="primary-model",
        ai_fallback_model="backup-model",
        ai_max_retries=0,
    )
    monkeypatch.setattr(AIProviderService, "_call_openai_compat", fake_call_openai_compat)
    fake_db = MagicMock()
    svc = AIProviderService(fake_db, fb_settings)
    from uuid import uuid4

    out = svc.complete(
        user_id=uuid4(),
        feature="chat",
        system_prompt="sys",
        messages=[{"role": "user", "content": "hi"}],
    )
    assert out.ok is True
    assert out.model_used == "backup-model"
    assert called_models == ["primary-model", "backup-model"]

    # Verify 2-pass tool calling + multi-turn history flows into Pass 2
    seen_calls: list[list[dict]] = []

    def fake_complete_loop(self, *, feature, messages, **kwargs):
        seen_calls.append(messages)
        if len(seen_calls) == 1:
            return AIResponse(
                ok=True,
                mode="hybrid_llm",
                text="",
                tool_calls=[AIToolCall(id="tc1", name="read_screen_time", arguments={})],
            )
        return AIResponse(ok=True, mode="hybrid_llm", text="You spent 0m distracting today.")

    # Log in back as user 1 to verify conversation GROUP BY count and 2-pass chat
    client.cookies.clear()
    client.post(
        "/api/v1/auth/login",
        json={"email": "aiupgrade@example.com", "password": "StrongPass!2026"},
        headers=get_csrf_headers(client),
    )
    csrf1 = get_csrf_headers(client)
    first_chat = client.post("/api/v1/ai/chat", json={"message": "Hello assistant"}, headers=csrf1)
    assert first_chat.status_code == 200
    cid = first_chat.json()["conversation_id"]

    monkeypatch.setattr(AIProviderService, "is_configured", property(lambda self: True))
    monkeypatch.setattr(AIProviderService, "complete", fake_complete_loop)
    second_chat = client.post(
        "/api/v1/ai/chat",
        json={"conversation_id": cid, "message": "Check my screen time"},
        headers=csrf1,
    )
    assert second_chat.status_code == 200
    assert second_chat.json()["reply"] == "You spent 0m distracting today."
    assert len(seen_calls) == 2
    # Pass 1 received prior turn ("Hello assistant"); Pass 2 received verified tool output JSON!
    assert any("Hello assistant" in str(m.get("content", "")) for m in seen_calls[0])
    assert any("tool_results" in str(m.get("content", "")) and "top_domains" in str(m.get("content", "")) for m in seen_calls[1])

    convs = client.get("/api/v1/ai/conversations").json()
    matched = [c for c in convs if c["id"] == cid]
    assert matched and matched[0]["message_count"] == 4

