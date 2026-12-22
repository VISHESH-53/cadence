export type MemoryCategory =
  | "personal_profile"
  | "long_term_goal"
  | "short_term_goal"
  | "daily_routine"
  | "weekly_schedule"
  | "productivity_preference"
  | "commitment"
  | "travel_preference"
  | "work_study_preference"
  | "ongoing_project"
  | "planning_history"
  | "learned_preference";

export type AIMode = "hybrid_llm" | "deterministic";
export type TransportMode = "drive" | "transit" | "train" | "flight" | "walk" | "bike" | "other";
export type BlockActivityType =
  | "routine"
  | "meal"
  | "fixed_event"
  | "travel"
  | "task"
  | "deep_work"
  | "habit"
  | "goal"
  | "break"
  | "buffer"
  | "review"
  | "free";

export interface AIStatus {
  ai_enabled: boolean;
  ai_configured: boolean;
  provider: string;
  model: string;
  fallback_model?: string | null;
  mode: AIMode;
  routing_configured: boolean;
  onboarding_completed: boolean;
}

export interface AIUsageSummary {
  total_calls: number;
  total_prompt_tokens: number;
  total_completion_tokens: number;
  total_estimated_cost_usd: number;
  recent_logs: {
    id: string;
    feature: string;
    provider: string;
    model: string;
    prompt_tokens: number;
    completion_tokens: number;
    estimated_cost_usd: number;
    latency_ms: number;
    status: string;
    created_at: string;
  }[];
}

export interface AIMemory {
  id: string;
  category: MemoryCategory;
  memory_key: string;
  memory_value: string;
  confidence: number;
  source: string;
  is_user_confirmed: boolean;
  created_at: string;
  updated_at: string;
}

export interface SavedLocation {
  id: string;
  label: string;
  location_type: "home" | "college" | "office" | "gym" | "frequent" | "other";
  city: string | null;
  location_reference: string | null;
  address: string | null;
  has_encrypted_address: boolean;
  default_commute_minutes: number | null;
  preferred_mode: string | null;
  created_at: string;
  updated_at: string;
}

export interface AIProfile {
  id: string;
  ai_enabled: boolean;
  onboarding_completed: boolean;
  onboarding_step: number;
  profile_summary: string | null;
  personal_profile: Record<string, unknown>;
  routine: Record<string, unknown>;
  planning_preferences: Record<string, unknown>;
  travel_preferences: Record<string, unknown>;
  responsibilities: Record<string, unknown>;
  auto_morning_briefing: boolean;
  morning_briefing_time: string;
  auto_evening_review: boolean;
  evening_review_time: string;
  auto_weekly_plan: boolean;
  weekly_plan_day: number;
  memories: AIMemory[];
  saved_locations: SavedLocation[];
  status: AIStatus;
  updated_at: string;
}

export interface AIMessage {
  id: string;
  conversation_id: string;
  role: "user" | "assistant" | "system" | "tool";
  content: string;
  metadata_json: Record<string, unknown> | null;
  created_at: string;
}

export interface AIConversationSummary {
  id: string;
  title: string;
  purpose: string;
  message_count: number;
  created_at: string;
  updated_at: string;
}

export interface AIConversationDetail {
  id: string;
  title: string;
  purpose: string;
  messages: AIMessage[];
  created_at: string;
  updated_at: string;
}

export interface ProposedAction {
  action_id: string;
  action_type:
    | "create_task"
    | "create_event"
    | "create_habit"
    | "create_goal"
    | "complete_task"
    | "move_task"
    | "save_memory"
    | "create_travel"
    | "apply_plan";
  label: string;
  description: string;
  payload: Record<string, unknown>;
}

export interface AIChatResponse {
  conversation_id: string;
  reply: string;
  ai_mode: AIMode;
  tool_trace: Record<string, unknown>[];
  proposed_actions: ProposedAction[];
  suggested_prompts: string[];
  messages: AIMessage[];
}

export interface OnboardingStartResponse {
  conversation_id: string;
  step: number;
  total_steps: number;
  step_key: string;
  question: string;
  optional: boolean;
  messages: AIMessage[];
  extracted_summary: Record<string, Record<string, unknown>>;
  ai_mode: AIMode;
}

export interface OnboardingMessageResponse {
  conversation_id: string;
  step: number;
  total_steps: number;
  step_key: string;
  done: boolean;
  optional: boolean;
  reply: string;
  saved_memories: AIMemory[];
  profile_snapshot: Record<string, Record<string, unknown>>;
  ai_mode: AIMode;
}

