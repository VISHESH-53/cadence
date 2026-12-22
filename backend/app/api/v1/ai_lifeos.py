"""REST API routes for AI LifeOS: onboarding, memory, assistant, planner, travel, and reviews."""

from __future__ import annotations

import json
from datetime import UTC, date, datetime
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, verify_csrf
from app.core.database import get_db
from app.core.encryption import sanitize_for_prompt, wrap_untrusted_data
from app.core.exceptions import NotFoundError
from app.core.timezone_utils import user_today
from app.models.ai_lifeos import AIConversation, AIMessage, AIPlanChange
from app.models.user import User
from app.schemas.ai_lifeos import (
    AIChatRequest,
    AIChatResponse,
    AIConversationDetailResponse,
    AIConversationSummaryResponse,
    AIDailyPlanResponse,
    AIMemoryCreateRequest,
    AIMemoryResponse,
    AIMemoryUpdateRequest,
    AIPlanChangeResponse,
    AIProfileResponse,
    AIProfileUpdateRequest,
    AIReviewResponse,
    AIStatusResponse,
    AIUsageSummaryResponse,
    BootstrapApplyRequest,
    BootstrapApplyResponse,
    BootstrapPreviewRequest,
    BootstrapPreviewResponse,
    DailyReviewRequest,
    ExecuteActionRequest,
    ExecuteActionResponse,
    GeneratePlanRequest,
    OnboardingCompleteRequest,
    OnboardingMessageRequest,
    OnboardingMessageResponse,
    OnboardingStartResponse,
    RescheduleRequest,
    SavedLocationCreateRequest,
    SavedLocationResponse,
    SavedLocationUpdateRequest,
    TravelParseRequest,
    TravelParseResponse,
    TravelPlanCreateRequest,
    TravelPlanResponse,
    TravelPlanUpdateRequest,
    UpdatePlanRequest,
    WeeklyReviewRequest,
)
from app.schemas.common import MessageResponse
from app.services.ai_assistant_service import AIAssistantService
from app.services.ai_bootstrap_service import AIBootstrapService
from app.services.ai_lifeos_service import AILifeOSService
from app.services.travel_routing_service import TravelRoutingService

router = APIRouter(prefix="/ai", tags=["AI LifeOS"])


