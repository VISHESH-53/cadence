export type ColorToken =
  | "slate"
  | "blue"
  | "emerald"
  | "amber"
  | "rose"
  | "violet"
  | "cyan"
  | "orange";

export type TrackerStatus =
  | "not_started"
  | "in_progress"
  | "paused"
  | "completed"
  | "archived";

export type TrackerPriority = "low" | "medium" | "high" | "urgent";

export type MetricUnit = "percent" | "count" | "hours" | "boolean" | "custom";

export type AnalyticsRange = "7d" | "30d" | "90d" | "1y";

export interface PaginationMeta {
  page: number;
  page_size: number;
  total: number;
  total_pages: number;
}

export interface PaginatedResponse<T> {
  items: T[];
  meta: PaginationMeta;
}

export interface MessageResponse {
  message: string;
  detail?: string | null;
}

export interface UserProfile {
  full_name: string;
  avatar_url: string | null;
  job_title: string | null;
  timezone: string;
  bio: string | null;
}

export interface UserPreferences {
  theme: "system" | "light" | "dark";
  email_notifications: boolean;
  deadline_reminders: boolean;
  status_change_notifications: boolean;
  completion_notifications: boolean;
  reminder_hours_before: number;
  week_starts_on: "monday" | "sunday";
  compact_mode: boolean;
  task_reminders: boolean;
  habit_reminders: boolean;
  goal_deadline_alerts: boolean;
  project_milestone_alerts: boolean;
  focus_completion_notifications: boolean;
  daily_focus_target_minutes: number;
}

export interface AuthUser {
  id: string;
  email: string;
  email_verified: boolean;
  auth_provider: "email" | "google" | "both";
  has_password: boolean;
  google_connected: boolean;
  role: string;
  last_login_at: string | null;
  created_at: string;
  profile: UserProfile;
  preferences: UserPreferences;
}

export interface AuthSessionResponse {
  user: AuthUser;
  csrf_token: string;
  email_verification_sent?: boolean | null;
  message?: string | null;
}

export interface AuthProviders {
  email_password: boolean;
  google_oauth: boolean;
  google_client_id: string | null;
  smtp_configured: boolean;
}

export interface SessionItem {
  id: string;
  ip_address: string | null;
  user_agent: string | null;
  remember_me: boolean;
  is_current: boolean;
  last_active_at: string;
  expires_at: string;
  created_at: string;
}

export interface Category {
  id: string;
  name: string;
  slug: string;
  color: ColorToken;
  description: string | null;
  sort_order: number;
  is_default: boolean;
  tracker_count: number;
  created_at: string;
  updated_at: string;
}

export interface Tag {
  id: string;
  name: string;
  color: ColorToken;
  tracker_count: number;
  created_at: string;
}

export interface Tracker {
  id: string;
  title: string;
  description: string | null;
  status: TrackerStatus;
  priority: TrackerPriority;
  metric_unit: MetricUnit;
  custom_unit_label: string | null;
  target_value: number;
  current_value: number;
  progress_pct: number;
  is_overdue: boolean;
  start_date: string | null;
  due_date: string | null;
  completed_at: string | null;
  is_archived: boolean;
  archived_at: string | null;
  category: { id: string; name: string; slug: string; color: ColorToken } | null;
  tags: { id: string; name: string; color: ColorToken }[];
  progress_entry_count: number;
  created_at: string;
  updated_at: string;
}

export interface ProgressEntry {
  id: string;
  tracker_id: string;
  delta_value: number;
  recorded_value: number;
  progress_pct: number;
  note: string | null;
  entry_date: string;
  logged_at: string;
  created_at: string;
}

export interface ProgressSummaryBucket {
  period: string;
  entries_count: number;
  total_delta: number;
  ending_pct: number;
}

export interface ProgressHistoryResponse {
  items: ProgressEntry[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  weekly_summary: ProgressSummaryBucket[];
  monthly_summary: ProgressSummaryBucket[];
}

export interface ActivityLog {
  id: string;
  tracker_id: string | null;
  action: string;
  entity_type: string;
  entity_id: string | null;
  summary: string;
  metadata_json: Record<string, unknown> | null;
  created_at: string;
}

export interface NotificationItem {
  id: string;
  tracker_id: string | null;
  type: "deadline_reminder" | "overdue" | "status_change" | "completion" | "security" | "system";
  title: string;
  message: string;
  is_read: boolean;
  read_at: string | null;
  created_at: string;
}

export interface NotificationListResponse {
  items: NotificationItem[];
  unread_count: number;
  page: number;
  page_size: number;
  total: number;
  total_pages: number;
}

export interface DashboardKPIs {
  total_trackers: number;
  completed_trackers: number;
  pending_trackers: number;
  in_progress_trackers: number;
  overdue_trackers: number;
  archived_trackers: number;
  completion_pct: number;
  average_progress_pct: number;
  entries_last_7_days: number;
  entries_last_30_days: number;
  active_streak_days: number;
}

export interface DailyActivityPoint {
  date: string;
  label: string;
  entries: number;
  completed: number;
  delta_sum: number;
}

export interface MonthlyProgressPoint {
  month: string;
  entries: number;
  completed: number;
  avg_progress_pct: number;
}

export interface CategoryPerformancePoint {
  category_id: string | null;
  name: string;
  color: ColorToken;
  total: number;
  completed: number;
  avg_progress_pct: number;
  completion_pct: number;
}

export interface DashboardResponse {
  kpis: DashboardKPIs;
  weekly_activity: DailyActivityPoint[];
  monthly_progress: MonthlyProgressPoint[];
  category_breakdown: CategoryPerformancePoint[];
  upcoming_deadlines: Tracker[];
  recent_activity: ActivityLog[];
}

export interface PeriodComparison {
  current_label: string;
  previous_label: string;
  current_entries: number;
  previous_entries: number;
  entries_change_pct: number | null;
  current_completed: number;
  previous_completed: number;
  completed_change_pct: number | null;
}

export interface AnalyticsResponse {
  range: AnalyticsRange;
  total_entries_in_range: number;
  total_completed_in_range: number;
  avg_daily_entries: number;
  active_streak_days: number;
  longest_streak_days: number;
  completion_trend: DailyActivityPoint[];
  status_distribution: { status: string; label: string; count: number }[];
  priority_distribution: { priority: string; label: string; count: number }[];
  weekday_patterns: { weekday: string; entries: number; percentage: number }[];
  weekly_comparison: PeriodComparison;
  monthly_comparison: PeriodComparison;
  category_performance: CategoryPerformancePoint[];
  monthly_progress: MonthlyProgressPoint[];
  generated_at: string;
}

export interface TrackerQueryParams {
  page?: number;
  page_size?: number;
  q?: string;
  status?: TrackerStatus | "";
  priority?: TrackerPriority | "";
  category_id?: string;
  tag_id?: string;
  archived?: boolean | null;
  overdue?: boolean;
  sort_by?: "created_at" | "updated_at" | "due_date" | "title" | "priority" | "status" | "progress_pct";
  sort_dir?: "asc" | "desc";
}
