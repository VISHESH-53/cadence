"""Tracker, category, tag, and progress entry schemas."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

ColorToken = Literal["slate", "blue", "emerald", "amber", "rose", "violet", "cyan", "orange"]
TrackerStatusLiteral = Literal["not_started", "in_progress", "paused", "completed", "archived"]
TrackerPriorityLiteral = Literal["low", "medium", "high", "urgent"]
MetricUnitLiteral = Literal["percent", "count", "hours", "boolean", "custom"]


class CategoryCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=64)
    color: ColorToken = "slate"
    description: str | None = Field(default=None, max_length=240)
    sort_order: int = Field(default=0, ge=0, le=9999)

    @field_validator("name")
    @classmethod
    def clean_name(cls, v: str) -> str:
        cleaned = " ".join(v.strip().split())
        if not cleaned:
            raise ValueError("Category name cannot be empty.")
        return cleaned


class CategoryUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=64)
    color: ColorToken | None = None
    description: str | None = Field(default=None, max_length=240)
    sort_order: int | None = Field(default=None, ge=0, le=9999)

    @field_validator("name")
    @classmethod
    def clean_name(cls, v: str | None) -> str | None:
        if v is None:
            return None
        cleaned = " ".join(v.strip().split())
        if not cleaned:
            raise ValueError("Category name cannot be empty.")
        return cleaned


class CategoryResponse(BaseModel):
    id: UUID
    name: str
    slug: str
    color: str
    description: str | None = None
    sort_order: int
    is_default: bool
    tracker_count: int = 0
    created_at: datetime
    updated_at: datetime


class TagCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=40)
    color: ColorToken = "slate"

    @field_validator("name")
    @classmethod
    def clean_name(cls, v: str) -> str:
        cleaned = " ".join(v.strip().lower().split())
        if not cleaned:
            raise ValueError("Tag name cannot be empty.")
        return cleaned


class TagUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=40)
    color: ColorToken | None = None

    @field_validator("name")
    @classmethod
    def clean_name(cls, v: str | None) -> str | None:
        if v is None:
            return None
        cleaned = " ".join(v.strip().lower().split())
        if not cleaned:
            raise ValueError("Tag name cannot be empty.")
        return cleaned


class TagResponse(BaseModel):
    id: UUID
    name: str
    color: str
    tracker_count: int = 0
    created_at: datetime


class TagBrief(BaseModel):
    id: UUID
    name: str
    color: str


class CategoryBrief(BaseModel):
    id: UUID
    name: str
    slug: str
    color: str


class TrackerCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    description: str | None = Field(default=None, max_length=4000)
    category_id: UUID | None = None
    tag_ids: list[UUID] = Field(default_factory=list, max_length=20)
    status: TrackerStatusLiteral = "not_started"
    priority: TrackerPriorityLiteral = "medium"
    metric_unit: MetricUnitLiteral = "percent"
    custom_unit_label: str | None = Field(default=None, max_length=32)
    target_value: Decimal = Field(default=Decimal("100"), gt=0, max_digits=12, decimal_places=2)
    current_value: Decimal = Field(default=Decimal("0"), ge=0, max_digits=12, decimal_places=2)
    start_date: date | None = None
    due_date: datetime | None = None

    @field_validator("title")
    @classmethod
    def clean_title(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Tracker title cannot be empty.")
        return cleaned


class TrackerUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=160)
    description: str | None = Field(default=None, max_length=4000)
    category_id: UUID | None = None
    clear_category: bool = False
    tag_ids: list[UUID] | None = Field(default=None, max_length=20)
    status: TrackerStatusLiteral | None = None
    priority: TrackerPriorityLiteral | None = None
    metric_unit: MetricUnitLiteral | None = None
    custom_unit_label: str | None = Field(default=None, max_length=32)
    target_value: Decimal | None = Field(default=None, gt=0, max_digits=12, decimal_places=2)
    start_date: date | None = None
    due_date: datetime | None = None
    clear_due_date: bool = False

    @field_validator("title")
    @classmethod
    def clean_title(cls, v: str | None) -> str | None:
        if v is None:
            return None
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Tracker title cannot be empty.")
        return cleaned


class TrackerResponse(BaseModel):
    id: UUID
    title: str
    description: str | None = None
    status: TrackerStatusLiteral
    priority: TrackerPriorityLiteral
    metric_unit: MetricUnitLiteral
    custom_unit_label: str | None = None
    target_value: float
    current_value: float
    progress_pct: float
    is_overdue: bool
    start_date: date | None = None
    due_date: datetime | None = None
    completed_at: datetime | None = None
    is_archived: bool
    archived_at: datetime | None = None
    category: CategoryBrief | None = None
    tags: list[TagBrief] = Field(default_factory=list)
    progress_entry_count: int = 0
    created_at: datetime
    updated_at: datetime


class ProgressCreateRequest(BaseModel):
    mode: Literal["set", "increment"] = "increment"
    value: Decimal = Field(max_digits=12, decimal_places=2)
    note: str | None = Field(default=None, max_length=2000)
    entry_date: date | None = None


class ProgressEntryResponse(BaseModel):
    id: UUID
    tracker_id: UUID
    delta_value: float
    recorded_value: float
    progress_pct: float
    note: str | None = None
    entry_date: date
    logged_at: datetime
    created_at: datetime


class ProgressSummaryBucket(BaseModel):
    period: str
    entries_count: int
    total_delta: float
    ending_pct: float


class ProgressHistoryResponse(BaseModel):
    items: list[ProgressEntryResponse]
    total: int
    page: int
    page_size: int
    total_pages: int
    weekly_summary: list[ProgressSummaryBucket]
    monthly_summary: list[ProgressSummaryBucket]
