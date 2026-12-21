import { apiRequest } from "@/lib/api-client";
import type { ColorToken, MessageResponse, PaginatedResponse, TrackerPriority } from "@/types/api";
import type {
  CalendarItem,
  DailyPlan,
  DailyPriority,
  ExtendedAnalytics,
  FocusAnalytics,
  FocusMode,
  FocusSession,
  Goal,
  GoalMilestone,
  GoalStatus,
  Habit,
  HabitDetail,
  HabitFrequency,
  HabitTrackingType,
  Project,
  ProjectMilestone,
  ProjectStatus,
  RecurrenceFrequency,
  SavedFilter,
  SearchResultItem,
  Subtask,
  Task,
  TaskComment,
  TaskOccurrence,
  TaskStatus,
  TaskTemplate,
} from "@/types/productivity";

function qs(params: Record<string, string | number | boolean | null | undefined>): string {
  const sp = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) {
    if (v !== undefined && v !== null && v !== "") sp.set(k, String(v));
  }
  const s = sp.toString();
  return s ? `?${s}` : "";
}

export const projectsApi = {
  list: (include_archived = false) =>
    apiRequest<Project[]>(`/projects${qs({ include_archived })}`),
  get: (id: string) => apiRequest<Project>(`/projects/${id}`),
  create: (body: {
    name: string;
    description?: string;
    notes?: string;
    color?: ColorToken;
    status?: ProjectStatus;
    priority?: TrackerPriority;
    start_date?: string | null;
    due_date?: string | null;
  }) => apiRequest<Project>("/projects", { method: "POST", body }),
  update: (
    id: string,
    body: {
      name?: string;
      description?: string;
      notes?: string;
      color?: ColorToken;
      status?: ProjectStatus;
      priority?: TrackerPriority;
      due_date?: string | null;
      clear_due_date?: boolean;
      is_archived?: boolean;
    }
  ) => apiRequest<Project>(`/projects/${id}`, { method: "PATCH", body }),
  delete: (id: string) => apiRequest<MessageResponse>(`/projects/${id}`, { method: "DELETE" }),
  addMilestone: (projectId: string, body: { title: string; description?: string; due_date?: string | null }) =>
    apiRequest<ProjectMilestone>(`/projects/${projectId}/milestones`, { method: "POST", body }),
  updateMilestone: (
    projectId: string,
    milestoneId: string,
    body: { title?: string; is_completed?: boolean; due_date?: string | null }
  ) =>
    apiRequest<ProjectMilestone>(`/projects/${projectId}/milestones/${milestoneId}`, {
      method: "PATCH",
      body,
    }),
  deleteMilestone: (projectId: string, milestoneId: string) =>
    apiRequest<MessageResponse>(`/projects/${projectId}/milestones/${milestoneId}`, {
      method: "DELETE",
    }),
};

