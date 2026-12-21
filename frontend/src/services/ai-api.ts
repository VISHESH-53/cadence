import { apiRequest } from "@/lib/api-client";
import type { MessageResponse } from "@/types/api";
import type {
  AIBriefing,
  AIChatResponse,
  AIConversationDetail,
  AIConversationSummary,
  AIDailyPlan,
  AIMemory,
  AIProfile,
  AIReview,
  AIStatus,
  AIUsageSummary,
  BootstrapApplyResponse,
  BootstrapBlueprint,
  BootstrapPreviewResponse,
  MemoryCategory,
  OnboardingMessageResponse,
  OnboardingStartResponse,
  ProposedAction,
  SavedLocation,
  TransportMode,
  TravelPlan,
} from "@/types/ai-lifeos";

export const aiApi = {
  status: () => apiRequest<AIStatus>("/ai/status"),
  usage: () => apiRequest<AIUsageSummary>("/ai/usage"),
  exportContext: () => apiRequest<Record<string, unknown>>("/ai/export"),

  // Onboarding
  startOnboarding: () => apiRequest<OnboardingStartResponse>("/ai/onboarding/start", { method: "POST" }),
  sendOnboardingMessage: (body: {
    conversation_id: string;
    message?: string;
    skip?: boolean;
    structured_data?: Record<string, unknown>;
  }) => apiRequest<OnboardingMessageResponse>("/ai/onboarding/message", { method: "POST", body }),
  completeOnboarding: (sync_existing_data = true) =>
    apiRequest<AIProfile>("/ai/onboarding/complete", { method: "POST", body: { sync_existing_data } }),

  // Profile & Memory
  getProfile: () => apiRequest<AIProfile>("/ai/profile"),
  updateProfile: (body: Record<string, unknown>) =>
    apiRequest<AIProfile>("/ai/profile", { method: "PATCH", body }),
  listMemories: (category?: string) =>
    apiRequest<AIMemory[]>(`/ai/memories${category ? `?category=${encodeURIComponent(category)}` : ""}`),
  createMemory: (body: {
    category: MemoryCategory;
    memory_key: string;
    memory_value: string;
    is_user_confirmed?: boolean;
  }) => apiRequest<AIMemory>("/ai/memories", { method: "POST", body }),
  updateMemory: (
    id: string,
    body: { memory_value?: string; category?: MemoryCategory; is_user_confirmed?: boolean }
  ) => apiRequest<AIMemory>(`/ai/memories/${id}`, { method: "PATCH", body }),
  deleteMemory: (id: string) => apiRequest<MessageResponse>(`/ai/memories/${id}`, { method: "DELETE" }),
  resetMemories: () => apiRequest<MessageResponse>("/ai/memories/reset", { method: "POST" }),

  // Saved Locations (encrypted address server-side)
  listLocations: () => apiRequest<SavedLocation[]>("/ai/locations"),
  createLocation: (body: {
    label: string;
    location_type: SavedLocation["location_type"];
    city?: string;
    location_reference?: string;
    address?: string;
    default_commute_minutes?: number | null;
    preferred_mode?: TransportMode | null;
  }) => apiRequest<SavedLocation>("/ai/locations", { method: "POST", body }),
  deleteLocation: (id: string) => apiRequest<MessageResponse>(`/ai/locations/${id}`, { method: "DELETE" }),

  // Assistant & Action approval
  chat: (body: { conversation_id?: string; message: string }) =>
    apiRequest<AIChatResponse>("/ai/chat", { method: "POST", body }),
  executeAction: (body: { action_type: ProposedAction["action_type"]; payload: Record<string, unknown> }) =>
    apiRequest<{ success: boolean; message: string; entity_type?: string; entity_id?: string }>(
      "/ai/actions/execute",
      { method: "POST", body }
    ),
  listConversations: () => apiRequest<AIConversationSummary[]>("/ai/conversations"),
  getConversation: (id: string) => apiRequest<AIConversationDetail>(`/ai/conversations/${id}`),
  deleteConversation: (id: string) =>
    apiRequest<MessageResponse>(`/ai/conversations/${id}`, { method: "DELETE" }),

  // Daily Planner
  getTodayPlan: () => apiRequest<AIDailyPlan | null>("/ai/planner/today"),
  getPlanByDate: (date: string) => apiRequest<AIDailyPlan>(`/ai/planner/${date}`),
  generatePlan: (body: { plan_date?: string; note?: string; energy_level?: "low" | "normal" | "high" } = {}) =>
    apiRequest<AIDailyPlan>("/ai/planner/generate", { method: "POST", body }),
  updatePlan: (
    date: string,
    body: {
      plan_summary?: string;
      blocks: {
        id?: string;
        title?: string;
        start_time?: string;
        end_time?: string;
        activity_type?: string;
        priority?: string;
        status?: string;
        is_locked?: boolean;
        delete?: boolean;
      }[];
    }
  ) => apiRequest<AIDailyPlan>(`/ai/planner/${date}`, { method: "PATCH", body }),
  approvePlan: (date: string) =>
    apiRequest<AIDailyPlan>(`/ai/planner/${date}/approve`, { method: "POST" }),
  regeneratePlan: (date: string, body: { note?: string; energy_level?: "low" | "normal" | "high" } = {}) =>
    apiRequest<AIDailyPlan>(`/ai/planner/${date}/regenerate`, { method: "POST", body }),
  reschedulePlan: (body: {
    plan_date?: string;
    reason: string;
    wake_delay_minutes?: number;
    energy_level?: "low" | "normal" | "high";
    skip_keywords?: string[];
    urgent_task_title?: string;
    urgent_duration_minutes?: number;
  }) => apiRequest<AIDailyPlan>("/ai/planner/reschedule", { method: "POST", body }),

  // Briefings & Reviews
  getTodayBriefing: () => apiRequest<AIBriefing>("/ai/briefing/today"),
  createDailyReview: (body: {
    review_date?: string;
    accomplished: string;
    not_completed: string;
    interruptions: string;
    energy_rating: number;
    tomorrow_adjustment: string;
  }) => apiRequest<AIReview>("/ai/reviews/daily", { method: "POST", body }),
  createWeeklyReview: (body: { week_start?: string; mode: "plan" | "review" }) =>
    apiRequest<AIReview>("/ai/reviews/weekly", { method: "POST", body }),
  listReviews: (review_type?: string) =>
    apiRequest<AIReview[]>(`/ai/reviews/history${review_type ? `?review_type=${encodeURIComponent(review_type)}` : ""}`),

  // Travel Plans
  parseTravel: (text: string) =>
    apiRequest<{
      destination: string | null;
      origin: string | null;
      travel_date: string | null;
      departure_hint: string | null;
      transport_mode: TransportMode;
      missing_fields: string[];
      follow_up_question: string | null;
      routing_configured: boolean;
      route_duration_minutes: number | null;
      duration_source: string;
    }>("/ai/travel/parse", { method: "POST", body: { text } }),
  listTravel: () => apiRequest<TravelPlan[]>("/ai/travel"),
  createTravel: (body: {
    title: string;
    origin?: string;
    destination: string;
    departure_time: string;
    arrival_time?: string | null;
    return_time?: string | null;
    transport_mode: TransportMode;
    duration_minutes?: number | null;
    notes?: string;
    create_calendar_event?: boolean;
  }) => apiRequest<TravelPlan>("/ai/travel", { method: "POST", body }),
  deleteTravel: (id: string) => apiRequest<MessageResponse>(`/ai/travel/${id}`, { method: "DELETE" }),

  // One-Prompt Workspace Bootstrap
  bootstrapPreview: (prompt: string) =>
    apiRequest<BootstrapPreviewResponse>("/ai/bootstrap/preview", { method: "POST", body: { prompt } }),
  bootstrapApply: (blueprint: BootstrapBlueprint) =>
    apiRequest<BootstrapApplyResponse>("/ai/bootstrap/apply", { method: "POST", body: { blueprint } }),
};