export interface TravelPlan {
  id: string;
  title: string;
  origin: string | null;
  destination: string;
  departure_time: string;
  arrival_time: string | null;
  return_time: string | null;
  transport_mode: TransportMode;
  duration_minutes: number | null;
  duration_source: "google_maps" | "user_provided" | "estimate_unknown";
  travel_status: "planned" | "active" | "completed" | "cancelled";
  notes: string | null;
  linked_event_id: string | null;
  conflicts: { type: string; id: string; title: string; start_at: string; end_at: string }[];
  created_at: string;
  updated_at: string;
}

export interface AIScheduleBlock {
  id: string;
  daily_plan_id: string;
  task_id: string | null;
  event_id: string | null;
  habit_id: string | null;
  goal_id: string | null;
  travel_plan_id: string | null;
  title: string;
  description: string | null;
  start_time: string;
  end_time: string;
  activity_type: BlockActivityType;
  priority: "low" | "medium" | "high" | "urgent";
  status: "planned" | "completed" | "skipped" | "moved";
  is_locked: boolean;
  sort_order: number;
}

export interface AIDailyPlan {
  id: string;
  plan_date: string;
  timezone: string;
  status: "draft" | "proposed" | "approved" | "superseded";
  generated_by: AIMode;
  plan_summary: string | null;
  briefing_text: string | null;
  validation_warnings: { code: string; severity: string; message: string }[];
  context_snapshot: Record<string, unknown>;
  blocks: AIScheduleBlock[];
  latest_diff: {
    reason: string;
    approved_at: string | null;
    added?: string[];
    removed?: string[];
    moved?: { title: string; old_start: string; old_end: string; new_start: string; new_end: string }[];
  } | null;
  generated_at: string;
  approved_at: string | null;
  updated_at: string;
}

export interface AIReview {
  id: string;
  review_type: "daily_briefing" | "evening_review" | "weekly_plan" | "weekly_review";
  period_start: string;
  period_end: string;
  summary_text: string;
  payload_json: Record<string, unknown>;
  ai_mode: AIMode;
  created_at: string;
}

export interface AIBriefing {
  date: string;
  timezone: string;
  briefing_text: string;
  priorities: string[];
  deadlines_count: number;
  events_count: number;
  habits_count: number;
  travels_count: number;
  active_goals: { title: string; progress_pct: number }[];
  has_plan: boolean;
  plan_status: string | null;
  ai_mode: AIMode;
}

export interface BootstrapTrackerItem {
  selected: boolean;
  title: string;
  description: string | null;
  category_name: string;
  priority: "low" | "medium" | "high" | "urgent";
  metric_unit: "percent" | "count" | "hours" | "boolean" | "custom";
  custom_unit_label: string | null;
  target_value: number;
  due_date: string | null;
}

export interface BootstrapGoalItem {
  selected: boolean;
  title: string;
  description: string | null;
  category_name: string;
  priority: "low" | "medium" | "high" | "urgent";
  unit_label: string;
  target_value: number;
  due_date: string | null;
  milestones: string[];
}

export interface BootstrapHabitItem {
  selected: boolean;
  name: string;
  description: string | null;
  color: string;
  tracking_type: "boolean" | "numeric" | "duration";
  target_value: number;
  unit_label: string | null;
  frequency_type: "daily" | "weekdays" | "weekly_days" | "custom_interval";
  reminder_time: string | null;
}

export interface BootstrapProjectItem {
  selected: boolean;
  name: string;
  description: string | null;
  color: string;
  priority: "low" | "medium" | "high" | "urgent";
  due_date: string | null;
  milestones: string[];
}

export interface BootstrapTaskItem {
  selected: boolean;
  title: string;
  description: string | null;
  priority: "low" | "medium" | "high" | "urgent";
  status: "inbox" | "todo" | "in_progress";
  project_name: string | null;
  due_date: string | null;
  estimated_minutes: number | null;
}

export interface BootstrapBlueprint {
  summary: string;
  profile_updates: Record<string, unknown>;
  categories: { name: string; color: string }[];
  trackers: BootstrapTrackerItem[];
  goals: BootstrapGoalItem[];
  habits: BootstrapHabitItem[];
  projects: BootstrapProjectItem[];
  tasks: BootstrapTaskItem[];
  travel_plans?: { title: string; destination: string; departure_time: string; transport_mode: string }[];
  memories: { category: string; memory_key: string; memory_value: string }[];
  generate_daily_plan: boolean;
}

export interface BootstrapPreviewResponse {
  ai_mode: AIMode;
  provider: string;
  blueprint: BootstrapBlueprint;
}

export interface BootstrapApplyResponse {
  created: Record<string, number>;
  daily_plan_id: string | null;
  message: string;
}
