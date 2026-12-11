import { supabase } from './supabase';
import type {
  BioPulseReply,
  CalendarMonth,
  ConversationDetail,
  ConversationSummary,
  CycleStatus,
  DailyInsights,
  DietaryPreference,
  FlowIntensity,
  HealthResponse,
  LearnPhase,
  LocalAuthResponse,
  PeriodLog,
  PhasePhysiology,
  SymptomAnalytics,
  SymptomLog,
  SymptomOption,
  UserProfile,
} from './types';

function resolveApiBaseUrl(): string {
  const configured = (
    (import.meta.env.VITE_API_BASE_URL as string | undefined) ?? 'http://127.0.0.1:8000'
  ).replace(/\/+$/, '');

  // If opened from another device on local Wi-Fi (e.g. phone at http://192.168.x.x:5173)
  // while env points to localhost/127.0.0.1, route API calls to the same LAN host automatically.
  if (typeof window !== 'undefined') {
    const pageHost = window.location.hostname;
    const isPageLocalhost = pageHost === 'localhost' || pageHost === '127.0.0.1';
    if (!isPageLocalhost) {
      try {
        const parsed = new URL(configured);
        if (parsed.hostname === 'localhost' || parsed.hostname === '127.0.0.1') {
          parsed.hostname = pageHost;
          return parsed.toString().replace(/\/+$/, '');
        }
      } catch {
        // Fall back to configured URL
      }
    }
  }
  return configured;
}

const API_BASE_URL = resolveApiBaseUrl();

export const LOCAL_TOKEN_STORAGE_KEY = 'periodbio_local_access_token';

// Kept in sync by AuthContext so API requests never re-enter supabase.auth.getSession()
// (avoiding supabase-js v2 navigator.locks deadlocks on mobile/iOS and parallel requests).
let activeAccessToken: string | null = null;

type UnauthorizedHandler = (reason: string) => void;
let unauthorizedHandler: UnauthorizedHandler | null = null;
let refreshInFlight: Promise<string | null> | null = null;

const SESSION_EXPIRED_MESSAGE = 'Your session has expired or was signed out. Please sign in again.';

export function setActiveAccessToken(token: string | null): void {
  activeAccessToken = token;
}

export function setUnauthorizedHandler(handler: UnauthorizedHandler | null): void {
  unauthorizedHandler = handler;
}

async function resolveAccessToken(): Promise<string | null> {
  if (activeAccessToken) return activeAccessToken;
  if (supabase) {
    const {
      data: { session },
    } = await supabase.auth.getSession();
    if (session?.access_token) {
      activeAccessToken = session.access_token;
      return session.access_token;
    }
    return null;
  }
  return localStorage.getItem(LOCAL_TOKEN_STORAGE_KEY);
}

async function tryRefreshSupabaseToken(): Promise<string | null> {
  if (!supabase) return null;
  if (refreshInFlight) return refreshInFlight;

  const client = supabase;
  refreshInFlight = (async () => {
    try {
      const { data, error } = await client.auth.refreshSession();
      if (!error && data.session?.access_token) {
        activeAccessToken = data.session.access_token;
        return data.session.access_token;
      }
      return null;
    } catch {
      return null;
    } finally {
      refreshInFlight = null;
    }
  })();

  return refreshInFlight;
}

function handleExpiredSession(): void {
  activeAccessToken = null;
  try {
    localStorage.removeItem(LOCAL_TOKEN_STORAGE_KEY);
  } catch {
    // Ignore storage access errors in restricted browser contexts
  }
  unauthorizedHandler?.(SESSION_EXPIRED_MESSAGE);
}

