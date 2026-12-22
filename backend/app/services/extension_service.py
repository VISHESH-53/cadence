"""Service layer for Chrome extension sync tokens, screen time analytics, and auto-completion rules."""

from __future__ import annotations

import re
from collections import defaultdict
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any
from urllib.parse import urlparse
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import BadRequestError, NotFoundError, UnauthorizedError
from app.core.security import generate_opaque_token, hash_token
from app.core.timezone_utils import user_today
from app.models.extension import (
    AutomationEvent,
    AutomationRule,
    ExtensionToken,
    ScreenTimeEntry,
)
from app.models.habit import Habit, HabitLog
from app.models.task import Task
from app.models.tracker import Tracker
from app.models.user import User
from app.schemas.extension import (
    AutomationEventResponse,
    AutomationRuleCreateRequest,
    AutomationRuleResponse,
    AutomationRuleUpdateRequest,
    DomainBreakdownItem,
    DomainCategoryUpdateRequest,
    ExtensionEventRequest,
    ExtensionHeartbeatRequest,
    ExtensionSyncResultResponse,
    ExtensionSyncStatusResponse,
    ExtensionTokenCreatedResponse,
    ExtensionTokenResponse,
    ScreenTimeDailyPoint,
    ScreenTimeDailyViewResponse,
    ScreenTimeSummaryResponse,
    ScreenTimeWeekDayPoint,
)
from app.schemas.productivity import HabitLogRequest
from app.schemas.tracker import ProgressCreateRequest
from app.services.engagement_service import EngagementService
from app.services.habit_goal_service import HabitService
from app.services.tracker_service import TrackerService

_DOMAIN_RE = re.compile(r"^[a-z0-9](?:[a-z0-9.-]{0,157}[a-z0-9])?$")

_PRODUCTIVE_DOMAINS = (
    "leetcode.com",
    "github.com",
    "gitlab.com",
    "stackoverflow.com",
    "stackexchange.com",
    "docs.python.org",
    "developer.mozilla.org",
    "coursera.org",
    "udemy.com",
    "edx.org",
    "nptel.ac.in",
    "khanacademy.org",
    "arxiv.org",
    "scholar.google.com",
    "kaggle.com",
    "geeksforgeeks.org",
    "neetcode.io",
    "codeforces.com",
    "hackerrank.com",
    "notion.so",
    "linear.app",
    "figma.com",
    "cadence-roan-delta.vercel.app",
)

_DISTRACTING_DOMAINS = (
    "youtube.com",
    "instagram.com",
    "tiktok.com",
    "x.com",
    "twitter.com",
    "reddit.com",
    "facebook.com",
    "netflix.com",
    "primevideo.com",
    "hotstar.com",
    "twitch.tv",
    "discord.com",
    "snapchat.com",
)


def _utcnow() -> datetime:
    return datetime.now(UTC)


def normalize_domain(raw: str) -> str | None:
    """Normalize a hostname safely (strips scheme, path, port, and leading www.)."""
    s = (raw or "").strip().lower()
    if not s:
        return None
    if "://" in s:
        host = urlparse(s).hostname or ""
    else:
        host = s.split("/", 1)[0].split("?", 1)[0].split(":", 1)[0]
    host = host.strip(".")
    if host.startswith("www."):
        host = host[4:]
    if not host or "." not in host or not _DOMAIN_RE.match(host):
        return None
    return host[:160]


def classify_domain(domain: str) -> str:
    if any(domain == d or domain.endswith(f".{d}") for d in _PRODUCTIVE_DOMAINS):
        return "productive"
    if any(domain == d or domain.endswith(f".{d}") for d in _DISTRACTING_DOMAINS):
        return "distracting"
    return "neutral"


def _matches_domain(domain: str | None, pattern: str | None) -> bool:
    if not pattern:
        return True
    if not domain:
        return False
    norm_pat = normalize_domain(pattern) or pattern.strip().lower()
    return domain == norm_pat or domain.endswith(f".{norm_pat}") or norm_pat in domain


