"""Pydantic schemas for AI LifeOS endpoints."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

MemoryCategory = Literal[
    "personal_profile",
    "long_term_goal",
    "short_term_goal",
    "daily_routine",
    "weekly_schedule",
    "productivity_preference",
    "commitment",
    "travel_preference",
    "work_study_preference",
    "ongoing_project",
    "planning_history",
    "learned_preference",
]

MemorySource = Literal[
    "onboarding",
    "user_explicit",
    "chat_inferred",
    "evening_review",
    "manual",
    "app_sync",
]

LocationType = Literal["home", "college", "office", "gym", "frequent", "other"]
TransportMode = Literal["drive", "transit", "train", "flight", "walk", "bike", "other"]
TravelStatus = Literal["planned", "active", "completed", "cancelled"]
BlockActivityType = Literal[
    "routine",
    "meal",
    "fixed_event",
    "travel",
    "task",
    "deep_work",
    "habit",
    "goal",
    "break",
    "buffer",
    "review",
    "free",
]
BlockStatus = Literal["planned", "completed", "skipped", "moved"]
PriorityLevel = Literal["low", "medium", "high", "urgent"]
ReviewType = Literal["daily_briefing", "evening_review", "weekly_plan", "weekly_review"]


class AIStatusResponse(BaseModel):
    ai_enabled: bool
    ai_configured: bool
    provider: str
    model: str
    fallback_model: str | None = None
    mode: Literal["hybrid_llm", "deterministic"]
    routing_configured: bool
    onboarding_completed: bool


class AIUsageSummaryResponse(BaseModel):
    total_calls: int
    total_prompt_tokens: int
    total_completion_tokens: int
    total_estimated_cost_usd: float
    recent_logs: list[dict[str, Any]]


class AIMemoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    category: MemoryCategory
    memory_key: str
    memory_value: str
    confidence: float
    source: MemorySource
    is_user_confirmed: bool
    created_at: datetime
    updated_at: datetime


class AIMemoryCreateRequest(BaseModel):
    category: MemoryCategory
    memory_key: str = Field(min_length=1, max_length=120)
    memory_value: str = Field(min_length=1, max_length=2000)
    is_user_confirmed: bool = True
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)


class AIMemoryUpdateRequest(BaseModel):
    memory_value: str | None = Field(default=None, min_length=1, max_length=2000)
    category: MemoryCategory | None = None
    is_user_confirmed: bool | None = None
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)


class SavedLocationCreateRequest(BaseModel):
    label: str = Field(min_length=1, max_length=80)
    location_type: LocationType = "other"
    city: str | None = Field(default=None, max_length=100)
    location_reference: str | None = Field(default=None, max_length=200)
    address: str | None = Field(default=None, max_length=400)
    default_commute_minutes: int | None = Field(default=None, ge=0, le=600)
    preferred_mode: TransportMode | None = None


class SavedLocationUpdateRequest(BaseModel):
    label: str | None = Field(default=None, min_length=1, max_length=80)
    location_type: LocationType | None = None
    city: str | None = Field(default=None, max_length=100)
    location_reference: str | None = Field(default=None, max_length=200)
    address: str | None = Field(default=None, max_length=400)
    clear_address: bool = False
    default_commute_minutes: int | None = Field(default=None, ge=0, le=600)
    preferred_mode: TransportMode | None = None


class SavedLocationResponse(BaseModel):
    id: UUID
    label: str
    location_type: LocationType
    city: str | None
    location_reference: str | None
    address: str | None  # decrypted strictly for authenticated owner
    has_encrypted_address: bool
    default_commute_minutes: int | None
    preferred_mode: str | None
    created_at: datetime
    updated_at: datetime


class AIProfileResponse(BaseModel):
    id: UUID
    ai_enabled: bool
    onboarding_completed: bool
    onboarding_step: int
    profile_summary: str | None
    personal_profile: dict[str, Any]
    routine: dict[str, Any]
    planning_preferences: dict[str, Any]
    travel_preferences: dict[str, Any]
    responsibilities: dict[str, Any]
    auto_morning_briefing: bool
    morning_briefing_time: str
    auto_evening_review: bool
    evening_review_time: str
    auto_weekly_plan: bool
    weekly_plan_day: int
    memories: list[AIMemoryResponse]
    saved_locations: list[SavedLocationResponse]
    status: AIStatusResponse
    updated_at: datetime


class AIProfileUpdateRequest(BaseModel):
    ai_enabled: bool | None = None
    profile_summary: str | None = Field(default=None, max_length=2000)
    personal_profile: dict[str, Any] | None = None
    routine: dict[str, Any] | None = None
    planning_preferences: dict[str, Any] | None = None
    travel_preferences: dict[str, Any] | None = None
    responsibilities: dict[str, Any] | None = None
    auto_morning_briefing: bool | None = None
    morning_briefing_time: str | None = Field(default=None, pattern=r"^\d{2}:\d{2}$")
    auto_evening_review: bool | None = None
    evening_review_time: str | None = Field(default=None, pattern=r"^\d{2}:\d{2}$")
    auto_weekly_plan: bool | None = None
    weekly_plan_day: int | None = Field(default=None, ge=0, le=6)


class OnboardingStartResponse(BaseModel):
    conversation_id: UUID
    step: int
    total_steps: int
    step_key: str
    question: str
    optional: bool
    messages: list[AIMessageResponse]
    extracted_summary: dict[str, Any]
    ai_mode: Literal["hybrid_llm", "deterministic"]


class OnboardingMessageRequest(BaseModel):
    conversation_id: UUID
    message: str = Field(default="", max_length=2000)
    skip: bool = False
    structured_data: dict[str, Any] | None = None


class OnboardingMessageResponse(BaseModel):
    conversation_id: UUID
    step: int
    total_steps: int
    step_key: str
    done: bool
    optional: bool
    reply: str
    saved_memories: list[AIMemoryResponse]
    profile_snapshot: dict[str, Any]
    ai_mode: Literal["hybrid_llm", "deterministic"]


class OnboardingCompleteRequest(BaseModel):
    sync_existing_data: bool = True


class AIMessageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    conversation_id: UUID
    role: Literal["user", "assistant", "system", "tool"]
    content: str
    metadata_json: dict[str, Any] | None
    created_at: datetime


class AIConversationSummaryResponse(BaseModel):
    id: UUID
    title: str
    purpose: str
    message_count: int
    created_at: datetime
    updated_at: datetime


class AIConversationDetailResponse(BaseModel):
    id: UUID
    title: str
    purpose: str
    messages: list[AIMessageResponse]
    created_at: datetime
    updated_at: datetime


class ProposedAction(BaseModel):
    action_id: str
    action_type: Literal[
        "create_task",
        "create_event",
        "create_habit",
        "create_goal",
        "complete_task",
        "move_task",
        "save_memory",
        "create_travel",
        "apply_plan",
    ]
    label: str
    description: str
    payload: dict[str, Any]


class AIChatRequest(BaseModel):
    conversation_id: UUID | None = None
    message: str = Field(min_length=1, max_length=4000)


class AIChatResponse(BaseModel):
    conversation_id: UUID
    reply: str
    ai_mode: Literal["hybrid_llm", "deterministic"]
    tool_trace: list[dict[str, Any]]
    proposed_actions: list[ProposedAction]
    suggested_prompts: list[str]
    messages: list[AIMessageResponse]


class ExecuteActionRequest(BaseModel):
    action_type: Literal[
        "create_task",
        "create_event",
        "create_habit",
        "create_goal",
        "complete_task",
        "move_task",
        "save_memory",
        "create_travel",
        "apply_plan",
    ]
    payload: dict[str, Any]


class ExecuteActionResponse(BaseModel):
    success: bool
    message: str
    entity_type: str | None = None
    entity_id: str | None = None


class TravelPlanCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    origin: str | None = Field(default=None, max_length=200)
    destination: str = Field(min_length=1, max_length=200)
    departure_time: datetime
    arrival_time: datetime | None = None
    return_time: datetime | None = None
    transport_mode: TransportMode = "other"
    duration_minutes: int | None = Field(default=None, ge=1, le=10080)
    notes: str | None = Field(default=None, max_length=1000)
    create_calendar_event: bool = True


class TravelPlanUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=160)
    origin: str | None = Field(default=None, max_length=200)
    destination: str | None = Field(default=None, max_length=200)
    departure_time: datetime | None = None
    arrival_time: datetime | None = None
    return_time: datetime | None = None
    transport_mode: TransportMode | None = None
    duration_minutes: int | None = Field(default=None, ge=1, le=10080)
    travel_status: TravelStatus | None = None
    notes: str | None = Field(default=None, max_length=1000)


class TravelPlanResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    origin: str | None
    destination: str
    departure_time: datetime
    arrival_time: datetime | None
    return_time: datetime | None
    transport_mode: TransportMode
    duration_minutes: int | None
    duration_source: Literal["google_maps", "user_provided", "estimate_unknown"]
    travel_status: TravelStatus
    notes: str | None
    linked_event_id: UUID | None
    conflicts: list[dict[str, Any]] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class TravelParseRequest(BaseModel):
    text: str = Field(min_length=1, max_length=1000)


class TravelParseResponse(BaseModel):
    destination: str | None
    origin: str | None
    travel_date: date | None
    departure_hint: str | None
    transport_mode: TransportMode
    missing_fields: list[str]
    follow_up_question: str | None
    routing_configured: bool
    route_duration_minutes: int | None = None
    duration_source: Literal["google_maps", "user_provided", "estimate_unknown"] = "estimate_unknown"


class AIScheduleBlockResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    daily_plan_id: UUID
    task_id: UUID | None
    event_id: UUID | None
    habit_id: UUID | None
    goal_id: UUID | None
    travel_plan_id: UUID | None
    title: str
    description: str | None
    start_time: datetime
    end_time: datetime
    activity_type: BlockActivityType
    priority: PriorityLevel
    status: BlockStatus
    is_locked: bool
    sort_order: int


class AIDailyPlanResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    plan_date: date
    timezone: str
    status: Literal["draft", "proposed", "approved", "superseded"]
    generated_by: Literal["hybrid_llm", "deterministic"]
    plan_summary: str | None
    briefing_text: str | None
    validation_warnings: list[dict[str, Any]]
    context_snapshot: dict[str, Any]
    blocks: list[AIScheduleBlockResponse]
    latest_diff: dict[str, Any] | None = None
    generated_at: datetime
    approved_at: datetime | None
    updated_at: datetime


class GeneratePlanRequest(BaseModel):
    plan_date: date | None = None
    note: str | None = Field(default=None, max_length=1000)
    morning_prompt: str | None = Field(default=None, max_length=4000)
    energy_level: Literal["low", "normal", "high"] = "normal"
    hour_by_hour: bool = True
    auto_from_history: bool = True


class BlockUpdateItem(BaseModel):
    id: UUID | None = None
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    start_time: datetime | None = None
    end_time: datetime | None = None
    activity_type: BlockActivityType | None = None
    priority: PriorityLevel | None = None
    status: BlockStatus | None = None
    is_locked: bool | None = None
    delete: bool = False


class UpdatePlanRequest(BaseModel):
    plan_summary: str | None = Field(default=None, max_length=1000)
    blocks: list[BlockUpdateItem] = Field(default_factory=list)


class RescheduleRequest(BaseModel):
    plan_date: date | None = None
    reason: str = Field(min_length=2, max_length=1000)
    wake_delay_minutes: int | None = Field(default=None, ge=-240, le=480)
    energy_level: Literal["low", "normal", "high"] | None = None
    skip_keywords: list[str] = Field(default_factory=list)
    urgent_task_title: str | None = Field(default=None, max_length=200)
    urgent_duration_minutes: int | None = Field(default=None, ge=15, le=480)


class DailyReviewRequest(BaseModel):
    review_date: date | None = None
    accomplished: str = Field(default="", max_length=2000)
    not_completed: str = Field(default="", max_length=2000)
    interruptions: str = Field(default="", max_length=1000)
    energy_rating: int = Field(default=3, ge=1, le=5)
    tomorrow_adjustment: str = Field(default="", max_length=1000)


class WeeklyReviewRequest(BaseModel):
    week_start: date | None = None
    mode: Literal["plan", "review"] = "plan"


class AIReviewResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    review_type: ReviewType
    period_start: date
    period_end: date
    summary_text: str
    payload_json: dict[str, Any]
    ai_mode: Literal["hybrid_llm", "deterministic"]
    created_at: datetime


class AIPlanChangeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    original_plan_id: UUID | None
    revised_plan_id: UUID | None
    reason: str
    change_summary_json: dict[str, Any]
    approved_at: datetime | None
    created_at: datetime


class BootstrapPreviewRequest(BaseModel):
    prompt: str = Field(min_length=5, max_length=100_000)


class BootstrapPreviewResponse(BaseModel):
    ai_mode: Literal["hybrid_llm", "deterministic"]
    provider: str
    blueprint: dict[str, Any]


class BootstrapApplyRequest(BaseModel):
    blueprint: dict[str, Any]


class BootstrapApplyResponse(BaseModel):
    created: dict[str, int]
    daily_plan_id: str | None = None
    message: str