export const tasksApi = {
  list: (params: {
    view?: "all" | "active" | "inbox" | "today" | "upcoming" | "completed" | "overdue";
    page?: number;
    page_size?: number;
    q?: string;
    status?: TaskStatus | "";
    priority?: TrackerPriority | "";
    project_id?: string;
    category_id?: string;
    sort_by?: "sort_order" | "created_at" | "due_at" | "priority" | "title" | "status";
    sort_dir?: "asc" | "desc";
  } = {}) => apiRequest<PaginatedResponse<Task>>(`/tasks${qs(params)}`),
  get: (id: string) => apiRequest<Task>(`/tasks/${id}`),
  create: (body: {
    title: string;
    description?: string;
    notes?: string;
    status?: TaskStatus;
    priority?: TrackerPriority;
    project_id?: string | null;
    category_id?: string | null;
    due_at?: string | null;
    scheduled_start?: string | null;
    scheduled_end?: string | null;
    reminder_at?: string | null;
    estimated_minutes?: number | null;
    is_recurring?: boolean;
    recurrence_frequency?: RecurrenceFrequency | null;
    recurrence_interval?: number;
    recurrence_weekdays?: number[];
    recurrence_until?: string | null;
    subtasks?: string[];
    depends_on_ids?: string[];
  }) => apiRequest<Task>("/tasks", { method: "POST", body }),
  update: (
    id: string,
    body: {
      title?: string;
      description?: string;
      notes?: string;
      status?: TaskStatus;
      priority?: TrackerPriority;
      project_id?: string | null;
      clear_project?: boolean;
      category_id?: string | null;
      clear_category?: boolean;
      due_at?: string | null;
      clear_due_at?: boolean;
      scheduled_start?: string | null;
      scheduled_end?: string | null;
      clear_schedule?: boolean;
      reminder_at?: string | null;
      clear_reminder?: boolean;
      estimated_minutes?: number | null;
      actual_minutes?: number | null;
      sort_order?: number;
    }
  ) => apiRequest<Task>(`/tasks/${id}`, { method: "PATCH", body }),
  delete: (id: string) => apiRequest<MessageResponse>(`/tasks/${id}`, { method: "DELETE" }),
  duplicate: (id: string) => apiRequest<Task>(`/tasks/${id}/duplicate`, { method: "POST" }),
  bulkUpdate: (body: {
    task_ids: string[];
    status?: TaskStatus;
    priority?: TrackerPriority;
    project_id?: string | null;
    clear_project?: boolean;
    due_at?: string | null;
  }) => apiRequest<MessageResponse>("/tasks/bulk-update", { method: "POST", body }),
  bulkDelete: (task_ids: string[]) =>
    apiRequest<MessageResponse>("/tasks/bulk-delete", { method: "POST", body: { task_ids } }),
  reorder: (ordered_ids: string[]) =>
    apiRequest<MessageResponse>("/tasks/reorder", { method: "POST", body: { ordered_ids } }),
  addSubtask: (taskId: string, title: string) =>
    apiRequest<Subtask>(`/tasks/${taskId}/subtasks`, { method: "POST", body: { title } }),
  updateSubtask: (taskId: string, subtaskId: string, body: { title?: string; is_completed?: boolean }) =>
    apiRequest<Subtask>(`/tasks/${taskId}/subtasks/${subtaskId}`, { method: "PATCH", body }),
  deleteSubtask: (taskId: string, subtaskId: string) =>
    apiRequest<MessageResponse>(`/tasks/${taskId}/subtasks/${subtaskId}`, { method: "DELETE" }),
  addDependency: (taskId: string, depends_on_task_id: string) =>
    apiRequest<Task>(`/tasks/${taskId}/dependencies`, {
      method: "POST",
      body: { depends_on_task_id },
    }),
  removeDependency: (taskId: string, depId: string) =>
    apiRequest<Task>(`/tasks/${taskId}/dependencies/${depId}`, { method: "DELETE" }),
  addComment: (taskId: string, body: string) =>
    apiRequest<TaskComment>(`/tasks/${taskId}/comments`, { method: "POST", body: { body } }),
  deleteComment: (taskId: string, commentId: string) =>
    apiRequest<MessageResponse>(`/tasks/${taskId}/comments/${commentId}`, { method: "DELETE" }),
  toggleOccurrence: (taskId: string, occurrenceId: string, done: boolean) =>
    apiRequest<TaskOccurrence>(`/tasks/${taskId}/occurrences/${occurrenceId}`, {
      method: "PATCH",
      body: { done },
    }),
  templates: () => apiRequest<TaskTemplate[]>("/tasks/templates"),
  createTemplate: (body: {
    name: string;
    title_template: string;
    description?: string;
    priority?: TrackerPriority;
    estimated_minutes?: number | null;
    subtask_titles?: string[];
  }) => apiRequest<TaskTemplate>("/tasks/templates", { method: "POST", body }),
  instantiateTemplate: (id: string) =>
    apiRequest<Task>(`/tasks/templates/${id}/instantiate`, { method: "POST" }),
  deleteTemplate: (id: string) =>
    apiRequest<MessageResponse>(`/tasks/templates/${id}`, { method: "DELETE" }),
  savedFilters: () => apiRequest<SavedFilter[]>("/tasks/filters"),
  saveFilter: (name: string, criteria_json: Record<string, unknown>) =>
    apiRequest<SavedFilter>("/tasks/filters", {
      method: "POST",
      body: { entity_type: "task", name, criteria_json },
    }),
  deleteFilter: (id: string) =>
    apiRequest<MessageResponse>(`/tasks/filters/${id}`, { method: "DELETE" }),
};

