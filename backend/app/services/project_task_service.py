"""Projects, milestones, tasks, subtasks, dependencies, comments, templates, occurrences, and saved filters."""

from __future__ import annotations

import math
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import asc, case, desc, func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import BadRequestError, NotFoundError
from app.core.timezone_utils import (
    ensure_utc,
    expand_recurrence_dates,
    local_day_bounds_utc,
    safe_zone,
    user_today,
)
from app.models.planner import FocusSession
from app.models.project import Project, ProjectMilestone
from app.models.task import (
    SavedFilter,
    Task,
    TaskComment,
    TaskDependency,
    TaskOccurrence,
    TaskSubtask,
    TaskTemplate,
)
from app.models.tracker import TrackerCategory
from app.models.user import User
from app.schemas.common import PaginatedResponse, PaginationMeta
from app.schemas.productivity import (
    ProjectCreateRequest,
    ProjectMilestoneCreate,
    ProjectMilestoneResponse,
    ProjectMilestoneUpdate,
    ProjectResponse,
    ProjectUpdateRequest,
    SavedFilterCreateRequest,
    SavedFilterResponse,
    SubtaskCreateRequest,
    SubtaskResponse,
    SubtaskUpdateRequest,
    TaskBulkDeleteRequest,
    TaskBulkUpdateRequest,
    TaskCommentCreateRequest,
    TaskCommentResponse,
    TaskCreateRequest,
    TaskDependencyRef,
    TaskOccurrenceResponse,
    TaskResponse,
    TaskTemplateCreateRequest,
    TaskTemplateResponse,
    TaskUpdateRequest,
)
from app.services.engagement_service import EngagementService


def _utcnow() -> datetime:
    return datetime.now(UTC)


