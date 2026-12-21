import { apiRequest } from "@/lib/api-client";
import type {
  ActivityLog,
  AnalyticsRange,
  AnalyticsResponse,
  AuthProviders,
  AuthSessionResponse,
  AuthUser,
  Category,
  ColorToken,
  DashboardResponse,
  MessageResponse,
  MetricUnit,
  NotificationItem,
  NotificationListResponse,
  PaginatedResponse,
  ProgressEntry,
  ProgressHistoryResponse,
  SessionItem,
  Tag,
  Tracker,
  TrackerPriority,
  TrackerQueryParams,
  TrackerStatus,
  UserPreferences,
} from "@/types/api";

function buildQuery(params: Record<string, string | number | boolean | null | undefined>): string {
  const qs = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) {
    if (v !== undefined && v !== null && v !== "") {
      qs.set(k, String(v));
    }
  }
  const str = qs.toString();
  return str ? `?${str}` : "";
}

export const authApi = {
  csrf: () => apiRequest<{ csrf_token: string }>("/auth/csrf", { skipAuthRefresh: true }),
  providers: () => apiRequest<AuthProviders>("/auth/providers", { skipAuthRefresh: true }),
  register: (payload: {
    full_name: string;
    email: string;
    password: string;
    confirm_password: string;
    accept_terms: boolean;
  }) =>
    apiRequest<AuthSessionResponse>("/auth/register", {
      method: "POST",
      body: payload,
      skipAuthRefresh: true,
    }),
  login: (payload: { email: string; password: string; remember_me: boolean }) =>
    apiRequest<AuthSessionResponse>("/auth/login", {
      method: "POST",
      body: payload,
      skipAuthRefresh: true,
    }),
  googleLogin: (id_token: string, remember_me = true) =>
    apiRequest<AuthSessionResponse>("/auth/google", {
      method: "POST",
      body: { id_token, remember_me },
      skipAuthRefresh: true,
    }),
  logout: () => apiRequest<MessageResponse>("/auth/logout", { method: "POST", skipAuthRefresh: true }),
  forgotPassword: (email: string) =>
    apiRequest<MessageResponse>("/auth/forgot-password", {
      method: "POST",
      body: { email },
      skipAuthRefresh: true,
    }),
  resetPassword: (payload: { token: string; new_password: string; confirm_password: string }) =>
    apiRequest<MessageResponse>("/auth/reset-password", {
      method: "POST",
      body: payload,
      skipAuthRefresh: true,
    }),
  verifyEmail: (token: string) =>
    apiRequest<MessageResponse>("/auth/verify-email", {
      method: "POST",
      body: { token },
      skipAuthRefresh: true,
    }),
  resendVerification: (email?: string) =>
    apiRequest<MessageResponse>("/auth/resend-verification", {
      method: "POST",
      body: email ? { email } : {},
    }),
};

export const usersApi = {
  me: () => apiRequest<AuthUser>("/users/me"),
  updateMe: (payload: {
    full_name?: string;
    email?: string;
    job_title?: string;
    timezone?: string;
    bio?: string;
  }) => apiRequest<AuthUser>("/users/me", { method: "PATCH", body: payload }),
  updatePassword: (payload: {
    current_password?: string;
    new_password: string;
    confirm_password: string;
  }) => apiRequest<MessageResponse>("/users/me/password", { method: "PATCH", body: payload }),
  uploadAvatar: (file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return apiRequest<AuthUser>("/users/me/avatar", { method: "POST", body: fd });
  },
  removeAvatar: () => apiRequest<AuthUser>("/users/me/avatar", { method: "DELETE" }),
  updatePreferences: (payload: Partial<UserPreferences>) =>
    apiRequest<UserPreferences>("/users/me/preferences", { method: "PATCH", body: payload }),
  sessions: () => apiRequest<SessionItem[]>("/users/me/sessions"),
  revokeSession: (id: string) =>
    apiRequest<MessageResponse>(`/users/me/sessions/${id}`, { method: "DELETE" }),
  revokeOtherSessions: () => apiRequest<MessageResponse>("/users/me/sessions", { method: "DELETE" }),
  disconnectGoogle: () => apiRequest<AuthUser>("/users/me/google", { method: "DELETE" }),
  deleteAccount: (payload: { password?: string; confirmation: string }) =>
    apiRequest<MessageResponse>("/users/me", { method: "DELETE", body: payload }),
};