export const habitsApi = {
  list: (include_paused = true) => apiRequest<Habit[]>(`/habits${qs({ include_paused })}`),
  detail: (id: string, days = 90) => apiRequest<HabitDetail>(`/habits/${id}${qs({ days })}`),
  create: (body: {
    name: string;
    description?: string;
    color?: ColorToken;
    tracking_type?: HabitTrackingType;
    target_value?: number;
    unit_label?: string;
    frequency_type?: HabitFrequency;
    interval_days?: number;
    target_weekdays?: number[];
    rest_weekdays?: number[];
    reminder_time?: string | null;
    start_date?: string;
  }) => apiRequest<Habit>("/habits", { method: "POST", body }),
  update: (
    id: string,
    body: {
      name?: string;
      description?: string;
      color?: ColorToken;
      frequency_type?: HabitFrequency;
      interval_days?: number;
      target_weekdays?: number[];
      rest_weekdays?: number[];
      reminder_time?: string | null;
      clear_reminder?: boolean;
      is_paused?: boolean;
      target_value?: number;
    }
  ) => apiRequest<Habit>(`/habits/${id}`, { method: "PATCH", body }),
  log: (id: string, body: { log_date?: string; value?: number; completed?: boolean; is_freeze?: boolean; note?: string }) =>
    apiRequest<Habit>(`/habits/${id}/log`, { method: "POST", body }),
  delete: (id: string) => apiRequest<MessageResponse>(`/habits/${id}`, { method: "DELETE" }),
};

export const goalsApi = {
  list: () => apiRequest<Goal[]>("/goals"),
  get: (id: string) => apiRequest<Goal>(`/goals/${id}`),
  create: (body: {
    title: string;
    description?: string;
    category_id?: string | null;
    status?: GoalStatus;
    priority?: TrackerPriority;
    unit_label?: string;
    target_value?: number;
    current_value?: number;
    due_date?: string | null;
    task_ids?: string[];
    habit_ids?: string[];
  }) => apiRequest<Goal>("/goals", { method: "POST", body }),
  update: (
    id: string,
    body: {
      title?: string;
      description?: string;
      status?: GoalStatus;
      priority?: TrackerPriority;
      target_value?: number;
      due_date?: string | null;
      clear_due_date?: boolean;
      task_ids?: string[];
      habit_ids?: string[];
    }
  ) => apiRequest<Goal>(`/goals/${id}`, { method: "PATCH", body }),
  logProgress: (id: string, body: { mode: "increment" | "set"; value: number; note?: string }) =>
    apiRequest<Goal>(`/goals/${id}/progress`, { method: "POST", body }),
  addMilestone: (goalId: string, body: { title: string; due_date?: string | null }) =>
    apiRequest<GoalMilestone>(`/goals/${goalId}/milestones`, { method: "POST", body }),
  updateMilestone: (goalId: string, milestoneId: string, body: { is_completed?: boolean; title?: string }) =>
    apiRequest<GoalMilestone>(`/goals/${goalId}/milestones/${milestoneId}`, { method: "PATCH", body }),
  deleteMilestone: (goalId: string, milestoneId: string) =>
    apiRequest<MessageResponse>(`/goals/${goalId}/milestones/${milestoneId}`, { method: "DELETE" }),
  delete: (id: string) => apiRequest<MessageResponse>(`/goals/${id}`, { method: "DELETE" }),
};