def _matches_keywords(haystack: str, keyword_filter: str | None) -> bool:
    if not keyword_filter or not keyword_filter.strip():
        return True
    terms = [t.strip().lower() for t in keyword_filter.split(",") if t.strip()]
    if not terms:
        return True
    low = haystack.lower()
    return any(term in low for term in terms)


def _serialize_token(t: ExtensionToken) -> ExtensionTokenResponse:
    return ExtensionTokenResponse(
        id=t.id,
        label=t.label,
        token_prefix=t.token_prefix,
        last_used_at=t.last_used_at,
        revoked_at=t.revoked_at,
        created_at=t.created_at,
    )


def _serialize_event(ev: AutomationEvent) -> AutomationEventResponse:
    return AutomationEventResponse(
        id=ev.id,
        rule_id=ev.rule_id,
        trigger_type=ev.trigger_type,
        external_ref=ev.external_ref,
        event_date=ev.event_date,
        title=ev.title,
        status=ev.status,
        applied_entity_type=ev.applied_entity_type,
        applied_entity_id=ev.applied_entity_id,
        metadata_json=ev.metadata_json or {},
        created_at=ev.created_at,
    )


class ExtensionService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.eng = EngagementService(db)

    # --- Token Management ---
    def authenticate_token(self, raw_token: str | None) -> User:
        if not raw_token or not raw_token.startswith("cad_ext_"):
            raise UnauthorizedError("Invalid extension sync token.", code="invalid_extension_token")
        digest = hash_token(raw_token.strip())
        tok = self.db.execute(
            select(ExtensionToken).where(
                ExtensionToken.token_hash == digest,
                ExtensionToken.revoked_at.is_(None),
            )
        ).scalar_one_or_none()
        if tok is None:
            raise UnauthorizedError("Extension token is invalid or revoked.", code="invalid_extension_token")
        user = (
            self.db.execute(
                select(User).options(selectinload(User.profile)).where(User.id == tok.user_id, User.is_active.is_(True))
            )
            .scalar_one_or_none()
        )
        if user is None:
            raise UnauthorizedError("Account is unavailable.", code="account_inactive")
        tok.last_used_at = _utcnow()
        self.db.commit()
        return user

    def list_tokens(self, user: User) -> list[ExtensionTokenResponse]:
        rows = list(
            self.db.execute(
                select(ExtensionToken)
                .where(ExtensionToken.user_id == user.id)
                .order_by(ExtensionToken.created_at.desc())
            )
            .scalars()
            .all()
        )
        return [_serialize_token(r) for r in rows]

    def create_token(self, user: User, label: str) -> ExtensionTokenCreatedResponse:
        active_count = int(
            self.db.execute(
                select(func.count(ExtensionToken.id)).where(
                    ExtensionToken.user_id == user.id,
                    ExtensionToken.revoked_at.is_(None),
                )
            ).scalar()
            or 0
        )
        if active_count >= 10:
            raise BadRequestError("Maximum of 10 active extension tokens allowed.", code="token_limit_reached")
        raw = f"cad_ext_{generate_opaque_token(32)}"
        tok = ExtensionToken(
            user_id=user.id,
            label=label.strip(),
            token_prefix=raw[:14],
            token_hash=hash_token(raw),
        )
        self.db.add(tok)
        self.eng.log_activity(
            user_id=user.id,
            action="extension.token_created",
            entity_type="extension_token",
            entity_id=tok.id,
            summary=f'Created browser extension sync token "{tok.label}".',
        )
        self.db.commit()
        self.db.refresh(tok)
        base = _serialize_token(tok)
        return ExtensionTokenCreatedResponse(**base.model_dump(), raw_token=raw)

    def revoke_token(self, user: User, token_id: UUID) -> None:
        tok = self.db.execute(
            select(ExtensionToken).where(
                ExtensionToken.id == token_id, ExtensionToken.user_id == user.id
            )
        ).scalar_one_or_none()
        if tok is None:
            raise NotFoundError("Extension token not found.")
        if tok.revoked_at is None:
            tok.revoked_at = _utcnow()
            self.eng.log_activity(
                user_id=user.id,
                action="extension.token_revoked",
                entity_type="extension_token",
                entity_id=tok.id,
                summary=f'Revoked browser extension sync token "{tok.label}".',
            )
            self.db.commit()

    # --- Target Validation & Labels ---
    def _resolve_target_label(self, user_id: UUID, target_type: str, target_id: UUID) -> str | None:
        if target_type == "habit":
            row = self.db.execute(
                select(Habit.name).where(
                    Habit.id == target_id, Habit.user_id == user_id, Habit.deleted_at.is_(None)
                )
            ).scalar_one_or_none()
            return row
        if target_type == "task":
            row = self.db.execute(
                select(Task.title).where(
                    Task.id == target_id, Task.user_id == user_id, Task.deleted_at.is_(None)
                )
            ).scalar_one_or_none()
            return row
        if target_type == "tracker":
            row = self.db.execute(
                select(Tracker.title).where(
                    Tracker.id == target_id, Tracker.user_id == user_id, Tracker.deleted_at.is_(None)
                )
            ).scalar_one_or_none()
            return row
        return None

    def _serialize_rule(self, r: AutomationRule) -> AutomationRuleResponse:
        return AutomationRuleResponse(
            id=r.id,
            name=r.name,
            trigger_type=r.trigger_type,  # type: ignore[arg-type]
            domain_filter=r.domain_filter,
            keyword_filter=r.keyword_filter,
            threshold_minutes=r.threshold_minutes,
            target_type=r.target_type,  # type: ignore[arg-type]
            target_id=r.target_id,
            target_label=self._resolve_target_label(r.user_id, r.target_type, r.target_id),
            increment_value=float(r.increment_value),
            auto_apply=r.auto_apply,
            enabled=r.enabled,
            created_at=r.created_at,
            updated_at=r.updated_at,
        )

    # --- Rules CRUD ---
    def list_rules(self, user: User) -> list[AutomationRuleResponse]:
        rows = list(
            self.db.execute(
                select(AutomationRule)
                .where(AutomationRule.user_id == user.id)
                .order_by(AutomationRule.created_at.desc())
            )
            .scalars()
            .all()
        )
        return [self._serialize_rule(r) for r in rows]

    def create_rule(self, user: User, payload: AutomationRuleCreateRequest) -> AutomationRuleResponse:
        if self._resolve_target_label(user.id, payload.target_type, payload.target_id) is None:
            raise BadRequestError(
                f"Selected {payload.target_type} does not exist or is deleted.",
                code="invalid_rule_target",
            )
        domain_filter = None
        if payload.domain_filter and payload.domain_filter.strip():
            domain_filter = normalize_domain(payload.domain_filter) or payload.domain_filter.strip().lower()[:160]
        rule = AutomationRule(
            user_id=user.id,
            name=payload.name.strip(),
            trigger_type=payload.trigger_type,
            domain_filter=domain_filter,
            keyword_filter=payload.keyword_filter.strip() if payload.keyword_filter else None,
            threshold_minutes=payload.threshold_minutes,
            target_type=payload.target_type,
            target_id=payload.target_id,
            increment_value=payload.increment_value,
            auto_apply=payload.auto_apply,
            enabled=payload.enabled,
        )
        self.db.add(rule)
        self.db.commit()
        self.db.refresh(rule)
        return self._serialize_rule(rule)

    def update_rule(
        self, user: User, rule_id: UUID, payload: AutomationRuleUpdateRequest
    ) -> AutomationRuleResponse:
        rule = self.db.execute(
            select(AutomationRule).where(AutomationRule.id == rule_id, AutomationRule.user_id == user.id)
        ).scalar_one_or_none()
        if rule is None:
            raise NotFoundError("Automation rule not found.")
        data = payload.model_dump(exclude_unset=True)
        if "domain_filter" in data:
            val = data["domain_filter"]
            data["domain_filter"] = (normalize_domain(val) or val.strip().lower()[:160]) if val and val.strip() else None
        if "keyword_filter" in data and data["keyword_filter"] is not None:
            data["keyword_filter"] = data["keyword_filter"].strip() or None
        if "name" in data and data["name"] is not None:
            data["name"] = data["name"].strip()
        for k, v in data.items():
            setattr(rule, k, v)
        self.db.commit()
        self.db.refresh(rule)
        return self._serialize_rule(rule)

    def delete_rule(self, user: User, rule_id: UUID) -> None:
        rule = self.db.execute(
            select(AutomationRule).where(AutomationRule.id == rule_id, AutomationRule.user_id == user.id)
        ).scalar_one_or_none()
        if rule is None:
            raise NotFoundError("Automation rule not found.")
        self.db.delete(rule)
        self.db.commit()

    # --- Applying & Undoing Matched Rules ---
    def _apply_rule_to_target(
        self,
        user: User,
        rule: AutomationRule,
        ev: AutomationEvent,
    ) -> bool:
        target_label = self._resolve_target_label(user.id, rule.target_type, rule.target_id)
        if target_label is None:
            return False

        if rule.target_type == "habit":
            habit = self.db.execute(
                select(Habit).where(Habit.id == rule.target_id, Habit.user_id == user.id, Habit.deleted_at.is_(None))
            ).scalar_one_or_none()
            if habit is None:
                return False
            existing = self.db.execute(
                select(HabitLog).where(
                    HabitLog.habit_id == habit.id,
                    HabitLog.user_id == user.id,
                    HabitLog.log_date == ev.event_date,
                )
            ).scalar_one_or_none()
            ev.previous_state_json = {
                "had_log": existing is not None,
                "value": float(existing.value) if existing else 0.0,
                "completed": bool(existing.completed) if existing else False,
                "is_freeze": bool(existing.is_freeze) if existing else False,
                "note": existing.note if existing else None,
            }
            ev.applied_entity_type = "habit"
            ev.applied_entity_id = habit.id
            ev_date = ev.event_date
            ev_title = ev.title[:120]
            new_val = (Decimal(str(existing.value)) if existing else Decimal("0")) + Decimal(str(rule.increment_value))
            is_done = True if habit.tracking_type == "boolean" else (new_val >= habit.target_value)
            self.db.flush()
            HabitService(self.db).log_habit(
                user,
                habit.id,
                HabitLogRequest(
                    log_date=ev_date,
                    value=Decimal("1.00") if habit.tracking_type == "boolean" else new_val,
                    completed=is_done,
                    note=f"Auto-logged: {ev_title}",
                ),
            )
            return True

        if rule.target_type == "task":
            task = self.db.execute(
                select(Task).where(Task.id == rule.target_id, Task.user_id == user.id, Task.deleted_at.is_(None))
            ).scalar_one_or_none()
            if task is None:
                return False
            ev.previous_state_json = {
                "status": task.status,
                "completed_at": task.completed_at.isoformat() if task.completed_at else None,
            }
            task.status = "done"
            task.completed_at = _utcnow()
            self.eng.log_activity(
                user_id=user.id,
                action="task.auto_completed",
                entity_type="task",
                entity_id=task.id,
                summary=f'Auto-completed task "{task.title}" via {ev.trigger_type}.',
            )
            ev.applied_entity_type = "task"
            ev.applied_entity_id = task.id
            return True

        if rule.target_type == "tracker":
            entry, _tracker = TrackerService(self.db).log_progress(
                user,
                rule.target_id,
                ProgressCreateRequest(
                    mode="increment",
                    value=Decimal(str(rule.increment_value)),
                    note=f"Auto-logged from Chrome extension: {ev.title[:140]}",
                    entry_date=ev.event_date,
                ),
            )
            ev.applied_entity_type = "tracker"
            ev.applied_entity_id = rule.target_id
            ev.applied_progress_entry_id = entry.id
            return True

        return False

    def _create_or_skip_event(
        self,
        user: User,
        rule: AutomationRule,
        *,
        external_ref: str,
        event_date: date,
        title: str,
        metadata: dict[str, Any],
    ) -> tuple[str, AutomationEvent | None]:
        ref = external_ref[:200]
        exists = self.db.execute(
            select(AutomationEvent.id).where(
                AutomationEvent.user_id == user.id,
                AutomationEvent.rule_id == rule.id,
                AutomationEvent.external_ref == ref,
                AutomationEvent.event_date == event_date,
            )
        ).scalar_one_or_none()
        if exists is not None:
            return "duplicate", None

        ev = AutomationEvent(
            user_id=user.id,
            rule_id=rule.id,
            trigger_type=rule.trigger_type,
            external_ref=ref,
            event_date=event_date,
            title=title[:200],
            metadata_json=metadata,
            status="pending",
            previous_state_json={},
        )
        self.db.add(ev)
        self.db.flush()

        if rule.auto_apply:
            ok = self._apply_rule_to_target(user, rule, ev)
            ev.status = "applied" if ok else "rejected"
            self.db.commit()
            self.db.refresh(ev)
            return ("applied" if ok else "rejected"), ev

        self.db.commit()
        self.db.refresh(ev)
        return "pending", ev

    # --- Extension Sync Endpoints ---
    def get_sync_status(self, user: User) -> ExtensionSyncStatusResponse:
        tz_name = user.profile.timezone if user.profile else "UTC"
        today = user_today(tz_name)
        rows = list(
            self.db.execute(
                select(ScreenTimeEntry)
                .where(ScreenTimeEntry.user_id == user.id, ScreenTimeEntry.entry_date == today)
                .order_by(ScreenTimeEntry.seconds_active.desc())
            )
            .scalars()
            .all()
        )
        active_rules = int(
            self.db.execute(
                select(func.count(AutomationRule.id)).where(
                    AutomationRule.user_id == user.id, AutomationRule.enabled.is_(True)
                )
            ).scalar()
            or 0
        )
        total_sec = sum(r.seconds_active for r in rows)
        prod_sec = sum(r.seconds_active for r in rows if r.category == "productive")
        return ExtensionSyncStatusResponse(
            connected=True,
            user_name=user.profile.full_name if user.profile else user.email.split("@")[0],
            timezone=tz_name,
            active_rules=active_rules,
            today_seconds=total_sec,
            today_productive_seconds=prod_sec,
            today_top_domains=[
                DomainBreakdownItem(
                    domain=r.domain,
                    category=r.category,  # type: ignore[arg-type]
                    seconds_active=r.seconds_active,
                    minutes_active=round(r.seconds_active / 60.0, 1),
                )
                for r in rows[:6]
            ],
        )

    def record_heartbeat(
        self, user: User, payload: ExtensionHeartbeatRequest
    ) -> ExtensionSyncResultResponse:
        tz_name = user.profile.timezone if user.profile else "UTC"
        entry_date = payload.entry_date or user_today(tz_name)
        updated_domains: dict[str, int] = {}

        for item in payload.entries:
            domain = normalize_domain(item.domain)
            if not domain:
                continue
            category = item.category or classify_domain(domain)
            existing = self.db.execute(
                select(ScreenTimeEntry).where(
                    ScreenTimeEntry.user_id == user.id,
                    ScreenTimeEntry.entry_date == entry_date,
                    ScreenTimeEntry.domain == domain,
                )
            ).scalar_one_or_none()
            if existing:
                existing.seconds_active += item.seconds
                updated_domains[domain] = existing.seconds_active
            else:
                row = ScreenTimeEntry(
                    user_id=user.id,
                    entry_date=entry_date,
                    domain=domain,
                    category=category,
                    seconds_active=item.seconds,
                )
                self.db.add(row)
                updated_domains[domain] = item.seconds
        self.db.commit()

        # Check domain_minutes automation rules
        result = ExtensionSyncResultResponse(recorded_domains=len(updated_domains))
        if not updated_domains:
            return result

        rules = list(
            self.db.execute(
                select(AutomationRule).where(
                    AutomationRule.user_id == user.id,
                    AutomationRule.enabled.is_(True),
                    AutomationRule.trigger_type == "domain_minutes",
                )
            )
            .scalars()
            .all()
        )
        for rule in rules:
            threshold_sec = max(60, rule.threshold_minutes * 60)
            for dom, total_sec in updated_domains.items():
                if _matches_domain(dom, rule.domain_filter) and total_sec >= threshold_sec:
                    result.matched_rules += 1
                    outcome, ev = self._create_or_skip_event(
                        user,
                        rule,
                        external_ref=f"domain:{dom}",
                        event_date=entry_date,
                        title=f"{round(total_sec / 60)} min on {dom}",
                        metadata={"domain": dom, "seconds_active": total_sec},
                    )
                    if outcome == "duplicate":
                        result.skipped_duplicates += 1
                    elif outcome == "applied" and ev:
                        result.applied += 1
                        result.events.append(_serialize_event(ev))
                    elif outcome == "pending" and ev:
                        result.pending += 1
                        result.events.append(_serialize_event(ev))
                    break
        return result

    def record_event(self, user: User, payload: ExtensionEventRequest) -> ExtensionSyncResultResponse:
        tz_name = user.profile.timezone if user.profile else "UTC"
        event_date = user_today(tz_name)
        domain = normalize_domain(payload.domain or "") if payload.domain else None
        haystack = f"{payload.title} {payload.channel or ''} {payload.external_ref}"

        rules = list(
            self.db.execute(
                select(AutomationRule).where(
                    AutomationRule.user_id == user.id,
                    AutomationRule.enabled.is_(True),
                    AutomationRule.trigger_type == payload.trigger_type,
                )
            )
            .scalars()
            .all()
        )

        result = ExtensionSyncResultResponse()
        for rule in rules:
            if not _matches_domain(domain, rule.domain_filter):
                continue
            if not _matches_keywords(haystack, rule.keyword_filter):
                continue
            if (
                payload.trigger_type == "video_completed"
                and rule.threshold_minutes > 0
                and payload.duration_watched_seconds < rule.threshold_minutes * 60
            ):
                continue
            result.matched_rules += 1
            outcome, ev = self._create_or_skip_event(
                user,
                rule,
                external_ref=payload.external_ref,
                event_date=event_date,
                title=payload.title,
                metadata={
                    "domain": domain,
                    "channel": payload.channel,
                    "duration_watched_seconds": payload.duration_watched_seconds,
                    "completion_pct": payload.completion_pct,
                    **payload.metadata,
                },
            )
            if outcome == "duplicate":
                result.skipped_duplicates += 1
            elif outcome == "applied" and ev:
                result.applied += 1
                result.events.append(_serialize_event(ev))
            elif outcome == "pending" and ev:
                result.pending += 1
                result.events.append(_serialize_event(ev))
        return result

    # --- Event Log, Approval & Undo ---
    def list_events(self, user: User, limit: int = 25) -> list[AutomationEventResponse]:
        rows = list(
            self.db.execute(
                select(AutomationEvent)
                .where(AutomationEvent.user_id == user.id)
                .order_by(AutomationEvent.created_at.desc())
                .limit(min(max(limit, 1), 100))
            )
            .scalars()
            .all()
        )
        return [_serialize_event(r) for r in rows]

    def approve_event(self, user: User, event_id: UUID) -> AutomationEventResponse:
        ev = self.db.execute(
            select(AutomationEvent).where(AutomationEvent.id == event_id, AutomationEvent.user_id == user.id)
        ).scalar_one_or_none()
        if ev is None:
            raise NotFoundError("Automation event not found.")
        if ev.status != "pending":
            raise BadRequestError("Only pending events can be approved.", code="invalid_event_state")
        if ev.rule_id is None:
            raise BadRequestError("Associated rule no longer exists.", code="rule_missing")
        rule = self.db.execute(
            select(AutomationRule).where(AutomationRule.id == ev.rule_id, AutomationRule.user_id == user.id)
        ).scalar_one_or_none()
        if rule is None:
            raise BadRequestError("Associated rule no longer exists.", code="rule_missing")
        ok = self._apply_rule_to_target(user, rule, ev)
        if not ok:
            raise BadRequestError("Target item no longer exists.", code="target_missing")
        ev.status = "applied"
        self.db.commit()
        self.db.refresh(ev)
        return _serialize_event(ev)

    def undo_event(self, user: User, event_id: UUID) -> AutomationEventResponse:
        ev = self.db.execute(
            select(AutomationEvent).where(AutomationEvent.id == event_id, AutomationEvent.user_id == user.id)
        ).scalar_one_or_none()
        if ev is None:
            raise NotFoundError("Automation event not found.")
        if ev.status != "applied":
            raise BadRequestError("Only applied events can be undone.", code="invalid_event_state")

        if ev.applied_entity_type == "tracker" and ev.applied_entity_id and ev.applied_progress_entry_id:
            try:
                TrackerService(self.db).delete_progress_entry(
                    user, ev.applied_entity_id, ev.applied_progress_entry_id
                )
            except NotFoundError:
                pass
        elif ev.applied_entity_type == "habit" and ev.applied_entity_id:
            prev = ev.previous_state_json or {}
            log = self.db.execute(
                select(HabitLog).where(
                    HabitLog.habit_id == ev.applied_entity_id,
                    HabitLog.user_id == user.id,
                    HabitLog.log_date == ev.event_date,
                )
            ).scalar_one_or_none()
            if log is not None:
                if prev.get("had_log"):
                    log.value = Decimal(str(prev.get("value", 0)))
                    log.completed = bool(prev.get("completed", False))
                    log.is_freeze = bool(prev.get("is_freeze", False))
                    log.note = prev.get("note")
                else:
                    self.db.delete(log)
        elif ev.applied_entity_type == "task" and ev.applied_entity_id:
            prev = ev.previous_state_json or {}
            task = self.db.execute(
                select(Task).where(Task.id == ev.applied_entity_id, Task.user_id == user.id)
            ).scalar_one_or_none()
            if task is not None:
                task.status = str(prev.get("status") or "todo")
                comp = prev.get("completed_at")
                task.completed_at = datetime.fromisoformat(comp) if comp else None

        ev.status = "undone"
        self.db.commit()
        self.db.refresh(ev)
        return _serialize_event(ev)

    # --- Screen Time Summary for Analytics ---
    def get_summary(self, user: User, days: int = 7) -> ScreenTimeSummaryResponse:
        window = min(max(days, 1), 90)
        tz_name = user.profile.timezone if user.profile else "UTC"
        today = user_today(tz_name)
        start = today - timedelta(days=window - 1)

        rows = list(
            self.db.execute(
                select(ScreenTimeEntry).where(
                    ScreenTimeEntry.user_id == user.id,
                    ScreenTimeEntry.entry_date >= start,
                    ScreenTimeEntry.entry_date <= today,
                )
            )
            .scalars()
            .all()
        )
        domain_totals: dict[str, dict[str, Any]] = {}
        day_buckets: dict[date, dict[str, int]] = defaultdict(
            lambda: {"productive": 0, "neutral": 0, "distracting": 0}
        )
        prod = neut = dist = 0
        for r in rows:
            day_buckets[r.entry_date][r.category] += r.seconds_active
            if r.category == "productive":
                prod += r.seconds_active
            elif r.category == "distracting":
                dist += r.seconds_active
            else:
                neut += r.seconds_active
            cur = domain_totals.setdefault(r.domain, {"category": r.category, "seconds": 0})
            cur["seconds"] += r.seconds_active

        total = prod + neut + dist
        focus_ratio = round((prod / total) * 100.0, 1) if total > 0 else 0.0
        top_domains = [
            DomainBreakdownItem(
                domain=dom,
                category=info["category"],
                seconds_active=info["seconds"],
                minutes_active=round(info["seconds"] / 60.0, 1),
            )
            for dom, info in sorted(domain_totals.items(), key=lambda x: x[1]["seconds"], reverse=True)[:12]
        ]
        daily_series = []
        for offset in range(window):
            d = start + timedelta(days=offset)
            b = day_buckets[d]
            p_m = round(b["productive"] / 60.0, 1)
            n_m = round(b["neutral"] / 60.0, 1)
            x_m = round(b["distracting"] / 60.0, 1)
            daily_series.append(
                ScreenTimeDailyPoint(
                    date=d,
                    label=d.strftime("%b %d"),
                    productive_minutes=p_m,
                    neutral_minutes=n_m,
                    distracting_minutes=x_m,
                    total_minutes=round(p_m + n_m + x_m, 1),
                )
            )
        return ScreenTimeSummaryResponse(
            days=window,
            total_seconds=total,
            productive_seconds=prod,
            neutral_seconds=neut,
            distracting_seconds=dist,
            focus_ratio_pct=focus_ratio,
            top_domains=top_domains,
            daily_series=daily_series,
            recent_events=self.list_events(user, limit=15),
        )

    def get_daily_view(self, user: User, target_date: date | None = None) -> ScreenTimeDailyViewResponse:
        tz_name = user.profile.timezone if user.profile else "UTC"
        today = user_today(tz_name)
        day = target_date or today
        prev_day = day - timedelta(days=1)

        strip_end = today if (today - timedelta(days=6)) <= day <= today else day
        strip_start = strip_end - timedelta(days=6)
        query_start = min(strip_start, prev_day)
        query_end = max(strip_end, day)

        rows = list(
            self.db.execute(
                select(ScreenTimeEntry).where(
                    ScreenTimeEntry.user_id == user.id,
                    ScreenTimeEntry.entry_date >= query_start,
                    ScreenTimeEntry.entry_date <= query_end,
                )
            )
            .scalars()
            .all()
        )
        day_rows = [r for r in rows if r.entry_date == day]
        prev_total = sum(r.seconds_active for r in rows if r.entry_date == prev_day)

        prod = sum(r.seconds_active for r in day_rows if r.category == "productive")
        neut = sum(r.seconds_active for r in day_rows if r.category == "neutral")
        dist = sum(r.seconds_active for r in day_rows if r.category == "distracting")
        total = prod + neut + dist
        focus_ratio = round((prod / total) * 100.0, 1) if total > 0 else 0.0

        day_rows.sort(key=lambda r: r.seconds_active, reverse=True)
        domains = [
            DomainBreakdownItem(
                domain=r.domain,
                category=r.category,  # type: ignore[arg-type]
                seconds_active=r.seconds_active,
                minutes_active=round(r.seconds_active / 60.0, 1),
                share_pct=round((r.seconds_active / total) * 100.0, 1) if total > 0 else 0.0,
            )
            for r in day_rows
        ]

        buckets: dict[date, dict[str, int]] = defaultdict(
            lambda: {"productive": 0, "neutral": 0, "distracting": 0}
        )
        for r in rows:
            if strip_start <= r.entry_date <= strip_end:
                buckets[r.entry_date][r.category] += r.seconds_active

        week_strip: list[ScreenTimeWeekDayPoint] = []
        for offset in range(7):
            d = strip_start + timedelta(days=offset)
            b = buckets[d]
            tot_d = b["productive"] + b["neutral"] + b["distracting"]
            week_strip.append(
                ScreenTimeWeekDayPoint(
                    date=d,
                    weekday_short=d.strftime("%a"),
                    day_num=d.day,
                    total_seconds=tot_d,
                    total_minutes=round(tot_d / 60.0, 1),
                    productive_minutes=round(b["productive"] / 60.0, 1),
                    neutral_minutes=round(b["neutral"] / 60.0, 1),
                    distracting_minutes=round(b["distracting"] / 60.0, 1),
                )
            )

        events = list(
            self.db.execute(
                select(AutomationEvent)
                .where(
                    AutomationEvent.user_id == user.id,
                    AutomationEvent.event_date == day,
                )
                .order_by(AutomationEvent.created_at.desc())
                .limit(30)
            )
            .scalars()
            .all()
        )
        return ScreenTimeDailyViewResponse(
            date=day,
            today=today,
            total_seconds=total,
            productive_seconds=prod,
            neutral_seconds=neut,
            distracting_seconds=dist,
            focus_ratio_pct=focus_ratio,
            prev_day_total_seconds=prev_total,
            domains=domains,
            week_strip=week_strip,
            events=[_serialize_event(ev) for ev in events],
        )

    def update_domain_category(self, user: User, payload: DomainCategoryUpdateRequest) -> dict[str, Any]:
        domain = normalize_domain(payload.domain)
        if not domain:
            raise BadRequestError("Invalid domain name.", code="invalid_domain")
        rows = list(
            self.db.execute(
                select(ScreenTimeEntry).where(
                    ScreenTimeEntry.user_id == user.id,
                    ScreenTimeEntry.domain == domain,
                )
            )
            .scalars()
            .all()
        )
        for r in rows:
            r.category = payload.category
        self.db.commit()
        return {"domain": domain, "category": payload.category, "updated_rows": len(rows)}