export async function apiRequest<T>(
  path: string,
  options: {
    method?: string;
    body?: unknown;
    requireAuth?: boolean;
    tokenOverride?: string;
    timeoutMs?: number;
  } = {},
): Promise<T> {
  const { method = 'GET', body, requireAuth = true, tokenOverride, timeoutMs = 15000 } = options;
  let currentToken: string | null = null;
  if (requireAuth) {
    currentToken = tokenOverride ?? (await resolveAccessToken());
  }

  const maxAttempts = requireAuth && !tokenOverride && supabase ? 2 : 1;
  let res: Response | null = null;

  for (let attempt = 0; attempt < maxAttempts; attempt++) {
    const headers: Record<string, string> = {
      'Content-Type': 'application/json',
    };
    if (requireAuth && currentToken) {
      headers.Authorization = `Bearer ${currentToken}`;
    }

    const controller = new AbortController();
    const timerId = window.setTimeout(() => controller.abort(), timeoutMs);

    try {
      res = await fetch(`${API_BASE_URL}${path}`, {
        method,
        headers,
        body: body !== undefined ? JSON.stringify(body) : undefined,
        signal: controller.signal,
      });
    } catch (err) {
      if (err instanceof DOMException && err.name === 'AbortError') {
        throw new Error('Request timed out reaching PeriodBio API. Please check your connection and try again.');
      }
      throw new Error(`Could not reach PeriodBio API at ${API_BASE_URL}. Confirm the backend is running.`);
    } finally {
      window.clearTimeout(timerId);
    }

    if (res.status === 401 && requireAuth && !tokenOverride) {
      if (attempt === 0 && supabase) {
        const refreshedToken = await tryRefreshSupabaseToken();
        if (refreshedToken) {
          currentToken = refreshedToken;
          continue;
        }
      }
      handleExpiredSession();
      throw new Error(SESSION_EXPIRED_MESSAGE);
    }

    break;
  }

  if (!res) {
    throw new Error('Unexpected empty response from PeriodBio API.');
  }

  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const errJson = (await res.json()) as { detail?: string | { msg?: string }[] };
      if (typeof errJson.detail === 'string') {
        detail = errJson.detail;
      } else if (Array.isArray(errJson.detail) && errJson.detail[0]?.msg) {
        detail = errJson.detail[0].msg;
      }
    } catch {
      // ignore non-JSON body
    }
    throw new Error(detail);
  }

  if (res.status === 204) {
    return undefined as T;
  }
  return (await res.json()) as T;
}

// ── Health & Local Auth ──────────────────────────────────────────────────────

export const fetchApiHealth = () =>
  apiRequest<HealthResponse>('/health', { requireAuth: false });

export const localRegister = (payload: {
  full_name: string;
  email: string;
  password: string;
  last_period_date?: string | null;
  cycle_length?: number;
  period_length?: number;
}) =>
  apiRequest<LocalAuthResponse>('/api/v1/auth/register', {
    method: 'POST',
    body: payload,
    requireAuth: false,
  });

export const localLogin = (payload: { email: string; password: string }) =>
  apiRequest<LocalAuthResponse>('/api/v1/auth/login', {
    method: 'POST',
    body: payload,
    requireAuth: false,
  });

export const fetchLocalMe = (tokenOverride?: string) =>
  apiRequest<{ user_id: string; email: string; full_name: string }>('/api/v1/auth/me', {
    tokenOverride,
  });

// ── Profile & Preferences ────────────────────────────────────────────────────

export const fetchProfile = () => apiRequest<UserProfile>('/api/v1/profile');

export const updateProfile = (payload: {
  full_name?: string;
  default_cycle_length?: number;
  default_period_length?: number;
  age_years?: number | null;
  height_cm?: number | null;
  weight_kg?: number | null;
}) => apiRequest<UserProfile>('/api/v1/profile', { method: 'PUT', body: payload });

export const updatePreferences = (payload: {
  dietary_preference?: DietaryPreference;
  unit_system?: 'metric' | 'imperial';
  show_scientific_disclaimers?: boolean;
  cycle_reminders_enabled?: boolean;
}) => apiRequest<UserProfile>('/api/v1/profile/preferences', { method: 'PUT', body: payload });