# --- Status, Usage, Export, Privacy ---
@router.get("/status", response_model=AIStatusResponse)
def get_ai_status(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return AILifeOSService(db).get_status(user)


@router.get("/usage", response_model=AIUsageSummaryResponse)
def get_ai_usage(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return AILifeOSService(db).get_usage_summary(user)


@router.get("/export")
def export_ai_context(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict[str, Any]:
    return AILifeOSService(db).export_context(user)


# --- Onboarding ---
@router.post("/onboarding/start", response_model=OnboardingStartResponse, dependencies=[Depends(verify_csrf)])
def start_onboarding(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return AILifeOSService(db).start_onboarding(user)


@router.post("/onboarding/message", response_model=OnboardingMessageResponse, dependencies=[Depends(verify_csrf)])
def onboarding_message(
    payload: OnboardingMessageRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return AILifeOSService(db).process_onboarding_message(
        user,
        conversation_id=payload.conversation_id,
        message=payload.message,
        skip=payload.skip,
        structured_data=payload.structured_data,
    )


@router.post("/onboarding/complete", response_model=AIProfileResponse, dependencies=[Depends(verify_csrf)])
def complete_onboarding(
    payload: OnboardingCompleteRequest = OnboardingCompleteRequest(),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return AILifeOSService(db).complete_onboarding(user, sync_existing_data=payload.sync_existing_data)


# --- Profile & Memory ---
@router.get("/profile", response_model=AIProfileResponse)
def get_ai_profile(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return AILifeOSService(db).get_profile_response(user)


@router.patch("/profile", response_model=AIProfileResponse, dependencies=[Depends(verify_csrf)])
def update_ai_profile(
    payload: AIProfileUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return AILifeOSService(db).update_profile(user, payload)


@router.get("/memories", response_model=list[AIMemoryResponse])
def list_memories(
    category: str | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return AILifeOSService(db).list_memories(user, category=category)


@router.post("/memories", response_model=AIMemoryResponse, status_code=status.HTTP_201_CREATED, dependencies=[Depends(verify_csrf)])
def create_memory(
    payload: AIMemoryCreateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return AILifeOSService(db).create_memory(user, payload)


@router.patch("/memories/{memory_id}", response_model=AIMemoryResponse, dependencies=[Depends(verify_csrf)])
def update_memory(
    memory_id: UUID,
    payload: AIMemoryUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return AILifeOSService(db).update_memory(user, memory_id, payload)


@router.delete("/memories/{memory_id}", response_model=MessageResponse, dependencies=[Depends(verify_csrf)])
def delete_memory(
    memory_id: UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    AILifeOSService(db).delete_memory(user, memory_id)
    return MessageResponse(message="Memory deleted.")


@router.post("/memories/reset", response_model=MessageResponse, dependencies=[Depends(verify_csrf)])
def reset_memories(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    res = AILifeOSService(db).reset_ai_memory(user)
    return MessageResponse(message=f"Reset AI profile and removed {res['memories_deleted']} memory item(s).")


# --- Saved Locations (Encrypted Addresses) ---
@router.get("/locations", response_model=list[SavedLocationResponse])
def list_locations(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return AILifeOSService(db).list_locations(user)


@router.post("/locations", response_model=SavedLocationResponse, status_code=status.HTTP_201_CREATED, dependencies=[Depends(verify_csrf)])
def create_location(
    payload: SavedLocationCreateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return AILifeOSService(db).create_location(user, payload)


@router.patch("/locations/{location_id}", response_model=SavedLocationResponse, dependencies=[Depends(verify_csrf)])
def update_location(
    location_id: UUID,
    payload: SavedLocationUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return AILifeOSService(db).update_location(user, location_id, payload)


@router.delete("/locations/{location_id}", response_model=MessageResponse, dependencies=[Depends(verify_csrf)])
def delete_location(
    location_id: UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    AILifeOSService(db).delete_location(user, location_id)
    return MessageResponse(message="Saved location deleted.")


# --- Conversational Assistant & Approved Actions ---
@router.post("/chat", response_model=AIChatResponse, dependencies=[Depends(verify_csrf)])
def chat(
    payload: AIChatRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return AIAssistantService(db).chat(
        user,
        message=payload.message,
        conversation_id=payload.conversation_id,
    )


@router.post("/actions/execute", response_model=ExecuteActionResponse, dependencies=[Depends(verify_csrf)])
def execute_action(
    payload: ExecuteActionRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return AIAssistantService(db).execute_action(user, payload)


@router.get("/conversations", response_model=list[AIConversationSummaryResponse])
def list_conversations(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return AIAssistantService(db).list_conversations(user)


@router.get("/conversations/{conversation_id}", response_model=AIConversationDetailResponse)
def get_conversation(
    conversation_id: UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return AIAssistantService(db).get_conversation(user, conversation_id)


@router.delete("/conversations/{conversation_id}", response_model=MessageResponse, dependencies=[Depends(verify_csrf)])
def delete_conversation(
    conversation_id: UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    AIAssistantService(db).delete_conversation(user, conversation_id)
    return MessageResponse(message="Conversation deleted.")


# --- Daily Planning & Schedule Adaptation ---
@router.post("/planner/generate", response_model=AIDailyPlanResponse, dependencies=[Depends(verify_csrf)])
def generate_plan(
    payload: GeneratePlanRequest = GeneratePlanRequest(),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    svc = AILifeOSService(db)
    svc.ensure_ai_enabled(user.id)
    plan = svc.planner.generate_plan(
        user,
        payload.plan_date,
        note=payload.note,
        morning_prompt=payload.morning_prompt,
        energy_level=payload.energy_level,
        hour_by_hour=payload.hour_by_hour,
        auto_from_history=payload.auto_from_history,
        reason=payload.morning_prompt or payload.note or "Generated daily schedule",
    )
    return svc.serialize_plan(user, plan)


@router.get("/planner/today", response_model=AIDailyPlanResponse | None)
def get_today_plan(
    auto_create: bool = Query(default=False),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    svc = AILifeOSService(db)
    tz_name = user.profile.timezone if user.profile else "UTC"
    today = user_today(tz_name)
    plan = svc.planner.get_plan_for_date(user, today)
    if plan is None and auto_create:
        svc.ensure_ai_enabled(user.id)
        plan = svc.planner.generate_plan(
            user,
            today,
            hour_by_hour=True,
            auto_from_history=True,
            reason="Auto-generated hour-by-hour day plan from user history",
            preserve_approved=True,
        )
    return svc.serialize_plan(user, plan) if plan else None


@router.get("/planner/changes", response_model=list[AIPlanChangeResponse])
def get_plan_changes(
    limit: int = Query(default=20, ge=1, le=100),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return list(
        db.execute(
            select(AIPlanChange)
            .where(AIPlanChange.user_id == user.id)
            .order_by(AIPlanChange.created_at.desc())
            .limit(limit)
        )
        .scalars()
        .all()
    )


@router.post("/planner/reschedule", response_model=AIDailyPlanResponse, dependencies=[Depends(verify_csrf)])
def reschedule_plan(
    payload: RescheduleRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    svc = AILifeOSService(db)
    svc.ensure_ai_enabled(user.id)
    reason_lower = payload.reason.lower()
    wake_delay = payload.wake_delay_minutes or 0
    if not wake_delay and "late" in reason_lower and "wake" in reason_lower:
        wake_delay = 120
    energy = payload.energy_level or ("low" if any(w in reason_lower for w in ("tired", "exhausted", "sick", "hectic")) else "normal")
    skips = list(payload.skip_keywords)
    if ("skip" in reason_lower or "not go" in reason_lower or "cancel" in reason_lower):
        for kw in ("gym", "exercise", "class", "college", "meeting"):
            if kw in reason_lower and kw not in skips:
                skips.append(kw)
    plan = svc.planner.generate_plan(
        user,
        payload.plan_date,
        note=payload.reason,
        energy_level=energy,
        wake_delay_minutes=wake_delay,
        skip_keywords=skips,
        urgent_task_title=payload.urgent_task_title,
        urgent_duration_minutes=payload.urgent_duration_minutes,
        reason=payload.reason,
    )
    return svc.serialize_plan(user, plan)


@router.post("/planner/recalculate", response_model=AIDailyPlanResponse, dependencies=[Depends(verify_csrf)])
def recalculate_plan(
    payload: GeneratePlanRequest = GeneratePlanRequest(),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    svc = AILifeOSService(db)
    svc.ensure_ai_enabled(user.id)
    plan = svc.planner.generate_plan(
        user,
        payload.plan_date,
        note=payload.note,
        energy_level=payload.energy_level,
        reason="Recalculated around latest tasks, calendar events, and travel plans",
    )
    return svc.serialize_plan(user, plan)


@router.get("/planner/{plan_date}", response_model=AIDailyPlanResponse)
def get_plan_by_date(
    plan_date: date,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    svc = AILifeOSService(db)
    plan = svc.planner.get_plan_for_date(user, plan_date)
    if plan is None:
        raise NotFoundError("No daily plan exists for this date.", code="ai_plan_not_found")
    return svc.serialize_plan(user, plan)


@router.patch("/planner/{plan_date}", response_model=AIDailyPlanResponse, dependencies=[Depends(verify_csrf)])
def update_plan_by_date(
    plan_date: date,
    payload: UpdatePlanRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return AILifeOSService(db).update_plan_blocks(user, plan_date, payload)


@router.post("/planner/{plan_date}/approve", response_model=AIDailyPlanResponse, dependencies=[Depends(verify_csrf)])
def approve_plan(
    plan_date: date,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    svc = AILifeOSService(db)
    plan = svc.planner.approve_plan(user, plan_date)
    return svc.serialize_plan(user, plan)


@router.post("/planner/{plan_date}/regenerate", response_model=AIDailyPlanResponse, dependencies=[Depends(verify_csrf)])
def regenerate_plan(
    plan_date: date,
    payload: GeneratePlanRequest = GeneratePlanRequest(),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    svc = AILifeOSService(db)
    svc.ensure_ai_enabled(user.id)
    plan = svc.planner.generate_plan(
        user,
        plan_date,
        note=payload.note,
        morning_prompt=payload.morning_prompt,
        energy_level=payload.energy_level,
        hour_by_hour=payload.hour_by_hour,
        auto_from_history=payload.auto_from_history,
        reason=payload.morning_prompt or payload.note or "User requested plan regeneration",
    )
    return svc.serialize_plan(user, plan)


# --- Briefings & Reviews ---
@router.get("/briefing/today")
def get_today_briefing(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict[str, Any]:
    return AILifeOSService(db).get_today_briefing(user)


@router.post("/reviews/daily", response_model=AIReviewResponse, status_code=status.HTTP_201_CREATED, dependencies=[Depends(verify_csrf)])
def create_daily_review(
    payload: DailyReviewRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return AILifeOSService(db).create_daily_review(user, payload)


@router.post("/reviews/weekly", response_model=AIReviewResponse, status_code=status.HTTP_201_CREATED, dependencies=[Depends(verify_csrf)])
def create_weekly_review(
    payload: WeeklyReviewRequest = WeeklyReviewRequest(),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return AILifeOSService(db).create_weekly_plan_or_review(user, payload)


@router.get("/reviews/history")
def get_reviews_history(
    review_type: str | None = None,
    limit: int = Query(default=25, ge=1, le=100),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    return AILifeOSService(db).get_reviews_history(user, review_type=review_type, limit=limit)


# --- Travel Plans ---
@router.post("/travel/parse", response_model=TravelParseResponse, dependencies=[Depends(verify_csrf)])
def parse_travel(
    payload: TravelParseRequest,
    user: User = Depends(get_current_user),
):
    tz_name = user.profile.timezone if user.profile else "UTC"
    parsed = TravelRoutingService().parse_travel_text(payload.text, user_today(tz_name))
    return TravelParseResponse(**parsed)


@router.get("/travel", response_model=list[TravelPlanResponse])
def list_travel_plans(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return AILifeOSService(db).list_travel_plans(user)


@router.post("/travel", response_model=TravelPlanResponse, status_code=status.HTTP_201_CREATED, dependencies=[Depends(verify_csrf)])
def create_travel_plan(
    payload: TravelPlanCreateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return AILifeOSService(db).create_travel_plan(user, payload)


@router.patch("/travel/{travel_id}", response_model=TravelPlanResponse, dependencies=[Depends(verify_csrf)])
def update_travel_plan(
    travel_id: UUID,
    payload: TravelPlanUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return AILifeOSService(db).update_travel_plan(user, travel_id, payload)


@router.delete("/travel/{travel_id}", response_model=MessageResponse, dependencies=[Depends(verify_csrf)])
def delete_travel_plan(
    travel_id: UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    AILifeOSService(db).delete_travel_plan(user, travel_id)
    return MessageResponse(message="Travel plan deleted.")


# --- One-Prompt Workspace Bootstrap ---
@router.post("/bootstrap/preview", response_model=BootstrapPreviewResponse, dependencies=[Depends(verify_csrf)])
def bootstrap_preview(
    payload: BootstrapPreviewRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return AIBootstrapService(db).preview(user, payload.prompt)


@router.post("/bootstrap/apply", response_model=BootstrapApplyResponse, status_code=status.HTTP_201_CREATED, dependencies=[Depends(verify_csrf)])
def bootstrap_apply(
    payload: BootstrapApplyRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return AIBootstrapService(db).apply(user, payload.blueprint)


class BootstrapRefineRequest(BaseModel):
    blueprint: dict[str, Any]
    instruction: str = Field(min_length=2, max_length=1000)


@router.post("/bootstrap/refine", response_model=BootstrapPreviewResponse, dependencies=[Depends(verify_csrf)])
def bootstrap_refine(
    payload: BootstrapRefineRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return AIBootstrapService(db).refine(user, payload.blueprint, payload.instruction)


# --- Streaming AI Chat (Server-Sent Events with live provider token streaming) ---
_ACTION_KEYWORDS = (
    "plan my",
    "schedule",
    "create ",
    "add ",
    "make ",
    "move ",
    "reschedule",
    "remind",
    "travel",
    "trip ",
    "flight",
    "train",
    "i prefer",
    "i like to",
    "work best",
    "study best",
    "complete ",
    "mark ",
    "finish ",
)


@router.post("/chat/stream", dependencies=[Depends(verify_csrf)])
def chat_stream(
    payload: AIChatRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    svc = AIAssistantService(db)
    svc.lifeos.ensure_ai_enabled(user.id)
    low = payload.message.lower()
    use_live_stream = svc.ai.is_configured and not any(k in low for k in _ACTION_KEYWORDS)

    if use_live_stream:
        svc.ai.check_rate_limit(user.id)
        if payload.conversation_id:
            conv = svc.get_conversation(user, payload.conversation_id)
        else:
            conv = AIConversation(
                user_id=user.id,
                title=sanitize_for_prompt(payload.message, 60) or "LifeOS chat",
                purpose="assistant",
            )
            db.add(conv)
            db.flush()
        prior_history = svc._build_history_messages(conv, exclude_last=False)
        db.add(
            AIMessage(
                conversation_id=conv.id,
                user_id=user.id,
                role="user",
                content=payload.message.strip(),
            )
        )
        db.flush()
        sys_prompt, snapshot = svc._build_assistant_context(user)
        llm_msgs = [
            {"role": "user", "content": wrap_untrusted_data("user_context", json.dumps(snapshot), max_len=8000)},
            *prior_history,
            {"role": "user", "content": wrap_untrusted_data("user_message", payload.message, max_len=4000)},
        ]
        conv_id = conv.id

        def _live_event_gen():
            chunks: list[str] = []
            for delta in svc.ai.stream_text(
                user_id=user.id,
                feature="chat_stream",
                system_prompt=sys_prompt,
                messages=llm_msgs,
                max_tokens=1600,
            ):
                chunks.append(delta)
                yield f"data: {json.dumps({'type': 'delta', 'text': delta})}\n\n"
            reply_text = "".join(chunks).strip()
            ai_mode = "hybrid_llm"
            tool_trace: list[dict[str, Any]] = []
            proposed_actions = []
            if not reply_text:
                reply_text, tool_trace, proposed_actions = svc._handle_deterministic_chat(user, payload.message)
                ai_mode = "deterministic"
                yield f"data: {json.dumps({'type': 'delta', 'text': reply_text})}\n\n"
            db.add(
                AIMessage(
                    conversation_id=conv_id,
                    user_id=user.id,
                    role="assistant",
                    content=reply_text,
                    metadata_json={
                        "ai_mode": ai_mode,
                        "tool_trace": tool_trace,
                        "proposed_actions": [a.model_dump() for a in proposed_actions],
                    },
                )
            )
            conv_row = svc.get_conversation(user, conv_id)
            conv_row.updated_at = datetime.now(UTC)
            db.commit()
            db.expire_all()
            conv_final = svc.get_conversation(user, conv_id)
            final_payload = {
                "type": "done",
                "conversation_id": str(conv_final.id),
                "ai_mode": ai_mode,
                "tool_trace": tool_trace,
                "proposed_actions": [a.model_dump() for a in proposed_actions],
                "messages": [
                    {
                        "id": str(m.id),
                        "conversation_id": str(m.conversation_id),
                        "role": m.role,
                        "content": m.content,
                        "metadata_json": m.metadata_json,
                        "created_at": m.created_at.isoformat(),
                    }
                    for m in conv_final.messages
                ],
            }
            yield f"data: {json.dumps(final_payload)}\n\n"

        return StreamingResponse(
            _live_event_gen(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    res = svc.chat(
        user,
        message=payload.message,
        conversation_id=payload.conversation_id,
    )

    def _event_gen():
        text = res["reply"] or ""
        chunk_size = 24
        for idx in range(0, len(text), chunk_size):
            delta = text[idx : idx + chunk_size]
            yield f"data: {json.dumps({'type': 'delta', 'text': delta})}\n\n"
        final_payload = {
            "type": "done",
            "conversation_id": str(res["conversation_id"]),
            "ai_mode": res["ai_mode"],
            "tool_trace": res["tool_trace"],
            "proposed_actions": [a.model_dump() for a in res["proposed_actions"]],
            "messages": [
                {
                    "id": str(m.id),
                    "conversation_id": str(m.conversation_id),
                    "role": m.role,
                    "content": m.content,
                    "metadata_json": m.metadata_json,
                    "created_at": m.created_at.isoformat(),
                }
                for m in res["messages"]
            ],
        }
        yield f"data: {json.dumps(final_payload)}\n\n"

    return StreamingResponse(
        _event_gen(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


# --- Mirror Approved AI Daily Plan Blocks to Calendar ---
@router.post("/planner/{plan_date}/push-to-calendar", response_model=MessageResponse, dependencies=[Depends(verify_csrf)])
def push_plan_to_calendar(
    plan_date: date,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    from app.models.calendar import CalendarEvent

    svc = AILifeOSService(db)
    plan = svc.planner.get_plan_for_date(user, plan_date)
    if plan is None:
        raise NotFoundError("No daily plan exists for this date.", code="ai_plan_not_found")

    pushed = 0
    for b in plan.blocks:
        if b.event_id is not None or b.activity_type in ("break", "meal"):
            continue
        ext_id = str(b.id)
        existing = db.execute(
            select(CalendarEvent).where(
                CalendarEvent.user_id == user.id,
                CalendarEvent.external_source == "ai_plan",
                CalendarEvent.external_id == ext_id,
            )
        ).scalar_one_or_none()
        color = "violet" if b.activity_type == "deep_work" else ("cyan" if b.activity_type == "travel" else ("emerald" if b.activity_type == "habit" else "blue"))
        if existing:
            existing.title = b.title
            existing.start_at = b.start_time
            existing.end_at = b.end_time
        else:
            db.add(
                CalendarEvent(
                    user_id=user.id,
                    title=b.title,
                    description=b.description,
                    event_type="focus" if b.activity_type == "deep_work" else "event",
                    color=color,
                    timezone=plan.timezone,
                    start_at=b.start_time,
                    end_at=b.end_time,
                    task_id=b.task_id,
                    goal_id=b.goal_id,
                    external_source="ai_plan",
                    external_id=ext_id,
                )
            )
            pushed += 1
    db.commit()
    return MessageResponse(message=f"Mirrored {pushed} block(s) to your Calendar.")