class ProjectService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.eng = EngagementService(db)

    def _serialize_project(self, project: Project, stats: dict) -> ProjectResponse:
        ms_list = [
            ProjectMilestoneResponse(
                id=m.id,
                project_id=m.project_id,
                title=m.title,
                description=m.description,
                due_date=m.due_date,
                is_completed=m.is_completed,
                completed_at=m.completed_at,
                sort_order=m.sort_order,
                created_at=m.created_at,
            )
            for m in project.milestones
        ]
        t_total = stats.get("task_count", 0)
        t_done = stats.get("completed_task_count", 0)
        m_total = len(ms_list)
        m_done = sum(1 for m in ms_list if m.is_completed)
        denom = t_total + m_total
        pct = round(((t_done + m_done) / denom) * 100.0, 1) if denom else (100.0 if project.status == "completed" else 0.0)
        return ProjectResponse(
            id=project.id,
            name=project.name,
            description=project.description,
            notes=project.notes,
            color=project.color,  # type: ignore[arg-type]
            status=project.status,  # type: ignore[arg-type]
            priority=project.priority,  # type: ignore[arg-type]
            start_date=project.start_date,
            due_date=project.due_date,
            completed_at=project.completed_at,
            is_archived=project.is_archived,
            task_count=t_total,
            completed_task_count=t_done,
            completion_pct=pct,
            milestone_count=m_total,
            completed_milestone_count=m_done,
            focus_minutes_total=int(round(stats.get("focus_seconds", 0) / 60)),
            milestones=ms_list,
            created_at=project.created_at,
            updated_at=project.updated_at,
        )

    def _stats_map(self, user_id: UUID, project_ids: list[UUID]) -> dict[UUID, dict]:
        if not project_ids:
            return {}
        out: dict[UUID, dict] = defaultdict(dict)
        task_rows = self.db.execute(
            select(
                Task.project_id,
                func.count(Task.id),
                func.sum(case((Task.status == "done", 1), else_=0)),
            )
            .where(Task.user_id == user_id, Task.deleted_at.is_(None), Task.project_id.in_(project_ids))
            .group_by(Task.project_id)
        ).all()
        for pid, total, done in task_rows:
            if pid:
                out[pid]["task_count"] = int(total or 0)
                out[pid]["completed_task_count"] = int(done or 0)

        focus_rows = self.db.execute(
            select(FocusSession.project_id, func.coalesce(func.sum(FocusSession.actual_seconds), 0))
            .where(FocusSession.user_id == user_id, FocusSession.project_id.in_(project_ids))
            .group_by(FocusSession.project_id)
        ).all()
        for pid, secs in focus_rows:
            if pid:
                out[pid]["focus_seconds"] = int(secs or 0)
        return out

    def _get_orm(self, user_id: UUID, project_id: UUID) -> Project:
        project = (
            self.db.execute(
                select(Project)
                .options(selectinload(Project.milestones))
                .where(Project.id == project_id, Project.user_id == user_id, Project.deleted_at.is_(None))
            )
            .unique()
            .scalar_one_or_none()
        )
        if project is None:
            raise NotFoundError("Project not found.")
        return project

    def list_projects(self, user_id: UUID, *, include_archived: bool = False) -> list[ProjectResponse]:
        conds = [Project.user_id == user_id, Project.deleted_at.is_(None)]
        if not include_archived:
            conds.append(Project.is_archived.is_(False))
        rows = list(
            self.db.execute(
                select(Project)
                .options(selectinload(Project.milestones))
                .where(*conds)
                .order_by(Project.updated_at.desc())
            )
            .unique()
            .scalars()
            .all()
        )
        stats = self._stats_map(user_id, [p.id for p in rows])
        return [self._serialize_project(p, stats.get(p.id, {})) for p in rows]

    def get_project(self, user_id: UUID, project_id: UUID) -> ProjectResponse:
        p = self._get_orm(user_id, project_id)
        stats = self._stats_map(user_id, [p.id])
        return self._serialize_project(p, stats.get(p.id, {}))

    def create_project(self, user: User, payload: ProjectCreateRequest) -> ProjectResponse:
        p = Project(
            user_id=user.id,
            name=payload.name.strip(),
            description=payload.description.strip() if payload.description else None,
            notes=payload.notes,
            color=payload.color,
            status=payload.status,
            priority=payload.priority,
            start_date=payload.start_date,
            due_date=ensure_utc(payload.due_date),
            completed_at=_utcnow() if payload.status == "completed" else None,
            is_archived=payload.status == "archived",
            archived_at=_utcnow() if payload.status == "archived" else None,
        )
        self.db.add(p)
        self.db.flush()
        self.eng.log_activity(
            user_id=user.id,
            action="project.created",
            entity_type="project",
            entity_id=p.id,
            summary=f'Created project "{p.name}".',
        )
        self.db.commit()
        return self.get_project(user.id, p.id)

    def update_project(self, user: User, project_id: UUID, payload: ProjectUpdateRequest) -> ProjectResponse:
        p = self._get_orm(user.id, project_id)
        if payload.name is not None:
            p.name = payload.name.strip()
        if payload.description is not None:
            p.description = payload.description.strip() or None
        if payload.notes is not None:
            p.notes = payload.notes
        if payload.color is not None:
            p.color = payload.color
        if payload.priority is not None:
            p.priority = payload.priority
        if payload.start_date is not None:
            p.start_date = payload.start_date
        if payload.clear_due_date:
            p.due_date = None
        elif payload.due_date is not None:
            p.due_date = ensure_utc(payload.due_date)
        if payload.status is not None:
            p.status = payload.status
            if payload.status == "completed":
                p.completed_at = p.completed_at or _utcnow()
            elif payload.status == "archived":
                p.is_archived = True
                p.archived_at = _utcnow()
            else:
                p.completed_at = None
        if payload.is_archived is not None:
            p.is_archived = payload.is_archived
            p.archived_at = _utcnow() if payload.is_archived else None
        self.eng.log_activity(
            user_id=user.id,
            action="project.updated",
            entity_type="project",
            entity_id=p.id,
            summary=f'Updated project "{p.name}".',
        )
        self.db.commit()
        return self.get_project(user.id, p.id)

    def delete_project(self, user: User, project_id: UUID) -> None:
        p = self._get_orm(user.id, project_id)
        p.deleted_at = _utcnow()
        self.eng.log_activity(
            user_id=user.id,
            action="project.deleted",
            entity_type="project",
            entity_id=p.id,
            summary=f'Deleted project "{p.name}".',
        )
        self.db.commit()

    def add_milestone(self, user: User, project_id: UUID, payload: ProjectMilestoneCreate) -> ProjectMilestoneResponse:
        p = self._get_orm(user.id, project_id)
        m = ProjectMilestone(
            user_id=user.id,
            project_id=p.id,
            title=payload.title.strip(),
            description=payload.description.strip() if payload.description else None,
            due_date=ensure_utc(payload.due_date),
            sort_order=payload.sort_order or len(p.milestones),
        )
        self.db.add(m)
        self.db.flush()
        self.eng.log_activity(
            user_id=user.id,
            action="project.milestone_added",
            entity_type="project_milestone",
            entity_id=m.id,
            summary=f'Added milestone "{m.title}" to "{p.name}".',
        )
        self.db.commit()
        self.db.refresh(m)
        return ProjectMilestoneResponse(
            id=m.id,
            project_id=m.project_id,
            title=m.title,
            description=m.description,
            due_date=m.due_date,
            is_completed=m.is_completed,
            completed_at=m.completed_at,
            sort_order=m.sort_order,
            created_at=m.created_at,
        )

    def update_milestone(
        self, user: User, project_id: UUID, milestone_id: UUID, payload: ProjectMilestoneUpdate
    ) -> ProjectMilestoneResponse:
        self._get_orm(user.id, project_id)
        m = self.db.execute(
            select(ProjectMilestone).where(
                ProjectMilestone.id == milestone_id,
                ProjectMilestone.project_id == project_id,
                ProjectMilestone.user_id == user.id,
            )
        ).scalar_one_or_none()
        if m is None:
            raise NotFoundError("Milestone not found.")
        if payload.title is not None:
            m.title = payload.title.strip()
        if payload.description is not None:
            m.description = payload.description.strip() or None
        if payload.clear_due_date:
            m.due_date = None
        elif payload.due_date is not None:
            m.due_date = ensure_utc(payload.due_date)
        if payload.sort_order is not None:
            m.sort_order = payload.sort_order
        if payload.is_completed is not None:
            m.is_completed = payload.is_completed
            m.completed_at = _utcnow() if payload.is_completed else None
        self.db.commit()
        self.db.refresh(m)
        return ProjectMilestoneResponse(
            id=m.id,
            project_id=m.project_id,
            title=m.title,
            description=m.description,
            due_date=m.due_date,
            is_completed=m.is_completed,
            completed_at=m.completed_at,
            sort_order=m.sort_order,
            created_at=m.created_at,
        )

    def delete_milestone(self, user: User, project_id: UUID, milestone_id: UUID) -> None:
        m = self.db.execute(
            select(ProjectMilestone).where(
                ProjectMilestone.id == milestone_id,
                ProjectMilestone.project_id == project_id,
                ProjectMilestone.user_id == user.id,
            )
        ).scalar_one_or_none()
        if m is None:
            raise NotFoundError("Milestone not found.")
        self.db.delete(m)
        self.db.commit()


