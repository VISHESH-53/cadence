"""Tracker, category, tag, and immutable historical progress entry service."""

from __future__ import annotations

import math
import re
from collections import defaultdict
from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal
from uuid import UUID

from sqlalchemy.orm import Session

from app.core.exceptions import BadRequestError, ConflictError, NotFoundError
from app.core.redis_client import get_cache
from app.models.tracker import (
    ProgressEntry,
    Tracker,
    TrackerCategory,
    TrackerTag,
    TrackerTagRelation,
)
from app.models.user import User
from app.repositories.tracker_repository import TrackerRepository
from app.schemas.common import PaginatedResponse, PaginationMeta
from app.schemas.tracker import (
    CategoryBrief,
    CategoryCreateRequest,
    CategoryResponse,
    CategoryUpdateRequest,
    ProgressCreateRequest,
    ProgressEntryResponse,
    ProgressHistoryResponse,
    ProgressSummaryBucket,
    TagBrief,
    TagCreateRequest,
    TagResponse,
    TagUpdateRequest,
    TrackerCreateRequest,
    TrackerResponse,
    TrackerUpdateRequest,
)
from app.services.engagement_service import EngagementService


def _utcnow() -> datetime:
    return datetime.now(UTC)


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug[:80] or "category"


def _compute_pct(current_value: Decimal, target_value: Decimal) -> Decimal:
    if target_value <= 0:
        return Decimal("0.00")
    pct = (current_value / target_value) * Decimal("100")
    if pct < 0:
        pct = Decimal("0.00")
    if pct > 100:
        pct = Decimal("100.00")
    return pct.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def serialize_tracker(tracker: Tracker, *, progress_entry_count: int = 0) -> TrackerResponse:
    now = _utcnow()
    is_overdue = bool(
        tracker.due_date is not None
        and tracker.due_date < now
        and tracker.status != "completed"
        and not tracker.is_archived
    )
    return TrackerResponse(
        id=tracker.id,
        title=tracker.title,
        description=tracker.description,
        status=tracker.status,  # type: ignore[arg-type]
        priority=tracker.priority,  # type: ignore[arg-type]
        metric_unit=tracker.metric_unit,  # type: ignore[arg-type]
        custom_unit_label=tracker.custom_unit_label,
        target_value=float(tracker.target_value),
        current_value=float(tracker.current_value),
        progress_pct=float(tracker.progress_pct),
        is_overdue=is_overdue,
        start_date=tracker.start_date,
        due_date=tracker.due_date,
        completed_at=tracker.completed_at,
        is_archived=tracker.is_archived,
        archived_at=tracker.archived_at,
        category=(
            CategoryBrief(
                id=tracker.category.id,
                name=tracker.category.name,
                slug=tracker.category.slug,
                color=tracker.category.color,
            )
            if tracker.category
            else None
        ),
        tags=[
            TagBrief(id=link.tag.id, name=link.tag.name, color=link.tag.color)
            for link in tracker.tag_links
            if link.tag is not None
        ],
        progress_entry_count=progress_entry_count,
        created_at=tracker.created_at,
        updated_at=tracker.updated_at,
    )