export const categoriesApi = {
  list: () => apiRequest<Category[]>("/categories"),
  create: (payload: { name: string; color: ColorToken; description?: string }) =>
    apiRequest<Category>("/categories", { method: "POST", body: payload }),
  update: (id: string, payload: { name?: string; color?: ColorToken; description?: string }) =>
    apiRequest<Category>(`/categories/${id}`, { method: "PATCH", body: payload }),
  delete: (id: string) => apiRequest<MessageResponse>(`/categories/${id}`, { method: "DELETE" }),
};

export const tagsApi = {
  list: () => apiRequest<Tag[]>("/tags"),
  create: (payload: { name: string; color: ColorToken }) =>
    apiRequest<Tag>("/tags", { method: "POST", body: payload }),
  delete: (id: string) => apiRequest<MessageResponse>(`/tags/${id}`, { method: "DELETE" }),
};

export const trackersApi = {
  list: (params: TrackerQueryParams = {}) =>
    apiRequest<PaginatedResponse<Tracker>>(
      `/trackers${buildQuery({
        page: params.page,
        page_size: params.page_size,
        q: params.q,
        status: params.status,
        priority: params.priority,
        category_id: params.category_id,
        tag_id: params.tag_id,
        archived: params.archived,
        overdue: params.overdue,
        sort_by: params.sort_by,
        sort_dir: params.sort_dir,
      })}`
    ),
  get: (id: string) => apiRequest<Tracker>(`/trackers/${id}`),
  create: (payload: {
    title: string;
    description?: string;
    category_id?: string | null;
    tag_ids?: string[];
    status?: TrackerStatus;
    priority?: TrackerPriority;
    metric_unit?: MetricUnit;
    custom_unit_label?: string;
    target_value?: number;
    current_value?: number;
    start_date?: string | null;
    due_date?: string | null;
  }) => apiRequest<Tracker>("/trackers", { method: "POST", body: payload }),
  update: (
    id: string,
    payload: {
      title?: string;
      description?: string;
      category_id?: string | null;
      clear_category?: boolean;
      tag_ids?: string[];
      status?: TrackerStatus;
      priority?: TrackerPriority;
      metric_unit?: MetricUnit;
      custom_unit_label?: string;
      target_value?: number;
      start_date?: string | null;
      due_date?: string | null;
      clear_due_date?: boolean;
    }
  ) => apiRequest<Tracker>(`/trackers/${id}`, { method: "PATCH", body: payload }),
  archive: (id: string) => apiRequest<Tracker>(`/trackers/${id}/archive`, { method: "POST" }),
  restore: (id: string) => apiRequest<Tracker>(`/trackers/${id}/restore`, { method: "POST" }),
  delete: (id: string, hard = false) =>
    apiRequest<MessageResponse>(`/trackers/${id}${hard ? "?hard=true" : ""}`, { method: "DELETE" }),
  logProgress: (
    trackerId: string,
    payload: { mode: "set" | "increment"; value: number; note?: string; entry_date?: string }
  ) =>
    apiRequest<{ entry: ProgressEntry; tracker: Tracker }>(`/trackers/${trackerId}/progress`, {
      method: "POST",
      body: payload,
    }),
  progressHistory: (trackerId: string, page = 1, page_size = 25) =>
    apiRequest<ProgressHistoryResponse>(
      `/trackers/${trackerId}/progress${buildQuery({ page, page_size })}`
    ),
  deleteProgressEntry: (trackerId: string, entryId: string) =>
    apiRequest<Tracker>(`/trackers/${trackerId}/progress/${entryId}`, { method: "DELETE" }),
};

export const insightsApi = {
  dashboard: () => apiRequest<DashboardResponse>("/dashboard"),
  analytics: (range: AnalyticsRange) =>
    apiRequest<AnalyticsResponse>(`/analytics${buildQuery({ range })}`),
  activity: (params: { page?: number; page_size?: number; action?: string; tracker_id?: string } = {}) =>
    apiRequest<PaginatedResponse<ActivityLog>>(`/activity${buildQuery(params)}`),
  notifications: (params: { page?: number; page_size?: number; unread_only?: boolean } = {}) =>
    apiRequest<NotificationListResponse>(`/notifications${buildQuery(params)}`),
  markNotificationRead: (id: string, is_read: boolean) =>
    apiRequest<NotificationItem>(`/notifications/${id}`, { method: "PATCH", body: { is_read } }),
  markAllNotificationsRead: () =>
    apiRequest<MessageResponse>("/notifications/read-all", { method: "POST" }),
  deleteNotification: (id: string) =>
    apiRequest<MessageResponse>(`/notifications/${id}`, { method: "DELETE" }),
};