class TaskService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.eng = EngagementService(db)

    def _validate_refs(
        self, user_id: UUID, *, project_id: UUID | None = None, category_id: UUID | None = None
    ) -> None:
        if project_id is not None:
            ok = self.db.execute(
                select(Project.id).where(
                    Project.id == project_id, Project.user_id == user_id, Project.deleted_at.is_(None)
                )
            ).scalar_one_or_none()
            if ok is None:
                raise BadRequestError("Selected project does not exist.", code="invalid_project")
        if category_id is not None:
            ok = self.db.execute(
                select(TrackerCategory.id).where(
                    TrackerCategory.id == category_id, TrackerCategory.user_id == user_id
                )
            ).scalar_one_or_none()
            if ok is None:
                raise BadRequestError("Selected category does not exist.", code="invalid_category")

    def _get_orm(self, user_id: UUID, task_id: UUID) -> Task:
        t = (
            self.db.execute(
                select(Task)
                .options(
                    selectinload(Task.subtasks),
                    selectinload(Task.comments),
                    selectinload(Task.occurrences),
                )
                .where(Task.id == task_id, Task.user_id == user_id, Task.deleted_at.is_(None))
            )
            .unique()
            .scalar_one_or_none()
        )
        if t is None:
            raise NotFoundError("Task not found.")
        return t

    def _serialize_batch(self, user_id: UUID, tasks: list[Task]) -> list[TaskResponse]:
        if not tasks:
            return []
        tids = [t.id for t in tasks]
        pids = {t.project_id for t in tasks if t.project_id}
        cids = {t.category_id for t in tasks if t.category_id}

        projects = {}
        if pids:
            for pid, pname, pcolor in self.db.execute(
                select(Project.id, Project.name, Project.color).where(Project.user_id == user_id, Project.id.in_(pids))
            ).all():
                projects[pid] = (pname, pcolor)

        categories = {}
        if cids:
            for cid, cname in self.db.execute(
                select(TrackerCategory.id, TrackerCategory.name).where(
                    TrackerCategory.user_id == user_id, TrackerCategory.id.in_(cids)
                )
            ).all():
                categories[cid] = cname

        deps_map: dict[UUID, list[TaskDependencyRef]] = defaultdict(list)
        dep_rows = self.db.execute(
            select(TaskDependency.task_id, Task.id, Task.title, Task.status)
            .join(Task, Task.id == TaskDependency.depends_on_task_id)
            .where(TaskDependency.user_id == user_id, TaskDependency.task_id.in_(tids), Task.deleted_at.is_(None))
        ).all()
        for src_id, dep_id, dep_title, dep_status in dep_rows:
            deps_map[src_id].append(
                TaskDependencyRef(id=dep_id, title=dep_title, status=dep_status)  # type: ignore[arg-type]
            )

        now = _utcnow()
        results: list[TaskResponse] = []
        for t in tasks:
            proj = projects.get(t.project_id) if t.project_id else None
            deps = deps_map.get(t.id, [])
            blocked_by = sum(1 for d in deps if d.status != "done")
            is_overdue = bool(t.due_at and t.due_at < now and t.status != "done")
            results.append(
                TaskResponse(
                    id=t.id,
                    title=t.title,
                    description=t.description,
                    notes=t.notes,
                    status=t.status,  # type: ignore[arg-type]
                    priority=t.priority,  # type: ignore[arg-type]
                    project_id=t.project_id,
                    project_name=proj[0] if proj else None,
                    project_color=proj[1] if proj else None,  # type: ignore[arg-type]
                    category_id=t.category_id,
                    category_name=categories.get(t.category_id) if t.category_id else None,
                    due_at=t.due_at,
                    scheduled_start=t.scheduled_start,
                    scheduled_end=t.scheduled_end,
                    reminder_at=t.reminder_at,
                    estimated_minutes=t.estimated_minutes,
                    actual_minutes=t.actual_minutes,
                    sort_order=t.sort_order,
                    is_overdue=is_overdue,
                    is_recurring=t.is_recurring,
                    recurrence_frequency=t.recurrence_frequency,  # type: ignore[arg-type]
                    recurrence_interval=t.recurrence_interval,
                    recurrence_weekdays=list(t.recurrence_weekdays_json or []),
                    recurrence_until=t.recurrence_until,
                    completed_at=t.completed_at,
                    subtask_count=len(t.subtasks),
                    completed_subtask_count=sum(1 for s in t.subtasks if s.is_completed),
                    subtasks=[
                        SubtaskResponse(
                            id=s.id,
                            task_id=s.task_id,
                            title=s.title,
                            is_completed=s.is_completed,
                            completed_at=s.completed_at,
                            sort_order=s.sort_order,
                        )
                        for s in t.subtasks
                    ],
                    comments=[
                        TaskCommentResponse(
                            id=c.id,
                            task_id=c.task_id,
                            body=c.body,
                            created_at=c.created_at,
                            updated_at=c.updated_at,
                        )
                        for c in t.comments
                    ],
                    dependencies=deps,
                    blocked_by_count=blocked_by,
                    occurrences=[
                        TaskOccurrenceResponse(
                            id=o.id,
                            task_id=o.task_id,
                            occurrence_date=o.occurrence_date,
                            scheduled_start=o.scheduled_start,
                            scheduled_end=o.scheduled_end,
                            status=o.status,
                            completed_at=o.completed_at,
                        )
                        for o in sorted(t.occurrences, key=lambda x: x.occurrence_date)[:30]
                    ],
                    created_at=t.created_at,
                    updated_at=t.updated_at,
                )
            )
        return results

    def _generate_occurrences(self, user: User, task: Task, horizon_days: int = 35) -> None:
        if not task.is_recurring or not task.recurrence_frequency:
            return
        tz_name = user.profile.timezone if user.profile else "UTC"
        tz = safe_zone(tz_name)
        anchor = ensure_utc(task.scheduled_start or task.due_at) or _utcnow()
        anchor_local = anchor.astimezone(tz)
        today = user_today(tz_name)
        range_end = today + timedelta(days=horizon_days)
        duration = None
        if task.scheduled_start and task.scheduled_end:
            duration = ensure_utc(task.scheduled_end) - ensure_utc(task.scheduled_start)  # type: ignore[operator]

        dates = expand_recurrence_dates(
            start_date=anchor_local.date(),
            range_start=min(anchor_local.date(), today),
            range_end=range_end,
            frequency=task.recurrence_frequency,
            interval=max(1, task.recurrence_interval),
            by_weekdays=list(task.recurrence_weekdays_json or []),
            until_date=task.recurrence_until,
            max_occurrences=45,
        )
        existing_dates = {o.occurrence_date for o in task.occurrences}
        for d in dates:
            if d in existing_dates:
                continue
            start_utc = datetime.combine(d, anchor_local.time(), tzinfo=tz).astimezone(UTC)
            end_utc = (start_utc + duration) if duration else None
            self.db.add(
                TaskOccurrence(
                    user_id=user.id,
                    task_id=task.id,
                    occurrence_date=d,
                    scheduled_start=start_utc,
                    scheduled_end=end_utc,
                    status="todo",
                )
            )

    def _has_dependency_cycle(self, user_id: UUID, task_id: UUID, target_dep_id: UUID) -> bool:
        if task_id == target_dep_id:
            return True
        # BFS from target_dep_id following depends_on edges
        edges = self.db.execute(
            select(TaskDependency.task_id, TaskDependency.depends_on_task_id).where(
                TaskDependency.user_id == user_id
            )
        ).all()
        adj: dict[UUID, list[UUID]] = defaultdict(list)
        for src, dst in edges:
            adj[src].append(dst)
        visited: set[UUID] = set()
        stack = [target_dep_id]
        while stack:
            cur = stack.pop()
            if cur == task_id:
                return True
            if cur in visited:
                continue
            visited.add(cur)
            stack.extend(adj.get(cur, []))
        return False

    def list_tasks(
        self,
        user: User,
        *,
        view: str = "all",
        page: int = 1,
        page_size: int = 50,
        q: str | None = None,
        status: str | None = None,
        priority: str | None = None,
        project_id: UUID | None = None,
        category_id: UUID | None = None,
        sort_by: str = "sort_order",
        sort_dir: str = "asc",
    ) -> PaginatedResponse[TaskResponse]:
        tz_name = user.profile.timezone if user.profile else "UTC"
        today = user_today(tz_name)
        day_start, day_end = local_day_bounds_utc(today, tz_name)
        now = _utcnow()

        conds = [Task.user_id == user.id, Task.deleted_at.is_(None)]
        if view == "inbox":
            conds.append(Task.status == "inbox")
        elif view == "today":
            conds.extend(
                [
                    Task.status != "done",
                    or_(
                        (Task.due_at >= day_start) & (Task.due_at < day_end),
                        (Task.scheduled_start >= day_start) & (Task.scheduled_start < day_end),
                    ),
                ]
            )
        elif view == "upcoming":
            conds.extend([Task.status != "done", Task.due_at >= day_end])
        elif view == "completed":
            conds.append(Task.status == "done")
        elif view == "overdue":
            conds.extend([Task.status != "done", Task.due_at.is_not(None), Task.due_at < now])
        elif view == "active":
            conds.append(Task.status != "done")

        if status:
            conds.append(Task.status == status)
        if priority:
            conds.append(Task.priority == priority)
        if project_id:
            conds.append(Task.project_id == project_id)
        if category_id:
            conds.append(Task.category_id == category_id)
        if q and q.strip():
            pat = f"%{q.strip()}%"
            conds.append(or_(Task.title.ilike(pat), Task.description.ilike(pat), Task.notes.ilike(pat)))

        total = int(self.db.execute(select(func.count(Task.id)).where(*conds)).scalar_one())

        priority_rank = case(
            (Task.priority == "urgent", 4),
            (Task.priority == "high", 3),
            (Task.priority == "medium", 2),
            (Task.priority == "low", 1),
            else_=0,
        )
        sort_map = {
            "sort_order": Task.sort_order,
            "created_at": Task.created_at,
            "due_at": Task.due_at,
            "priority": priority_rank,
            "title": Task.title,
            "status": Task.status,
        }
        col = sort_map.get(sort_by, Task.sort_order)
        order_fn = desc if sort_dir == "desc" else asc

        rows = list(
            self.db.execute(
                select(Task)
                .options(
                    selectinload(Task.subtasks),
                    selectinload(Task.comments),
                    selectinload(Task.occurrences),
                )
                .where(*conds)
                .order_by(order_fn(col).nulls_last(), desc(priority_rank), desc(Task.created_at))
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
            .unique()
            .scalars()
            .all()
        )
        total_pages = math.ceil(total / page_size) if total else 0
        return PaginatedResponse(
            items=self._serialize_batch(user.id, rows),
            meta=PaginationMeta(page=page, page_size=page_size, total=total, total_pages=total_pages),
        )

    def get_task(self, user_id: UUID, task_id: UUID) -> TaskResponse:
        t = self._get_orm(user_id, task_id)
        return self._serialize_batch(user_id, [t])[0]

    def create_task(self, user: User, payload: TaskCreateRequest) -> TaskResponse:
        self._validate_refs(user.id, project_id=payload.project_id, category_id=payload.category_id)
        if payload.scheduled_start and payload.scheduled_end and ensure_utc(payload.scheduled_end) <= ensure_utc(payload.scheduled_start):  # type: ignore[operator]
            raise BadRequestError("Scheduled end must be after start.", code="invalid_schedule")

        now = _utcnow()
        task = Task(
            user_id=user.id,
            project_id=payload.project_id,
            category_id=payload.category_id,
            template_id=payload.template_id,
            title=payload.title.strip(),
            description=payload.description.strip() if payload.description else None,
            notes=payload.notes,
            status=payload.status,
            priority=payload.priority,
            due_at=ensure_utc(payload.due_at),
            scheduled_start=ensure_utc(payload.scheduled_start),
            scheduled_end=ensure_utc(payload.scheduled_end),
            reminder_at=ensure_utc(payload.reminder_at),
            estimated_minutes=payload.estimated_minutes,
            actual_minutes=payload.actual_minutes,
            is_recurring=payload.is_recurring,
            recurrence_frequency=payload.recurrence_frequency if payload.is_recurring else None,
            recurrence_interval=payload.recurrence_interval,
            recurrence_weekdays_json=payload.recurrence_weekdays if payload.is_recurring else None,
            recurrence_until=payload.recurrence_until if payload.is_recurring else None,
            completed_at=now if payload.status == "done" else None,
        )
        self.db.add(task)
        self.db.flush()

        for idx, sub_title in enumerate(payload.subtasks):
            clean = sub_title.strip()
            if clean:
                self.db.add(TaskSubtask(user_id=user.id, task_id=task.id, title=clean, sort_order=idx))

        for dep_id in dict.fromkeys(payload.depends_on_ids):
            self._get_orm(user.id, dep_id)
            if dep_id != task.id:
                self.db.add(TaskDependency(task_id=task.id, depends_on_task_id=dep_id, user_id=user.id))

        if task.is_recurring:
            self.db.refresh(task, attribute_names=["occurrences"])
            self._generate_occurrences(user, task)

        self.eng.log_activity(
            user_id=user.id,
            action="task.created",
            entity_type="task",
            entity_id=task.id,
            summary=f'Created task "{task.title}".',
        )
        self.db.commit()
        self.db.expire_all()
        return self.get_task(user.id, task.id)

    def update_task(self, user: User, task_id: UUID, payload: TaskUpdateRequest) -> TaskResponse:
        task = self._get_orm(user.id, task_id)
        old_status = task.status
        now = _utcnow()

        if payload.title is not None:
            task.title = payload.title.strip()
        if payload.description is not None:
            task.description = payload.description.strip() or None
        if payload.notes is not None:
            task.notes = payload.notes
        if payload.priority is not None:
            task.priority = payload.priority
        if payload.clear_project:
            task.project_id = None
        elif payload.project_id is not None:
            self._validate_refs(user.id, project_id=payload.project_id)
            task.project_id = payload.project_id
        if payload.clear_category:
            task.category_id = None
        elif payload.category_id is not None:
            self._validate_refs(user.id, category_id=payload.category_id)
            task.category_id = payload.category_id
        if payload.clear_due_at:
            task.due_at = None
        elif payload.due_at is not None:
            task.due_at = ensure_utc(payload.due_at)
        if payload.clear_schedule:
            task.scheduled_start = None
            task.scheduled_end = None
        else:
            if payload.scheduled_start is not None:
                task.scheduled_start = ensure_utc(payload.scheduled_start)
            if payload.scheduled_end is not None:
                task.scheduled_end = ensure_utc(payload.scheduled_end)
        if task.scheduled_start and task.scheduled_end and task.scheduled_end <= task.scheduled_start:
            raise BadRequestError("Scheduled end must be after start.", code="invalid_schedule")
        if payload.clear_reminder:
            task.reminder_at = None
        elif payload.reminder_at is not None:
            task.reminder_at = ensure_utc(payload.reminder_at)
        if payload.estimated_minutes is not None:
            task.estimated_minutes = payload.estimated_minutes
        if payload.actual_minutes is not None:
            task.actual_minutes = payload.actual_minutes
        if payload.sort_order is not None:
            task.sort_order = payload.sort_order
        if payload.is_recurring is not None:
            task.is_recurring = payload.is_recurring
        if payload.recurrence_frequency is not None:
            task.recurrence_frequency = payload.recurrence_frequency
        if payload.recurrence_interval is not None:
            task.recurrence_interval = payload.recurrence_interval
        if payload.recurrence_weekdays is not None:
            task.recurrence_weekdays_json = payload.recurrence_weekdays
        if payload.recurrence_until is not None:
            task.recurrence_until = payload.recurrence_until
        if payload.status is not None and payload.status != old_status:
            task.status = payload.status
            if payload.status == "done":
                task.completed_at = now
                self.eng.log_activity(
                    user_id=user.id,
                    action="task.completed",
                    entity_type="task",
                    entity_id=task.id,
                    summary=f'Completed task "{task.title}".',
                )
            elif old_status == "done":
                task.completed_at = None

        if task.is_recurring and task.recurrence_frequency:
            self._generate_occurrences(user, task)

        self.db.commit()
        self.db.expire_all()
        return self.get_task(user.id, task.id)

    def delete_task(self, user: User, task_id: UUID) -> None:
        task = self._get_orm(user.id, task_id)
        task.deleted_at = _utcnow()
        self.eng.log_activity(
            user_id=user.id,
            action="task.deleted",
            entity_type="task",
            entity_id=task.id,
            summary=f'Deleted task "{task.title}".',
        )
        self.db.commit()

    def duplicate_task(self, user: User, task_id: UUID) -> TaskResponse:
        src = self._get_orm(user.id, task_id)
        copy = Task(
            user_id=user.id,
            project_id=src.project_id,
            category_id=src.category_id,
            title=f"{src.title} (copy)"[:200],
            description=src.description,
            notes=src.notes,
            status="todo",
            priority=src.priority,
            estimated_minutes=src.estimated_minutes,
        )
        self.db.add(copy)
        self.db.flush()
        for idx, s in enumerate(src.subtasks):
            self.db.add(TaskSubtask(user_id=user.id, task_id=copy.id, title=s.title, sort_order=idx))
        self.eng.log_activity(
            user_id=user.id,
            action="task.duplicated",
            entity_type="task",
            entity_id=copy.id,
            summary=f'Duplicated task "{src.title}".',
        )
        self.db.commit()
        return self.get_task(user.id, copy.id)

    def bulk_update(self, user: User, payload: TaskBulkUpdateRequest) -> int:
        rows = list(
            self.db.execute(
                select(Task).where(
                    Task.user_id == user.id,
                    Task.deleted_at.is_(None),
                    Task.id.in_(payload.task_ids),
                )
            )
            .scalars()
            .all()
        )
        if payload.project_id is not None and not payload.clear_project:
            self._validate_refs(user.id, project_id=payload.project_id)
        now = _utcnow()
        for t in rows:
            if payload.status is not None:
                t.status = payload.status
                t.completed_at = now if payload.status == "done" else None
            if payload.priority is not None:
                t.priority = payload.priority
            if payload.clear_project:
                t.project_id = None
            elif payload.project_id is not None:
                t.project_id = payload.project_id
            if payload.clear_due_at:
                t.due_at = None
            elif payload.due_at is not None:
                t.due_at = ensure_utc(payload.due_at)
        self.db.commit()
        return len(rows)

    def bulk_delete(self, user: User, payload: TaskBulkDeleteRequest) -> int:
        rows = list(
            self.db.execute(
                select(Task).where(
                    Task.user_id == user.id,
                    Task.deleted_at.is_(None),
                    Task.id.in_(payload.task_ids),
                )
            )
            .scalars()
            .all()
        )
        now = _utcnow()
        for t in rows:
            t.deleted_at = now
        self.db.commit()
        return len(rows)

    def reorder(self, user: User, ordered_ids: list[UUID]) -> None:
        rows = {
            t.id: t
            for t in self.db.execute(
                select(Task).where(
                    Task.user_id == user.id, Task.deleted_at.is_(None), Task.id.in_(ordered_ids)
                )
            )
            .scalars()
            .all()
        }
        for idx, tid in enumerate(ordered_ids):
            if tid in rows:
                rows[tid].sort_order = idx
        self.db.commit()

    # Subtasks
    def add_subtask(self, user: User, task_id: UUID, payload: SubtaskCreateRequest) -> SubtaskResponse:
        task = self._get_orm(user.id, task_id)
        sub = TaskSubtask(
            user_id=user.id,
            task_id=task.id,
            title=payload.title.strip(),
            sort_order=payload.sort_order or len(task.subtasks),
        )
        self.db.add(sub)
        self.db.commit()
        self.db.refresh(sub)
        return SubtaskResponse(
            id=sub.id,
            task_id=sub.task_id,
            title=sub.title,
            is_completed=sub.is_completed,
            completed_at=sub.completed_at,
            sort_order=sub.sort_order,
        )

    def update_subtask(
        self, user: User, task_id: UUID, subtask_id: UUID, payload: SubtaskUpdateRequest
    ) -> SubtaskResponse:
        sub = self.db.execute(
            select(TaskSubtask).where(
                TaskSubtask.id == subtask_id,
                TaskSubtask.task_id == task_id,
                TaskSubtask.user_id == user.id,
            )
        ).scalar_one_or_none()
        if sub is None:
            raise NotFoundError("Subtask not found.")
        if payload.title is not None:
            sub.title = payload.title.strip()
        if payload.sort_order is not None:
            sub.sort_order = payload.sort_order
        if payload.is_completed is not None:
            sub.is_completed = payload.is_completed
            sub.completed_at = _utcnow() if payload.is_completed else None
        self.db.commit()
        self.db.refresh(sub)
        return SubtaskResponse(
            id=sub.id,
            task_id=sub.task_id,
            title=sub.title,
            is_completed=sub.is_completed,
            completed_at=sub.completed_at,
            sort_order=sub.sort_order,
        )

    def delete_subtask(self, user: User, task_id: UUID, subtask_id: UUID) -> None:
        sub = self.db.execute(
            select(TaskSubtask).where(
                TaskSubtask.id == subtask_id,
                TaskSubtask.task_id == task_id,
                TaskSubtask.user_id == user.id,
            )
        ).scalar_one_or_none()
        if sub is None:
            raise NotFoundError("Subtask not found.")
        self.db.delete(sub)
        self.db.commit()

    # Dependencies
    def add_dependency(self, user: User, task_id: UUID, depends_on_id: UUID) -> TaskResponse:
        self._get_orm(user.id, task_id)
        self._get_orm(user.id, depends_on_id)
        if self._has_dependency_cycle(user.id, task_id, depends_on_id):
            raise BadRequestError("Cannot add circular task dependency.", code="dependency_cycle")
        existing = self.db.execute(
            select(TaskDependency).where(
                TaskDependency.task_id == task_id,
                TaskDependency.depends_on_task_id == depends_on_id,
            )
        ).scalar_one_or_none()
        if existing is None:
            self.db.add(TaskDependency(task_id=task_id, depends_on_task_id=depends_on_id, user_id=user.id))
            self.db.commit()
        return self.get_task(user.id, task_id)

    def remove_dependency(self, user: User, task_id: UUID, depends_on_id: UUID) -> TaskResponse:
        dep = self.db.execute(
            select(TaskDependency).where(
                TaskDependency.task_id == task_id,
                TaskDependency.depends_on_task_id == depends_on_id,
                TaskDependency.user_id == user.id,
            )
        ).scalar_one_or_none()
        if dep is not None:
            self.db.delete(dep)
            self.db.commit()
        return self.get_task(user.id, task_id)

    # Comments
    def add_comment(self, user: User, task_id: UUID, payload: TaskCommentCreateRequest) -> TaskCommentResponse:
        self._get_orm(user.id, task_id)
        c = TaskComment(user_id=user.id, task_id=task_id, body=payload.body.strip())
        self.db.add(c)
        self.db.commit()
        self.db.refresh(c)
        return TaskCommentResponse(
            id=c.id, task_id=c.task_id, body=c.body, created_at=c.created_at, updated_at=c.updated_at
        )

    def delete_comment(self, user: User, task_id: UUID, comment_id: UUID) -> None:
        c = self.db.execute(
            select(TaskComment).where(
                TaskComment.id == comment_id,
                TaskComment.task_id == task_id,
                TaskComment.user_id == user.id,
            )
        ).scalar_one_or_none()
        if c is None:
            raise NotFoundError("Comment not found.")
        self.db.delete(c)
        self.db.commit()

    # Occurrence completion
    def toggle_occurrence(self, user: User, task_id: UUID, occurrence_id: UUID, done: bool) -> TaskOccurrenceResponse:
        occ = self.db.execute(
            select(TaskOccurrence).where(
                TaskOccurrence.id == occurrence_id,
                TaskOccurrence.task_id == task_id,
                TaskOccurrence.user_id == user.id,
            )
        ).scalar_one_or_none()
        if occ is None:
            raise NotFoundError("Task occurrence not found.")
        occ.status = "done" if done else "todo"
        occ.completed_at = _utcnow() if done else None
        self.db.commit()
        self.db.refresh(occ)
        return TaskOccurrenceResponse(
            id=occ.id,
            task_id=occ.task_id,
            occurrence_date=occ.occurrence_date,
            scheduled_start=occ.scheduled_start,
            scheduled_end=occ.scheduled_end,
            status=occ.status,
            completed_at=occ.completed_at,
        )

    # Templates
    def list_templates(self, user_id: UUID) -> list[TaskTemplateResponse]:
        rows = list(
            self.db.execute(
                select(TaskTemplate).where(TaskTemplate.user_id == user_id).order_by(TaskTemplate.created_at.desc())
            )
            .scalars()
            .all()
        )
        return [
            TaskTemplateResponse(
                id=t.id,
                name=t.name,
                title_template=t.title_template,
                description=t.description,
                notes=t.notes,
                priority=t.priority,  # type: ignore[arg-type]
                estimated_minutes=t.estimated_minutes,
                category_id=t.category_id,
                project_id=t.project_id,
                subtask_titles=list(t.subtask_titles_json or []),
                created_at=t.created_at,
            )
            for t in rows
        ]

    def create_template(self, user: User, payload: TaskTemplateCreateRequest) -> TaskTemplateResponse:
        self._validate_refs(user.id, project_id=payload.project_id, category_id=payload.category_id)
        tpl = TaskTemplate(
            user_id=user.id,
            name=payload.name.strip(),
            title_template=payload.title_template.strip(),
            description=payload.description,
            notes=payload.notes,
            priority=payload.priority,
            estimated_minutes=payload.estimated_minutes,
            category_id=payload.category_id,
            project_id=payload.project_id,
            subtask_titles_json=[s.strip() for s in payload.subtask_titles if s.strip()],
        )
        self.db.add(tpl)
        self.db.commit()
        self.db.refresh(tpl)
        return TaskTemplateResponse(
            id=tpl.id,
            name=tpl.name,
            title_template=tpl.title_template,
            description=tpl.description,
            notes=tpl.notes,
            priority=tpl.priority,  # type: ignore[arg-type]
            estimated_minutes=tpl.estimated_minutes,
            category_id=tpl.category_id,
            project_id=tpl.project_id,
            subtask_titles=list(tpl.subtask_titles_json or []),
            created_at=tpl.created_at,
        )

    def create_task_from_template(self, user: User, template_id: UUID) -> TaskResponse:
        tpl = self.db.execute(
            select(TaskTemplate).where(TaskTemplate.id == template_id, TaskTemplate.user_id == user.id)
        ).scalar_one_or_none()
        if tpl is None:
            raise NotFoundError("Template not found.")
        return self.create_task(
            user,
            TaskCreateRequest(
                title=tpl.title_template,
                description=tpl.description,
                notes=tpl.notes,
                priority=tpl.priority,  # type: ignore[arg-type]
                estimated_minutes=tpl.estimated_minutes,
                category_id=tpl.category_id,
                project_id=tpl.project_id,
                template_id=tpl.id,
                status="todo",
                subtasks=list(tpl.subtask_titles_json or []),
            ),
        )

    def delete_template(self, user_id: UUID, template_id: UUID) -> None:
        tpl = self.db.execute(
            select(TaskTemplate).where(TaskTemplate.id == template_id, TaskTemplate.user_id == user_id)
        ).scalar_one_or_none()
        if tpl is None:
            raise NotFoundError("Template not found.")
        self.db.delete(tpl)
        self.db.commit()

    # Saved Filters
    def list_saved_filters(self, user_id: UUID) -> list[SavedFilterResponse]:
        rows = list(
            self.db.execute(
                select(SavedFilter).where(SavedFilter.user_id == user_id).order_by(SavedFilter.created_at.desc())
            )
            .scalars()
            .all()
        )
        return [
            SavedFilterResponse(
                id=f.id,
                entity_type=f.entity_type,
                name=f.name,
                criteria_json=dict(f.criteria_json),
                created_at=f.created_at,
            )
            for f in rows
        ]

    def create_saved_filter(self, user_id: UUID, payload: SavedFilterCreateRequest) -> SavedFilterResponse:
        sf = SavedFilter(
            user_id=user_id,
            entity_type=payload.entity_type,
            name=payload.name.strip(),
            criteria_json=payload.criteria_json,
        )
        self.db.add(sf)
        self.db.commit()
        self.db.refresh(sf)
        return SavedFilterResponse(
            id=sf.id,
            entity_type=sf.entity_type,
            name=sf.name,
            criteria_json=dict(sf.criteria_json),
            created_at=sf.created_at,
        )

    def delete_saved_filter(self, user_id: UUID, filter_id: UUID) -> None:
        sf = self.db.execute(
            select(SavedFilter).where(SavedFilter.id == filter_id, SavedFilter.user_id == user_id)
        ).scalar_one_or_none()
        if sf is None:
            raise NotFoundError("Saved filter not found.")
        self.db.delete(sf)
        self.db.commit()
