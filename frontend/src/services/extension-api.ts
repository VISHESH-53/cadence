import { apiRequest } from "@/lib/api-client";

export type ScreenTimeCategory = "productive" | "neutral" | "distracting";
export type AutomationTriggerType = "leetcode_accepted" | "video_completed" | "domain_minutes";
export type AutomationTargetType = "habit" | "task" | "tracker";

export interface ExtensionToken {
  id: string;
  label: string;
  token_prefix: string;
  last_used_at: string | null;
  revoked_at: string | null;
  created_at: string;
}

export interface ExtensionTokenCreated extends ExtensionToken {
  raw_token: string;
}

export interface AutomationRule {
  id: string;
  name: string;
  trigger_type: AutomationTriggerType;
  domain_filter: string | null;
  keyword_filter: string | null;
  threshold_minutes: number;
  target_type: AutomationTargetType;
  target_id: string;
  target_label: string | null;
  increment_value: number;
  auto_apply: boolean;
  enabled: boolean;
  created_at: string;
  updated_at: string;
}

export interface AutomationEvent {
  id: string;
  rule_id: string | null;
  trigger_type: string;
  external_ref: string;
  event_date: string;
  title: string;
  status: "applied" | "pending" | "undone" | "rejected";
  applied_entity_type: string | null;
  applied_entity_id: string | null;
  metadata_json: Record<string, unknown>;
  created_at: string;
}

export interface DomainBreakdownItem {
  domain: string;
  category: ScreenTimeCategory;
  seconds_active: number;
  minutes_active: number;
  share_pct?: number;
}

export interface ScreenTimeWeekDayPoint {
  date: string;
  weekday_short: string;
  day_num: number;
  total_seconds: number;
  total_minutes: number;
  productive_minutes: number;
  neutral_minutes: number;
  distracting_minutes: number;
}

export interface ScreenTimeDailyView {
  date: string;
  today: string;
  total_seconds: number;
  productive_seconds: number;
  neutral_seconds: number;
  distracting_seconds: number;
  focus_ratio_pct: number;
  prev_day_total_seconds: number;
  domains: DomainBreakdownItem[];
  week_strip: ScreenTimeWeekDayPoint[];
  events: AutomationEvent[];
}

export interface ScreenTimeDailyPoint {
  date: string;
  label: string;
  productive_minutes: number;
  neutral_minutes: number;
  distracting_minutes: number;
  total_minutes: number;
}

export interface ScreenTimeSummary {
  days: number;
  total_seconds: number;
  productive_seconds: number;
  neutral_seconds: number;
  distracting_seconds: number;
  focus_ratio_pct: number;
  top_domains: DomainBreakdownItem[];
  daily_series: ScreenTimeDailyPoint[];
  recent_events: AutomationEvent[];
}

export const extensionApi = {
  listTokens: () => apiRequest<ExtensionToken[]>("/extension/tokens"),
  createToken: (label: string) =>
    apiRequest<ExtensionTokenCreated>("/extension/tokens", { method: "POST", body: { label } }),
  revokeToken: (id: string) => apiRequest<void>(`/extension/tokens/${id}`, { method: "DELETE" }),

  listRules: () => apiRequest<AutomationRule[]>("/extension/rules"),
  createRule: (body: {
    name: string;
    trigger_type: AutomationTriggerType;
    domain_filter?: string | null;
    keyword_filter?: string | null;
    threshold_minutes: number;
    target_type: AutomationTargetType;
    target_id: string;
    increment_value: number;
    auto_apply: boolean;
  }) => apiRequest<AutomationRule>("/extension/rules", { method: "POST", body }),
  updateRule: (id: string, body: Partial<{ enabled: boolean; auto_apply: boolean }>) =>
    apiRequest<AutomationRule>(`/extension/rules/${id}`, { method: "PATCH", body }),
  deleteRule: (id: string) => apiRequest<void>(`/extension/rules/${id}`, { method: "DELETE" }),

  listEvents: (limit = 20) => apiRequest<AutomationEvent[]>(`/extension/events?limit=${limit}`),
  approveEvent: (id: string) =>
    apiRequest<AutomationEvent>(`/extension/events/${id}/approve`, { method: "POST" }),
  undoEvent: (id: string) =>
    apiRequest<AutomationEvent>(`/extension/events/${id}/undo`, { method: "POST" }),

  summary: (days = 7) => apiRequest<ScreenTimeSummary>(`/extension/summary?days=${days}`),
  daily: (date?: string) =>
    apiRequest<ScreenTimeDailyView>(`/extension/daily${date ? `?date=${encodeURIComponent(date)}` : ""}`),
  updateDomainCategory: (domain: string, category: ScreenTimeCategory) =>
    apiRequest<{ domain: string; category: ScreenTimeCategory; updated_rows: number }>(
      "/extension/domains/category",
      { method: "PATCH", body: { domain, category } }
    ),
};