export const calendarApi = {
  feed: (params: {
    start: string;
    end: string;
    include_habits?: boolean;
    include_tasks?: boolean;
    include_focus?: boolean;
    include_milestones?: boolean;
  }) => apiRequest<CalendarItem[]>(`/calendar/feed${qs(params)}`),
  createEvent: (body: {
    title: string;
    description?: string;
    event_type?: "event" | "focus" | "milestone" | "deadline" | "habit";
    color?: ColorToken;
    start_at: string;
    end_at: string;
    all_day?: boolean;
    reminder_minutes_before?: number | null;
    task_id?: string | null;
    project_id?: string | null;
    goal_id?: string | null;
    recurrence?: {
      frequency: RecurrenceFrequency;
      interval: number;
      by_weekdays?: number[];
      until_date?: string | null;
      count_limit?: number | null;
    } | null;
  }) => apiRequest<CalendarItem>("/calendar/events", { method: "POST", body }),
  updateEvent: (
    id: string,
    body: {
      title?: string;
      description?: string;
      color?: ColorToken;
      start_at?: string;
      end_at?: string;
      all_day?: boolean;
      reminder_minutes_before?: number | null;
      task_id?: string | null;
      clear_task?: boolean;
      project_id?: string | null;
      clear_project?: boolean;
      clear_recurrence?: boolean;
    }
  ) => apiRequest<CalendarItem>(`/calendar/events/${id}`, { method: "PATCH", body }),
  deleteEvent: (id: string) =>
    apiRequest<MessageResponse>(`/calendar/events/${id}`, { method: "DELETE" }),
};

export const myDayApi = {
  get: (date?: string) => apiRequest<DailyPlan>(`/my-day${qs({ date })}`),
  update: (
    body: {
      daily_goals_text?: string;
      note_content?: string;
      priorities?: DailyPriority[];
    },
    date?: string
  ) => apiRequest<DailyPlan>(`/my-day${qs({ date })}`, { method: "PATCH", body }),
};

export const focusApi = {
  active: () => apiRequest<FocusSession | null>("/focus/active"),
  history: (limit = 40) => apiRequest<FocusSession[]>(`/focus/history${qs({ limit })}`),
  analytics: (days = 30) => apiRequest<FocusAnalytics>(`/focus/analytics${qs({ days })}`),
  start: (body: {
    mode: FocusMode;
    planned_minutes?: number;
    label?: string;
    task_id?: string | null;
    project_id?: string | null;
  }) => apiRequest<FocusSession>("/focus/start", { method: "POST", body }),
  pause: (id: string) => apiRequest<FocusSession>(`/focus/${id}/pause`, { method: "POST" }),
  resume: (id: string) => apiRequest<FocusSession>(`/focus/${id}/resume`, { method: "POST" }),
  interrupt: (id: string) => apiRequest<FocusSession>(`/focus/${id}/interrupt`, { method: "POST" }),
  complete: (id: string, body: { notes?: string; sync_task_duration?: boolean } = {}) =>
    apiRequest<FocusSession>(`/focus/${id}/complete`, { method: "POST", body }),
  stop: (id: string, body: { notes?: string; sync_task_duration?: boolean } = {}) =>
    apiRequest<FocusSession>(`/focus/${id}/stop`, { method: "POST", body }),
};

export const searchApi = {
  search: (q: string) =>
    apiRequest<{ query: string; results: SearchResultItem[] }>(`/search${qs({ q })}`),
};

export const extendedAnalyticsApi = {
  get: (params: { date_from?: string; date_to?: string } = {}) =>
    apiRequest<ExtendedAnalytics>(`/analytics/extended${qs(params)}`),
};
