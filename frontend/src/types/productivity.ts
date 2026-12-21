import type { ColorToken, TrackerPriority } from "@/types/api";

export type TaskStatus = "inbox" | "todo" | "in_progress" | "blocked" | "done";
export type ProjectStatus = "planning" | "active" | "on_hold" | "completed" | "archived";
export type GoalStatus = "not_started" | "in_progress" | "paused" | "completed" | "archived";
export type RecurrenceFrequency = "daily" | "weekdays" | "weekly" | "monthly" | "yearly";
export type HabitFrequency = "daily" | "weekdays" | "weekly_days" | "custom_interval";
export type HabitTrackingType = "boolean" | "numeric" | "duration";
export type FocusMode = "pomodoro" | "short_break" | "long_break" | "custom";
export type FocusStatus = "running" | "paused" | "completed" | "stopped";

export interface ProjectMilestone {
  id: string;
  project_id: string;
  title: string;
  description: string | null;
  due_date: string | null;
  is_completed: boolean;
  completed_at: string | null;
  sort_order: number;
  created_at: string;
}

export interface Project {
  id: string;
  name: string;
  description: string | null;
  notes: string | null;
  color: ColorToken;
  status: ProjectStatus;
  priority: TrackerPriority;
  start_date: string | null;
  due_date: string | null;
  completed_at: string | null;
  is_archived: boolean;
  task_count: number;
  completed_task_count: number;
  completion_pct: number;
  milestone_count: number;
  completed_milestone_count: number;
  focus_minutes_total: number;
  milestones: ProjectMilestone[];
  created_at: string;
  updated_at: string;
}

export interface Subtask {
  id: string;
  task_id: string;
  title: string;
  is_completed: boolean;
  completed_at: string | null;
  sort_order: number;
}

export interface TaskComment {
  id: string;
  task_id: string;
  body: string;
  created_at: string;
  updated_at: string;
}

export interface TaskRef {
  id: string;
  title: string;
  status: TaskStatus;
}

export interface TaskOccurrence {
  id: string;
  task_id: string;
  occurrence_date: string;
  scheduled_start: string | null;
  scheduled_end: string | null;
  status: string;
  completed_at: string | null;
}

export interface Task {
  id: string;
  title: string;
  description: string | null;
  notes: string | null;
  status: TaskStatus;
  priority: TrackerPriority;
  project_id: string | null;
  project_name: string | null;
  project_color: ColorToken | null;
  category_id: string | null;
  category_name: string | null;
  due_at: string | null;
  scheduled_start: string | null;
  scheduled_end: string | null;
  reminder_at: string | null;
  estimated_minutes: number | null;
  actual_minutes: number;
  sort_order: number;
  is_overdue: boolean;
  is_recurring: boolean;
  recurrence_frequency: RecurrenceFrequency | null;
  recurrence_interval: number;
  recurrence_weekdays: number[];
  recurrence_until: string | null;
  completed_at: string | null;
  subtask_count: number;
  completed_subtask_count: number;
  subtasks: Subtask[];
  comments: TaskComment[];
  dependencies: TaskRef[];
  blocked_by_count: number;
  occurrences: TaskOccurrence[];
  created_at: string;
  updated_at: string;
}

export interface TaskTemplate {
  id: string;
  name: string;
  title_template: string;
  description: string | null;
  notes: string | null;
  priority: TrackerPriority;
  estimated_minutes: number | null;
  category_id: string | null;
  project_id: string | null;
  subtask_titles: string[];
  created_at: string;
}

export interface SavedFilter {
  id: string;
  entity_type: string;
  name: string;
  criteria_json: Record<string, unknown>;
  created_at: string;
}

export interface HabitWeekDay {
  date: string;
  label: string;
  scheduled: boolean;
  completed: boolean;
  is_freeze?: boolean;
  value: number;
}

export interface Habit {
  id: string;
  name: string;
  description: string | null;
  color: ColorToken;
  tracking_type: HabitTrackingType;
  target_value: number;
  unit_label: string | null;
  frequency_type: HabitFrequency;
  interval_days: number;
  target_weekdays: number[];
  rest_weekdays: number[];
  reminder_time: string | null;
  start_date: string;
  is_paused: boolean;
  current_streak: number;
  longest_streak: number;
  completion_pct_30d: number;
  scheduled_today: boolean;
  completed_today: boolean;
  frozen_today?: boolean;
  today_value: number;
  week_days: HabitWeekDay[];
  created_at: string;
}

export interface HabitLog {
  id: string;
  habit_id: string;
  log_date: string;
  value: number;
  completed: boolean;
  note: string | null;
  logged_at: string;
}

export interface HabitDetail extends Habit {
  logs: HabitLog[];
  heatmap: { date: string; scheduled: boolean; completed: boolean; value: number }[];
  weekly_report: { week: string; scheduled: number; completed: number; pct: number; value_sum: number }[];
}