class TrackerService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = TrackerRepository(db)
        self.engagement = EngagementService(db)

    @staticmethod
    def invalidate_analytics_cache(user_id: UUID) -> None:
        get_cache().delete_prefix(f"cadence:analytics:{user_id}:")

    # --- Categories ---
    def list_categories(self, user_id: UUID) -> list[CategoryResponse]:
        rows = self.repo.list_categories(user_id)
        return [
            CategoryResponse(
                id=cat.id,
                name=cat.name,
                slug=cat.slug,
                color=cat.color,
                description=cat.description,
                sort_order=cat.sort_order,
                is_default=cat.is_default,
                tracker_count=cnt,
                created_at=cat.created_at,
                updated_at=cat.updated_at,
            )
            for cat, cnt in rows
        ]

    def create_category(self, user_id: UUID, payload: CategoryCreateRequest) -> CategoryResponse:
        slug = _slugify(payload.name)
        if self.repo.get_category_by_slug(user_id, slug):
            raise ConflictError(f"Category '{payload.name}' already exists.")
        cat = TrackerCategory(
            user_id=user_id,
            name=payload.name,
            slug=slug,
            color=payload.color,
            description=payload.description.strip() if payload.description else None,
            sort_order=payload.sort_order,
            is_default=False,
        )
        self.db.add(cat)
        self.db.commit()
        self.db.refresh(cat)
        self.invalidate_analytics_cache(user_id)
        return CategoryResponse(
            id=cat.id,
            name=cat.name,
            slug=cat.slug,
            color=cat.color,
            description=cat.description,
            sort_order=cat.sort_order,
            is_default=cat.is_default,
            tracker_count=0,
            created_at=cat.created_at,
            updated_at=cat.updated_at,
        )

    def update_category(
        self, user_id: UUID, category_id: UUID, payload: CategoryUpdateRequest
    ) -> CategoryResponse:
        cat = self.repo.get_category(user_id, category_id)
        if cat is None:
            raise NotFoundError("Category not found.")
        if payload.name is not None:
            new_slug = _slugify(payload.name)
            existing = self.repo.get_category_by_slug(user_id, new_slug)
            if existing is not None and existing.id != cat.id:
                raise ConflictError(f"Category '{payload.name}' already exists.")
            cat.name = payload.name
            cat.slug = new_slug
        if payload.color is not None:
            cat.color = payload.color
        if payload.description is not None:
            cat.description = payload.description.strip() or None
        if payload.sort_order is not None:
            cat.sort_order = payload.sort_order
        self.db.commit()
        self.db.refresh(cat)
        self.invalidate_analytics_cache(user_id)
        counts = {c.id: cnt for c, cnt in self.repo.list_categories(user_id)}
        return CategoryResponse(
            id=cat.id,
            name=cat.name,
            slug=cat.slug,
            color=cat.color,
            description=cat.description,
            sort_order=cat.sort_order,
            is_default=cat.is_default,
            tracker_count=counts.get(cat.id, 0),
            created_at=cat.created_at,
            updated_at=cat.updated_at,
        )

    def delete_category(self, user_id: UUID, category_id: UUID) -> None:
        cat = self.repo.get_category(user_id, category_id)
        if cat is None:
            raise NotFoundError("Category not found.")
        self.db.delete(cat)
        self.db.commit()
        self.invalidate_analytics_cache(user_id)

    # --- Tags ---
    def list_tags(self, user_id: UUID) -> list[TagResponse]:
        return [
            TagResponse(
                id=tag.id,
                name=tag.name,
                color=tag.color,
                tracker_count=cnt,
                created_at=tag.created_at,
            )
            for tag, cnt in self.repo.list_tags(user_id)
        ]

    def create_tag(self, user_id: UUID, payload: TagCreateRequest) -> TagResponse:
        if self.repo.get_tag_by_name(user_id, payload.name):
            raise ConflictError(f"Tag '{payload.name}' already exists.")
        tag = TrackerTag(user_id=user_id, name=payload.name, color=payload.color)
        self.db.add(tag)
        self.db.commit()
        self.db.refresh(tag)
        return TagResponse(
            id=tag.id, name=tag.name, color=tag.color, tracker_count=0, created_at=tag.created_at
        )

    def update_tag(self, user_id: UUID, tag_id: UUID, payload: TagUpdateRequest) -> TagResponse:
        tag = self.repo.get_tag(user_id, tag_id)
        if tag is None:
            raise NotFoundError("Tag not found.")
        if payload.name is not None:
            existing = self.repo.get_tag_by_name(user_id, payload.name)
            if existing is not None and existing.id != tag.id:
                raise ConflictError(f"Tag '{payload.name}' already exists.")
            tag.name = payload.name
        if payload.color is not None:
            tag.color = payload.color
        self.db.commit()
        self.db.refresh(tag)
        counts = {t.id: cnt for t, cnt in self.repo.list_tags(user_id)}
        return TagResponse(
            id=tag.id,
            name=tag.name,
            color=tag.color,
            tracker_count=counts.get(tag.id, 0),
            created_at=tag.created_at,
        )

    def delete_tag(self, user_id: UUID, tag_id: UUID) -> None:
        tag = self.repo.get_tag(user_id, tag_id)
        if tag is None:
            raise NotFoundError("Tag not found.")
        self.db.delete(tag)
        self.db.commit()

    # --- Helpers ---
    def _validate_category(self, user_id: UUID, category_id: UUID | None) -> TrackerCategory | None:
        if category_id is None:
            return None
        cat = self.repo.get_category(user_id, category_id)
        if cat is None:
            raise BadRequestError("Selected category does not exist.", code="invalid_category")
        return cat

    def _validate_tags(self, user_id: UUID, tag_ids: list[UUID]) -> list[TrackerTag]:
        deduped = list(dict.fromkeys(tag_ids))
        if not deduped:
            return []
        tags = self.repo.get_tags_by_ids(user_id, deduped)
        if len(tags) != len(deduped):
            raise BadRequestError("One or more selected tags do not exist.", code="invalid_tags")
        return tags

    # --- Trackers ---
    def list_trackers(
        self,
        user_id: UUID,
        *,
        page: int = 1,
        page_size: int = 20,
        q: str | None = None,
        status: str | None = None,
        priority: str | None = None,
        category_id: UUID | None = None,
        tag_id: UUID | None = None,
        archived: bool | None = False,
        overdue: bool | None = None,
        sort_by: str = "created_at",
        sort_dir: str = "desc",
    ) -> PaginatedResponse[TrackerResponse]:
        trackers, total = self.repo.list_trackers(
            user_id,
            page=page,
            page_size=page_size,
            q=q,
            status=status,
            priority=priority,
            category_id=category_id,
            tag_id=tag_id,
            archived=archived,
            overdue=overdue,
            sort_by=sort_by,
            sort_dir=sort_dir,
        )
        counts = self.repo.count_progress_entries_map([t.id for t in trackers])
        total_pages = math.ceil(total / page_size) if total > 0 else 0
        return PaginatedResponse(
            items=[serialize_tracker(t, progress_entry_count=counts.get(t.id, 0)) for t in trackers],
            meta=PaginationMeta(page=page, page_size=page_size, total=total, total_pages=total_pages),
        )

    def get_tracker(self, user_id: UUID, tracker_id: UUID) -> TrackerResponse:
        tracker = self.repo.get_tracker(user_id, tracker_id)
        if tracker is None:
            raise NotFoundError("Tracker not found.")
        counts = self.repo.count_progress_entries_map([tracker.id])
        return serialize_tracker(tracker, progress_entry_count=counts.get(tracker.id, 0))

    def create_tracker(self, user: User, payload: TrackerCreateRequest) -> TrackerResponse:
        category = self._validate_category(user.id, payload.category_id)
        tags = self._validate_tags(user.id, payload.tag_ids)

        if payload.start_date and payload.due_date and payload.due_date.date() < payload.start_date:
            raise BadRequestError("Due date cannot be earlier than start date.", code="invalid_date_range")

        target_value = Decimal("1.00") if payload.metric_unit == "boolean" else payload.target_value
        current_value = min(payload.current_value, target_value)
        if payload.status == "completed":
            current_value = target_value
        progress_pct = _compute_pct(current_value, target_value)

        now = _utcnow()
        status = payload.status
        if progress_pct >= 100:
            status = "completed"
        elif status == "not_started" and current_value > 0:
            status = "in_progress"

        is_archived = status == "archived"
        tracker = Tracker(
            user_id=user.id,
            category_id=category.id if category else None,
            title=payload.title,
            description=payload.description.strip() if payload.description else None,
            status=status,
            priority=payload.priority,
            metric_unit=payload.metric_unit,
            custom_unit_label=(
                payload.custom_unit_label.strip()
                if payload.metric_unit == "custom" and payload.custom_unit_label
                else None
            ),
            target_value=target_value,
            current_value=current_value,
            progress_pct=progress_pct,
            start_date=payload.start_date,
            due_date=payload.due_date,
            completed_at=now if status == "completed" else None,
            is_archived=is_archived,
            archived_at=now if is_archived else None,
        )
        self.db.add(tracker)
        self.db.flush()

        for tag in tags:
            self.db.add(TrackerTagRelation(tracker_id=tracker.id, tag_id=tag.id))

        if current_value > 0:
            self.db.add(
                ProgressEntry(
                    user_id=user.id,
                    tracker_id=tracker.id,
                    delta_value=current_value,
                    recorded_value=current_value,
                    progress_pct=progress_pct,
                    note="Initial progress recorded on creation.",
                    entry_date=now.date(),
                    logged_at=now,
                )
            )

        self.engagement.log_activity(
            user_id=user.id,
            tracker_id=tracker.id,
            action="tracker.created",
            entity_type="tracker",
            entity_id=tracker.id,
            summary=f'Created tracker "{tracker.title}".',
            metadata={"status": tracker.status, "priority": tracker.priority},
        )
        if status == "completed":
            self.engagement.create_notification(
                user=user,
                tracker_id=tracker.id,
                type="completion",
                title="Tracker completed",
                message=f'You completed "{tracker.title}".',
            )
        self.db.commit()
        self.invalidate_analytics_cache(user.id)
        return self.get_tracker(user.id, tracker.id)

    def update_tracker(
        self, user: User, tracker_id: UUID, payload: TrackerUpdateRequest
    ) -> TrackerResponse:
        tracker = self.repo.get_tracker(user.id, tracker_id)
        if tracker is None:
            raise NotFoundError("Tracker not found.")

        old_status = tracker.status
        now = _utcnow()
        changes: list[str] = []

        if payload.title is not None and payload.title != tracker.title:
            tracker.title = payload.title
            changes.append("title")
        if payload.description is not None:
            tracker.description = payload.description.strip() or None
            changes.append("description")
        if payload.clear_category:
            tracker.category_id = None
            changes.append("category")
        elif payload.category_id is not None:
            cat = self._validate_category(user.id, payload.category_id)
            tracker.category_id = cat.id if cat else None
            changes.append("category")
        if payload.priority is not None and payload.priority != tracker.priority:
            tracker.priority = payload.priority
            changes.append("priority")
        if payload.metric_unit is not None:
            tracker.metric_unit = payload.metric_unit
            if payload.metric_unit == "boolean":
                tracker.target_value = Decimal("1.00")
            changes.append("metric_unit")
        if payload.custom_unit_label is not None:
            tracker.custom_unit_label = payload.custom_unit_label.strip() or None
        if payload.target_value is not None and tracker.metric_unit != "boolean":
            tracker.target_value = payload.target_value
            tracker.progress_pct = _compute_pct(tracker.current_value, tracker.target_value)
            changes.append("target_value")
        if payload.start_date is not None:
            tracker.start_date = payload.start_date
        if payload.clear_due_date:
            tracker.due_date = None
            changes.append("due_date")
        elif payload.due_date is not None:
            tracker.due_date = payload.due_date
            changes.append("due_date")

        if tracker.start_date and tracker.due_date and tracker.due_date.date() < tracker.start_date:
            raise BadRequestError("Due date cannot be earlier than start date.", code="invalid_date_range")

        if payload.status is not None and payload.status != old_status:
            tracker.status = payload.status
            if payload.status == "completed":
                tracker.completed_at = now
                tracker.current_value = tracker.target_value
                tracker.progress_pct = Decimal("100.00")
                tracker.is_archived = False
                tracker.archived_at = None
                self.db.add(
                    ProgressEntry(
                        user_id=user.id,
                        tracker_id=tracker.id,
                        delta_value=Decimal("0.00"),
                        recorded_value=tracker.current_value,
                        progress_pct=Decimal("100.00"),
                        note="Marked complete.",
                        entry_date=now.date(),
                        logged_at=now,
                    )
                )
            elif payload.status == "archived":
                tracker.is_archived = True
                tracker.archived_at = now
            else:
                tracker.is_archived = False
                tracker.archived_at = None
                if old_status == "completed":
                    tracker.completed_at = None
            changes.append("status")

        if payload.tag_ids is not None:
            tags = self._validate_tags(user.id, payload.tag_ids)
            tracker.tag_links.clear()
            self.db.flush()
            for tag in tags:
                tracker.tag_links.append(TrackerTagRelation(tracker_id=tracker.id, tag_id=tag.id))
            changes.append("tags")

        if changes:
            self.engagement.log_activity(
                user_id=user.id,
                tracker_id=tracker.id,
                action="tracker.status_changed" if "status" in changes else "tracker.updated",
                entity_type="tracker",
                entity_id=tracker.id,
                summary=f'Updated "{tracker.title}" ({", ".join(changes)}).',
                metadata={"old_status": old_status, "new_status": tracker.status, "changes": changes},
            )
            if payload.status == "completed" and old_status != "completed":
                self.engagement.create_notification(
                    user=user,
                    tracker_id=tracker.id,
                    type="completion",
                    title="Tracker completed",
                    message=f'You completed "{tracker.title}".',
                )
            elif "status" in changes:
                self.engagement.create_notification(
                    user=user,
                    tracker_id=tracker.id,
                    type="status_change",
                    title="Tracker status updated",
                    message=f'"{tracker.title}" moved from {old_status.replace("_", " ")} to {tracker.status.replace("_", " ")}.',
                )

        self.db.commit()
        self.invalidate_analytics_cache(user.id)
        return self.get_tracker(user.id, tracker.id)

    def archive_tracker(self, user: User, tracker_id: UUID) -> TrackerResponse:
        tracker = self.repo.get_tracker(user.id, tracker_id)
        if tracker is None:
            raise NotFoundError("Tracker not found.")
        now = _utcnow()
        tracker.is_archived = True
        tracker.archived_at = now
        if tracker.status != "completed":
            tracker.status = "archived"
        self.engagement.log_activity(
            user_id=user.id,
            tracker_id=tracker.id,
            action="tracker.archived",
            entity_type="tracker",
            entity_id=tracker.id,
            summary=f'Archived tracker "{tracker.title}".',
        )
        self.db.commit()
        self.invalidate_analytics_cache(user.id)
        return self.get_tracker(user.id, tracker.id)

    def restore_tracker(self, user: User, tracker_id: UUID) -> TrackerResponse:
        tracker = self.repo.get_tracker(user.id, tracker_id)
        if tracker is None:
            raise NotFoundError("Tracker not found.")
        tracker.is_archived = False
        tracker.archived_at = None
        if tracker.status == "archived":
            tracker.status = (
                "completed"
                if tracker.progress_pct >= 100
                else "in_progress"
                if tracker.current_value > 0
                else "not_started"
            )
        self.engagement.log_activity(
            user_id=user.id,
            tracker_id=tracker.id,
            action="tracker.restored",
            entity_type="tracker",
            entity_id=tracker.id,
            summary=f'Restored tracker "{tracker.title}".',
        )
        self.db.commit()
        self.invalidate_analytics_cache(user.id)
        return self.get_tracker(user.id, tracker.id)

    def delete_tracker(self, user: User, tracker_id: UUID, *, hard: bool = False) -> None:
        tracker = self.repo.get_tracker(user.id, tracker_id)
        if tracker is None:
            raise NotFoundError("Tracker not found.")
        title = tracker.title
        if hard:
            self.engagement.log_activity(
                user_id=user.id,
                tracker_id=None,
                action="tracker.deleted_permanently",
                entity_type="tracker",
                entity_id=tracker.id,
                summary=f'Permanently deleted tracker "{title}".',
            )
            self.db.delete(tracker)
        else:
            tracker.deleted_at = _utcnow()
            self.engagement.log_activity(
                user_id=user.id,
                tracker_id=tracker.id,
                action="tracker.deleted",
                entity_type="tracker",
                entity_id=tracker.id,
                summary=f'Deleted tracker "{title}".',
            )
        self.db.commit()
        self.invalidate_analytics_cache(user.id)

    # --- Immutable Progress Entries ---
    def log_progress(
        self, user: User, tracker_id: UUID, payload: ProgressCreateRequest
    ) -> tuple[ProgressEntryResponse, TrackerResponse]:
        tracker = self.repo.get_tracker(user.id, tracker_id)
        if tracker is None:
            raise NotFoundError("Tracker not found.")

        old_value = Decimal(str(tracker.current_value))
        old_status = tracker.status
        target = Decimal(str(tracker.target_value))

        if payload.mode == "set":
            if payload.value < 0:
                raise BadRequestError("Progress value cannot be negative.", code="negative_value")
            new_value = payload.value
        else:
            new_value = old_value + payload.value
            if new_value < 0:
                new_value = Decimal("0.00")

        new_value = new_value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        delta_value = (new_value - old_value).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        new_pct = _compute_pct(new_value, target)
        now = _utcnow()
        entry_date = payload.entry_date or now.date()

        entry = ProgressEntry(
            user_id=user.id,
            tracker_id=tracker.id,
            delta_value=delta_value,
            recorded_value=new_value,
            progress_pct=new_pct,
            note=payload.note.strip() if payload.note else None,
            entry_date=entry_date,
            logged_at=now,
        )
        self.db.add(entry)

        tracker.current_value = new_value
        tracker.progress_pct = new_pct
        if new_pct >= 100 and tracker.status != "completed":
            tracker.status = "completed"
            tracker.completed_at = now
        elif new_pct < 100:
            if tracker.status == "completed":
                tracker.status = "in_progress"
                tracker.completed_at = None
            elif tracker.status == "not_started" and new_value > 0:
                tracker.status = "in_progress"

        self.engagement.log_activity(
            user_id=user.id,
            tracker_id=tracker.id,
            action="progress.logged",
            entity_type="progress_entry",
            entity_id=entry.id,
            summary=f'Logged progress on "{tracker.title}" ({float(new_pct):.0f}%).',
            metadata={"delta": float(delta_value), "recorded": float(new_value), "progress_pct": float(new_pct)},
        )
        if tracker.status == "completed" and old_status != "completed":
            self.engagement.create_notification(
                user=user,
                tracker_id=tracker.id,
                type="completion",
                title="Tracker completed",
                message=f'You reached 100% on "{tracker.title}".',
            )

        self.db.commit()
        self.db.refresh(entry)
        self.invalidate_analytics_cache(user.id)

        entry_resp = ProgressEntryResponse(
            id=entry.id,
            tracker_id=entry.tracker_id,
            delta_value=float(entry.delta_value),
            recorded_value=float(entry.recorded_value),
            progress_pct=float(entry.progress_pct),
            note=entry.note,
            entry_date=entry.entry_date,
            logged_at=entry.logged_at,
            created_at=entry.created_at,
        )
        return entry_resp, self.get_tracker(user.id, tracker.id)

    def get_progress_history(
        self, user_id: UUID, tracker_id: UUID, *, page: int = 1, page_size: int = 25
    ) -> ProgressHistoryResponse:
        tracker = self.repo.get_tracker(user_id, tracker_id)
        if tracker is None:
            raise NotFoundError("Tracker not found.")

        entries, total = self.repo.list_progress_entries(user_id, tracker_id, page=page, page_size=page_size)
        all_entries = self.repo.list_all_progress_for_tracker(user_id, tracker_id)

        weekly_map: dict[str, dict] = defaultdict(lambda: {"count": 0, "delta": 0.0, "end_pct": 0.0})
        monthly_map: dict[str, dict] = defaultdict(lambda: {"count": 0, "delta": 0.0, "end_pct": 0.0})
        for e in all_entries:
            iso = e.entry_date.isocalendar()
            wkey = f"{iso.year}-W{iso.week:02d}"
            mkey = e.entry_date.strftime("%Y-%m")
            weekly_map[wkey]["count"] += 1
            weekly_map[wkey]["delta"] += float(e.delta_value)
            weekly_map[wkey]["end_pct"] = float(e.progress_pct)
            monthly_map[mkey]["count"] += 1
            monthly_map[mkey]["delta"] += float(e.delta_value)
            monthly_map[mkey]["end_pct"] = float(e.progress_pct)

        total_pages = math.ceil(total / page_size) if total > 0 else 0
        return ProgressHistoryResponse(
            items=[
                ProgressEntryResponse(
                    id=e.id,
                    tracker_id=e.tracker_id,
                    delta_value=float(e.delta_value),
                    recorded_value=float(e.recorded_value),
                    progress_pct=float(e.progress_pct),
                    note=e.note,
                    entry_date=e.entry_date,
                    logged_at=e.logged_at,
                    created_at=e.created_at,
                )
                for e in entries
            ],
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
            weekly_summary=[
                ProgressSummaryBucket(
                    period=k,
                    entries_count=v["count"],
                    total_delta=round(v["delta"], 2),
                    ending_pct=round(v["end_pct"], 2),
                )
                for k, v in sorted(weekly_map.items())[-12:]
            ],
            monthly_summary=[
                ProgressSummaryBucket(
                    period=k,
                    entries_count=v["count"],
                    total_delta=round(v["delta"], 2),
                    ending_pct=round(v["end_pct"], 2),
                )
                for k, v in sorted(monthly_map.items())[-12:]
            ],
        )

    def delete_progress_entry(
        self, user: User, tracker_id: UUID, entry_id: UUID
    ) -> TrackerResponse:
        tracker = self.repo.get_tracker(user.id, tracker_id)
        if tracker is None:
            raise NotFoundError("Tracker not found.")
        entry = self.repo.get_progress_entry(user.id, tracker_id, entry_id)
        if entry is None:
            raise NotFoundError("Progress entry not found.")

        self.db.delete(entry)
        self.db.flush()

        remaining = self.repo.list_all_progress_for_tracker(user.id, tracker_id)
        if remaining:
            latest = remaining[-1]
            tracker.current_value = latest.recorded_value
            tracker.progress_pct = _compute_pct(latest.recorded_value, tracker.target_value)
        else:
            tracker.current_value = Decimal("0.00")
            tracker.progress_pct = Decimal("0.00")

        if tracker.progress_pct >= 100:
            tracker.status = "completed"
            tracker.completed_at = tracker.completed_at or _utcnow()
        elif tracker.status == "completed":
            tracker.status = "in_progress" if tracker.current_value > 0 else "not_started"
            tracker.completed_at = None
        elif tracker.current_value == 0 and tracker.status == "in_progress":
            tracker.status = "not_started"

        self.engagement.log_activity(
            user_id=user.id,
            tracker_id=tracker.id,
            action="progress.deleted",
            entity_type="progress_entry",
            entity_id=entry_id,
            summary=f'Removed a progress entry from "{tracker.title}" and recalculated total ({float(tracker.progress_pct):.0f}%).',
        )
        self.db.commit()
        self.invalidate_analytics_cache(user.id)
        return self.get_tracker(user.id, tracker.id)
