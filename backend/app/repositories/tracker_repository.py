"""Data access layer for trackers, categories, tags, and progress entries."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import asc, case, desc, func, or_, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.models.tracker import (
    ProgressEntry,
    Tracker,
    TrackerCategory,
    TrackerTag,
    TrackerTagRelation,
)


def _utcnow() -> datetime:
    return datetime.now(UTC)


class TrackerRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    # --- Categories ---
    def list_categories(self, user_id: UUID) -> list[tuple[TrackerCategory, int]]:
        count_sq = (
            select(Tracker.category_id, func.count(Tracker.id).label("cnt"))
            .where(
                Tracker.user_id == user_id,
                Tracker.deleted_at.is_(None),
                Tracker.is_archived.is_(False),
            )
            .group_by(Tracker.category_id)
            .subquery()
        )
        stmt = (
            select(TrackerCategory, func.coalesce(count_sq.c.cnt, 0))
            .outerjoin(count_sq, TrackerCategory.id == count_sq.c.category_id)
            .where(TrackerCategory.user_id == user_id)
            .order_by(TrackerCategory.sort_order.asc(), TrackerCategory.name.asc())
        )
        return [(cat, int(cnt)) for cat, cnt in self.db.execute(stmt).all()]

    def get_category(self, user_id: UUID, category_id: UUID) -> TrackerCategory | None:
        stmt = select(TrackerCategory).where(
            TrackerCategory.id == category_id,
            TrackerCategory.user_id == user_id,
        )
        return self.db.execute(stmt).scalar_one_or_none()

    def get_category_by_slug(self, user_id: UUID, slug: str) -> TrackerCategory | None:
        stmt = select(TrackerCategory).where(
            TrackerCategory.user_id == user_id,
            TrackerCategory.slug == slug,
        )
        return self.db.execute(stmt).scalar_one_or_none()

    # --- Tags ---
    def list_tags(self, user_id: UUID) -> list[tuple[TrackerTag, int]]:
        count_sq = (
            select(TrackerTagRelation.tag_id, func.count(TrackerTagRelation.tracker_id).label("cnt"))
            .join(Tracker, Tracker.id == TrackerTagRelation.tracker_id)
            .where(Tracker.user_id == user_id, Tracker.deleted_at.is_(None))
            .group_by(TrackerTagRelation.tag_id)
            .subquery()
        )
        stmt = (
            select(TrackerTag, func.coalesce(count_sq.c.cnt, 0))
            .outerjoin(count_sq, TrackerTag.id == count_sq.c.tag_id)
            .where(TrackerTag.user_id == user_id)
            .order_by(TrackerTag.name.asc())
        )
        return [(tag, int(cnt)) for tag, cnt in self.db.execute(stmt).all()]

    def get_tag(self, user_id: UUID, tag_id: UUID) -> TrackerTag | None:
        stmt = select(TrackerTag).where(TrackerTag.id == tag_id, TrackerTag.user_id == user_id)
        return self.db.execute(stmt).scalar_one_or_none()

    def get_tag_by_name(self, user_id: UUID, name: str) -> TrackerTag | None:
        stmt = select(TrackerTag).where(
            TrackerTag.user_id == user_id, TrackerTag.name == name.strip().lower()
        )
        return self.db.execute(stmt).scalar_one_or_none()

    def get_tags_by_ids(self, user_id: UUID, tag_ids: list[UUID]) -> list[TrackerTag]:
        if not tag_ids:
            return []
        stmt = select(TrackerTag).where(
            TrackerTag.user_id == user_id, TrackerTag.id.in_(tag_ids)
        )
        return list(self.db.execute(stmt).scalars().all())

    # --- Trackers ---
    def get_tracker(self, user_id: UUID, tracker_id: UUID) -> Tracker | None:
        stmt = (
            select(Tracker)
            .options(
                joinedload(Tracker.category),
                selectinload(Tracker.tag_links).joinedload(TrackerTagRelation.tag),
            )
            .where(
                Tracker.id == tracker_id,
                Tracker.user_id == user_id,
                Tracker.deleted_at.is_(None),
            )
        )
        return self.db.execute(stmt).unique().scalar_one_or_none()

    def count_progress_entries_map(self, tracker_ids: list[UUID]) -> dict[UUID, int]:
        if not tracker_ids:
            return {}
        stmt = (
            select(ProgressEntry.tracker_id, func.count(ProgressEntry.id))
            .where(ProgressEntry.tracker_id.in_(tracker_ids))
            .group_by(ProgressEntry.tracker_id)
        )
        return {tid: int(cnt) for tid, cnt in self.db.execute(stmt).all()}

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
    ) -> tuple[list[Tracker], int]:
        conditions = [Tracker.user_id == user_id, Tracker.deleted_at.is_(None)]
        if archived is not None:
            conditions.append(Tracker.is_archived.is_(archived))
        if status:
            conditions.append(Tracker.status == status)
        if priority:
            conditions.append(Tracker.priority == priority)
        if category_id:
            conditions.append(Tracker.category_id == category_id)
        if tag_id:
            conditions.append(
                Tracker.id.in_(
                    select(TrackerTagRelation.tracker_id).where(TrackerTagRelation.tag_id == tag_id)
                )
            )
        if q and q.strip():
            pattern = f"%{q.strip()}%"
            conditions.append(
                or_(
                    Tracker.title.ilike(pattern),
                    Tracker.description.ilike(pattern),
                )
            )
        if overdue is True:
            now = _utcnow()
            conditions.extend(
                [
                    Tracker.due_date.is_not(None),
                    Tracker.due_date < now,
                    Tracker.status != "completed",
                    Tracker.is_archived.is_(False),
                ]
            )

        count_stmt = select(func.count(Tracker.id)).where(*conditions)
        total = int(self.db.execute(count_stmt).scalar_one())

        priority_rank = case(
            (Tracker.priority == "urgent", 4),
            (Tracker.priority == "high", 3),
            (Tracker.priority == "medium", 2),
            (Tracker.priority == "low", 1),
            else_=0,
        )
        status_rank = case(
            (Tracker.status == "in_progress", 4),
            (Tracker.status == "not_started", 3),
            (Tracker.status == "paused", 2),
            (Tracker.status == "completed", 1),
            else_=0,
        )
        sort_columns = {
            "created_at": Tracker.created_at,
            "updated_at": Tracker.updated_at,
            "due_date": Tracker.due_date,
            "title": Tracker.title,
            "priority": priority_rank,
            "status": status_rank,
            "progress_pct": Tracker.progress_pct,
        }
        sort_expr = sort_columns.get(sort_by, Tracker.created_at)
        order_fn = asc if sort_dir == "asc" else desc

        stmt = (
            select(Tracker)
            .options(
                joinedload(Tracker.category),
                selectinload(Tracker.tag_links).joinedload(TrackerTagRelation.tag),
            )
            .where(*conditions)
            .order_by(order_fn(sort_expr).nulls_last(), desc(Tracker.created_at))
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        items = list(self.db.execute(stmt).unique().scalars().all())
        return items, total

    def list_all_for_user(self, user_id: UUID) -> list[Tracker]:
        stmt = (
            select(Tracker)
            .options(
                joinedload(Tracker.category),
                selectinload(Tracker.tag_links).joinedload(TrackerTagRelation.tag),
            )
            .where(Tracker.user_id == user_id, Tracker.deleted_at.is_(None))
        )
        return list(self.db.execute(stmt).unique().scalars().all())

    # --- Progress Entries ---
    def list_progress_entries(
        self, user_id: UUID, tracker_id: UUID, *, page: int = 1, page_size: int = 25
    ) -> tuple[list[ProgressEntry], int]:
        base_cond = (ProgressEntry.user_id == user_id, ProgressEntry.tracker_id == tracker_id)
        total = int(
            self.db.execute(select(func.count(ProgressEntry.id)).where(*base_cond)).scalar_one()
        )
        stmt = (
            select(ProgressEntry)
            .where(*base_cond)
            .order_by(desc(ProgressEntry.entry_date), desc(ProgressEntry.logged_at), desc(ProgressEntry.created_at))
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        return list(self.db.execute(stmt).scalars().all()), total

    def list_all_progress_for_tracker(self, user_id: UUID, tracker_id: UUID) -> list[ProgressEntry]:
        stmt = (
            select(ProgressEntry)
            .where(ProgressEntry.user_id == user_id, ProgressEntry.tracker_id == tracker_id)
            .order_by(asc(ProgressEntry.entry_date), asc(ProgressEntry.logged_at), asc(ProgressEntry.created_at))
        )
        return list(self.db.execute(stmt).scalars().all())

    def get_progress_entry(
        self, user_id: UUID, tracker_id: UUID, entry_id: UUID
    ) -> ProgressEntry | None:
        stmt = select(ProgressEntry).where(
            ProgressEntry.id == entry_id,
            ProgressEntry.tracker_id == tracker_id,
            ProgressEntry.user_id == user_id,
        )
        return self.db.execute(stmt).scalar_one_or_none()