export interface GoalMilestone {
  id: string;
  goal_id: string;
  title: string;
  due_date: string | null;
  is_completed: boolean;
  completed_at: string | null;
  sort_order: number;
}

export interface GoalProgressEntry {
  id: string;
  goal_id: string;
  delta_value: number;
  recorded_value: number;
  progress_pct: number;
  note: string | null;
  entry_date: string;
  logged_at: string;
}

export interface Goal {
  id: string;
  title: string;
  description: string | null;
  category_id: string | null;
  category_name: string | null;
  category_color: ColorToken | null;
  status: GoalStatus;
  priority: TrackerPriority;
  unit_label: string;
  target_value: number;
  current_value: number;
  progress_pct: number;
  is_overdue: boolean;
  start_date: string | null;
  due_date: string | null;
  completed_at: string | null;
  milestones: GoalMilestone[];
  linked_tasks: TaskRef[];
  linked_habits: { id: string; name: string; color: ColorToken }[];
  progress_entries: GoalProgressEntry[];
  created_at: string;
  updated_at: string;
}

export interface CalendarItem {
  uid: string;
  source_type:
    | "event"
    | "task_scheduled"
    | "task_deadline"
    | "focus_session"
    | "milestone"
    | "habit"
    | "goal_deadline";
  source_id: string;
  title: string;
  description: string | null;
  event_type: string;
  color: ColorToken;
  start_at: string;
  end_at: string;
  all_day: boolean;
  is_recurring: boolean;
  is_completed: boolean;
  draggable: boolean;
  task_id: string | null;
  project_id: string | null;
  goal_id: string | null;
  recurrence: {
    frequency: RecurrenceFrequency;
    interval: number;
    by_weekdays: number[];
    until_date: string | null;
    count_limit: number | null;
  } | null;
}

export interface FocusSession {
  id: string;
  task_id: string | null;
  task_title: string | null;
  project_id: string | null;
  project_name: string | null;
  label: string | null;
  mode: FocusMode;
  status: FocusStatus;
  planned_seconds: number;
  elapsed_seconds: number;
  remaining_seconds: number;
  actual_seconds: number;
  interruptions: number;
  notes: string | null;
  started_at: string;
  last_resumed_at: string | null;
  ended_at: string | null;
}

export interface FocusAnalytics {
  daily_minutes: number;
  weekly_minutes: number;
  monthly_minutes: number;
  average_session_minutes: number;
  total_sessions: number;
  completed_sessions: number;
  daily_series: { date: string; label: string; minutes: number }[];
  by_project: { name: string; minutes: number }[];
  by_task: { name: string; minutes: number }[];
}

export interface DailyPriority {
  id?: string;
  rank: number;
  title: string;
  task_id?: string | null;
  is_completed: boolean;
}

export interface DailyPlan {
  plan_date: string;
  timezone: string;
  daily_goals_text: string | null;
  note_content: string;
  priorities: DailyPriority[];
  scheduled_tasks: Task[];
  due_today_tasks: Task[];
  overdue_tasks: Task[];
  completed_today_tasks: Task[];
  upcoming_events: CalendarItem[];
  habits_today: Habit[];
  focus_sessions_today: FocusSession[];
  active_goals: Goal[];
  completion_pct: number;
  focus_minutes_today: number;
  focus_target_minutes: number;
}

export interface SearchResultItem {
  entity_type: "task" | "project" | "habit" | "goal" | "tracker" | "event";
  id: string;
  title: string;
  subtitle: string | null;
  href: string;
  color: ColorToken | null;
  status: string | null;
}

export interface ExtendedAnalytics {
  date_from: string;
  date_to: string;
  productivity_score: {
    score: number;
    task_score: number;
    task_weight: number;
    habit_score: number;
    habit_weight: number;
    focus_score: number;
    focus_weight: number;
    goal_score: number;
    goal_weight: number;
    explanation: string;
  };
  task_analytics: {
    total: number;
    completed_total: number;
    completed_in_range: number;
    completion_rate_pct: number;
    series: { date: string; label: string; completed: number; overdue: number }[];
    priority_distribution: { priority: string; label: string; count: number }[];
    category_distribution: { name: string; count: number }[];
  };
  habit_analytics: {
    total_active: number;
    avg_consistency_30d: number;
    weekly_consistency: { label: string; date: string; pct: number; completed: number; scheduled: number }[];
    best_habits: {
      id: string;
      name: string;
      color: ColorToken;
      completion_pct_30d: number;
      current_streak: number;
      longest_streak: number;
    }[];
  };
  focus_analytics: FocusAnalytics;
  goal_analytics: {
    total: number;
    active: number;
    completed: number;
    avg_progress_pct: number;
    milestones_total: number;
    milestones_completed: number;
    milestone_completion_pct: number;
    goals: { title: string; progress_pct: number; status: string }[];
  };
}
