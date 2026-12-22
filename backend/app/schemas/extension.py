"""Pydantic schemas for Chrome extension tokens, screen time sync, and automation rules."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field

ScreenTimeCategory = Literal["productive", "neutral", "distracting"]
TriggerType = Literal["leetcode_accepted", "video_completed", "domain_minutes"]
TargetType = Literal["habit", "task", "tracker"]


class ExtensionTokenCreateRequest(BaseModel):
    label: str = Field(default="Chrome Extension", min_length=1, max_length=80)


class ExtensionTokenResponse(BaseModel):
    id: UUID
    label: str
    token_prefix: str
    last_used_at: datetime | None
    revoked_at: datetime | None
    created_at: datetime


class ExtensionTokenCreatedResponse(ExtensionTokenResponse):
    raw_token: str


class HeartbeatDomainDelta(BaseModel):
    domain: str = Field(min_length=1, max_length=160)
    seconds: int = Field(ge=1, le=300)
    category: ScreenTimeCategory | None = None


class ExtensionHeartbeatRequest(BaseModel):
    entries: list[HeartbeatDomainDelta] = Field(min_length=1, max_length=50)
    entry_date: date | None = None


class ExtensionEventRequest(BaseModel):
    trigger_type: Literal["leetcode_accepted", "video_completed"]
    external_ref: str = Field(min_length=1, max_length=180)
    title: str = Field(min_length=1, max_length=200)
    domain: str | None = Field(default=None, max_length=160)
    channel: str | None = Field(default=None, max_length=160)
    duration_watched_seconds: int = Field(default=0, ge=0, le=86400)
    completion_pct: float = Field(default=0, ge=0, le=100)
    metadata: dict[str, Any] = Field(default_factory=dict)


class AutomationRuleCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    trigger_type: TriggerType
    domain_filter: str | None = Field(default=None, max_length=160)
    keyword_filter: str | None = Field(default=None, max_length=300)
    threshold_minutes: int = Field(default=0, ge=0, le=1440)
    target_type: TargetType
    target_id: UUID
    increment_value: Decimal = Field(default=Decimal("1.00"), gt=0, le=10000, max_digits=10, decimal_places=2)
    auto_apply: bool = True
    enabled: bool = True


class AutomationRuleUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    domain_filter: str | None = Field(default=None, max_length=160)
    keyword_filter: str | None = Field(default=None, max_length=300)
    threshold_minutes: int | None = Field(default=None, ge=0, le=1440)
    increment_value: Decimal | None = Field(default=None, gt=0, le=10000, max_digits=10, decimal_places=2)
    auto_apply: bool | None = None
    enabled: bool | None = None


class AutomationRuleResponse(BaseModel):
    id: UUID
    name: str
    trigger_type: TriggerType
    domain_filter: str | None
    keyword_filter: str | None
    threshold_minutes: int
    target_type: TargetType
    target_id: UUID
    target_label: str | None = None
    increment_value: float
    auto_apply: bool
    enabled: bool
    created_at: datetime
    updated_at: datetime


class AutomationEventResponse(BaseModel):
    id: UUID
    rule_id: UUID | None
    trigger_type: str
    external_ref: str
    event_date: date
    title: str
    status: str
    applied_entity_type: str | None
    applied_entity_id: UUID | None
    metadata_json: dict[str, Any]
    created_at: datetime


class DomainBreakdownItem(BaseModel):
    domain: str
    category: ScreenTimeCategory
    seconds_active: int
    minutes_active: float
    share_pct: float = 0.0


class ScreenTimeWeekDayPoint(BaseModel):
    date: date
    weekday_short: str
    day_num: int
    total_seconds: int
    total_minutes: float
    productive_minutes: float
    neutral_minutes: float
    distracting_minutes: float


class ScreenTimeDailyViewResponse(BaseModel):
    date: date
    today: date
    total_seconds: int
    productive_seconds: int
    neutral_seconds: int
    distracting_seconds: int
    focus_ratio_pct: float
    prev_day_total_seconds: int
    domains: list[DomainBreakdownItem]
    week_strip: list[ScreenTimeWeekDayPoint]
    events: list[AutomationEventResponse]


class DomainCategoryUpdateRequest(BaseModel):
    domain: str = Field(min_length=1, max_length=160)
    category: ScreenTimeCategory


class ScreenTimeDailyPoint(BaseModel):
    date: date
    label: str
    productive_minutes: float
    neutral_minutes: float
    distracting_minutes: float
    total_minutes: float


class ScreenTimeSummaryResponse(BaseModel):
    days: int
    total_seconds: int
    productive_seconds: int
    neutral_seconds: int
    distracting_seconds: int
    focus_ratio_pct: float
    top_domains: list[DomainBreakdownItem]
    daily_series: list[ScreenTimeDailyPoint]
    recent_events: list[AutomationEventResponse]


class ExtensionSyncStatusResponse(BaseModel):
    connected: bool
    user_name: str
    timezone: str
    active_rules: int
    today_seconds: int
    today_productive_seconds: int
    today_top_domains: list[DomainBreakdownItem]


class ExtensionSyncResultResponse(BaseModel):
    recorded_domains: int = 0
    matched_rules: int = 0
    applied: int = 0
    pending: int = 0
    skipped_duplicates: int = 0
    events: list[AutomationEventResponse] = Field(default_factory=list)