// ── Cycles & Calendar ────────────────────────────────────────────────────────

export const fetchCycleStatus = () => apiRequest<CycleStatus>('/api/v1/cycles/status');

export const fetchPeriodLogs = () => apiRequest<PeriodLog[]>('/api/v1/cycles/periods');

export const logPeriod = (payload: {
  start_date: string;
  end_date?: string | null;
  flow_intensity?: FlowIntensity;
  notes?: string | null;
  cycle_length_override?: number | null;
}) => apiRequest<PeriodLog>('/api/v1/cycles/periods', { method: 'POST', body: payload });

export const updatePeriodLog = (
  periodId: string,
  payload: { end_date?: string | null; flow_intensity?: FlowIntensity; notes?: string | null },
) => apiRequest<PeriodLog>(`/api/v1/cycles/periods/${periodId}`, { method: 'PATCH', body: payload });

export const deletePeriodLog = (periodId: string) =>
  apiRequest<void>(`/api/v1/cycles/periods/${periodId}`, { method: 'DELETE' });

export const fetchCalendarMonth = (year: number, month: number) =>
  apiRequest<CalendarMonth>(`/api/v1/cycles/calendar?year=${year}&month=${month}`);

// ── Symptoms & Analytics ─────────────────────────────────────────────────────

export const fetchSymptomCatalog = () =>
  apiRequest<SymptomOption[]>('/api/v1/insights/symptoms-catalog', { requireAuth: false });

export const fetchSymptomLogs = (limit = 60) =>
  apiRequest<SymptomLog[]>(`/api/v1/symptoms?limit=${limit}`);

export const saveSymptomLog = (payload: {
  log_date: string;
  symptoms: string[];
  mood: number;
  energy: number;
  notes?: string | null;
}) => apiRequest<SymptomLog>('/api/v1/symptoms', { method: 'POST', body: payload });

export const deleteSymptomLog = (logDate: string) =>
  apiRequest<void>(`/api/v1/symptoms/${logDate}`, { method: 'DELETE' });

export const fetchSymptomAnalytics = (limit = 90) =>
  apiRequest<SymptomAnalytics>(`/api/v1/symptoms/analytics?limit=${limit}`);

// ── Insights, Nutrition & Learn ──────────────────────────────────────────────

export const fetchTodayInsights = () => apiRequest<DailyInsights>('/api/v1/insights/today');

export const fetchAllNutrition = () => apiRequest<PhasePhysiology[]>('/api/v1/insights/nutrition');

export const fetchLearnLibrary = () =>
  apiRequest<LearnPhase[]>('/api/v1/insights/learn', { requireAuth: false });

// ── BioPulse AI ──────────────────────────────────────────────────────────────

export const fetchDailyAiInsight = () =>
  apiRequest<BioPulseReply>('/api/v1/biopulse/daily-insight', { method: 'POST', timeoutMs: 75000 });

export const fetchSymptomAiAdvice = (payload: {
  symptoms: string[];
  mood: number;
  energy: number;
}) =>
  apiRequest<BioPulseReply>('/api/v1/biopulse/symptom-advice', {
    method: 'POST',
    body: payload,
    timeoutMs: 75000,
  });

export const fetchConversations = () =>
  apiRequest<ConversationSummary[]>('/api/v1/biopulse/conversations');

export const fetchConversationDetail = (conversationId: string) =>
  apiRequest<ConversationDetail>(`/api/v1/biopulse/conversations/${conversationId}`);

export const sendBioPulseChat = (payload: { message: string; conversation_id?: string | null }) =>
  apiRequest<BioPulseReply>('/api/v1/biopulse/chat', {
    method: 'POST',
    body: payload,
    timeoutMs: 75000,
  });

export const deleteConversation = (conversationId: string) =>
  apiRequest<void>(`/api/v1/biopulse/conversations/${conversationId}`, { method: 'DELETE' });
