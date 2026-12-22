"""Export all ORM models so Alembic metadata discovers every table."""

from app.core.database import Base
from app.models.ai_lifeos import (
    AIConversation,
    AIDailyPlan,
    AIMemory,
    AIMessage,
    AIPlanChange,
    AIProfile,
    AIReview,
    AIScheduleBlock,
    AIUsageLog,
    UserSavedLocation,
    UserTravelPlan,
)
from app.models.calendar import CalendarEvent, CalendarRecurrenceRule
from app.models.engagement import ActivityLog, Notification
from app.models.extension import (
    AutomationEvent,
    AutomationRule,
    ExtensionToken,
    ScreenTimeEntry,
)
from app.models.goal import (
    Goal,
    GoalHabitLink,
    GoalMilestone,
    GoalProgressEntry,
    GoalTaskLink,
)
from app.models.habit import Habit, HabitLog
from app.models.integrations import (
    GoogleCalendarConnection,
    PushSubscription,
    SharedProgressLink,
)
from app.models.planner import DailyNote, DailyPlan, DailyPriority, FocusSession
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
from app.models.tracker import (
    ProgressEntry,
    Tracker,
    TrackerCategory,
    TrackerTag,
    TrackerTagRelation,
)
from app.models.user import (
    EmailVerificationToken,
    PasswordResetToken,
    User,
    UserPreference,
    UserProfile,
    UserSession,
)

__all__ = [
    "Base",
    "User",
    "UserProfile",
    "UserPreference",
    "UserSession",
    "PasswordResetToken",
    "EmailVerificationToken",
    "TrackerCategory",
    "TrackerTag",
    "TrackerTagRelation",
    "Tracker",
    "ProgressEntry",
    "ActivityLog",
    "Notification",
    "Project",
    "ProjectMilestone",
    "TaskTemplate",
    "Task",
    "TaskSubtask",
    "TaskDependency",
    "TaskComment",
    "TaskOccurrence",
    "SavedFilter",
    "Habit",
    "HabitLog",
    "Goal",
    "GoalMilestone",
    "GoalProgressEntry",
    "GoalTaskLink",
    "GoalHabitLink",
    "CalendarRecurrenceRule",
    "CalendarEvent",
    "DailyPlan",
    "DailyPriority",
    "DailyNote",
    "FocusSession",
    "AIProfile",
    "AIMemory",
    "AIConversation",
    "AIMessage",
    "UserSavedLocation",
    "UserTravelPlan",
    "AIDailyPlan",
    "AIScheduleBlock",
    "AIPlanChange",
    "AIReview",
    "AIUsageLog",
    "GoogleCalendarConnection",
    "PushSubscription",
    "SharedProgressLink",
    "ExtensionToken",
    "ScreenTimeEntry",
    "AutomationRule",
    "AutomationEvent",
]
