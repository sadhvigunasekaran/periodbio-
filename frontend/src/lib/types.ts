export type PhaseKey = 'menstrual' | 'follicular' | 'ovulation' | 'luteal';
export type FlowIntensity = 'spotting' | 'light' | 'moderate' | 'heavy';
export type DietaryPreference =
  | 'indian_balanced'
  | 'vegetarian'
  | 'vegan'
  | 'eggetarian'
  | 'pescatarian'
  | 'general';

export interface UserPreferences {
  dietary_preference: DietaryPreference;
  unit_system: 'metric' | 'imperial';
  show_scientific_disclaimers: boolean;
  cycle_reminders_enabled: boolean;
}

export interface UserProfile {
  id: string;
  email: string;
  full_name: string;
  default_cycle_length: number;
  default_period_length: number;
  age_years: number | null;
  height_cm: number | null;
  weight_kg: number | null;
  preferences: UserPreferences;
}

export interface PhaseWindow {
  key: PhaseKey;
  name: string;
  start_day: number;
  end_day: number;
  length: number;
  color: string;
}

export interface CycleHistorySummary {
  total_periods_logged: number;
  observed_cycle_lengths: number[];
  average_cycle_length: number | null;
  effective_cycle_length: number;
  variability_days: number | null;
  regularity_status: 'insufficient_data' | 'regular' | 'irregular';
  prediction_window_plus_minus_days: number;
  uncertainty_message: string;
}

export interface CycleStatus {
  has_period_data: boolean;
  is_estimate: boolean;
  cycle_day: number;
  effective_cycle_length: number;
  period_length: number;
  phase_key: PhaseKey;
  phase_name: string;
  phase_color: string;
  hormones: string[];
  phase_windows: PhaseWindow[];
  last_period_date: string | null;
  projected_cycle_start: string | null;
  estimated_next_period: string | null;
  days_until_next_period: number | null;
  estimated_ovulation_date: string | null;
  is_projected_forward: boolean;
  cycles_elapsed_since_last_log: number;
  history: CycleHistorySummary;
  disclaimer: string;
}

export interface PeriodLog {
  id: string;
  start_date: string;
  end_date: string | null;
  flow_intensity: FlowIntensity;
  notes: string | null;
  duration_days: number | null;
}

export interface CalendarDay {
  day_date: string;
  cycle_day: number | null;
  phase_key: PhaseKey | null;
  phase_color: string | null;
  is_logged_period: boolean;
  is_predicted_period: boolean;
  is_estimated_ovulation: boolean;
  is_today: boolean;
}

export interface CalendarMonth {
  year: number;
  month: number;
  is_estimate: boolean;
  days: CalendarDay[];
  disclaimer: string;
}

export interface SymptomOption {
  id: string;
  name: string;
  emoji: string;
}

export interface SymptomLog {
  id: string;
  log_date: string;
  symptoms: string[];
  mood: number;
  energy: number;
  notes: string | null;
  cycle_day_snapshot: number | null;
  phase_snapshot: PhaseKey | null;
  logged_at: string | null;
}

export interface SymptomAnalytics {
  total_logs: number;
  top_symptoms: {
    symptom: string;
    count: number;
    phases: Record<string, number>;
  }[];
  by_phase: {
    phase: PhaseKey;
    entries: number;
    avg_mood: number;
    avg_energy: number;
  }[];
  recent_trend: {
    date: string;
    mood: number;
    energy: number;
    symptom_count: number;
    phase: PhaseKey | null;
  }[];
}

export interface FoodSuggestion {
  emoji: string;
  name: string;
  reason: string;
}

export interface MacroTarget {
  name: string;
  percent: number;
  grams: number;
}

export interface NutrientIndicator {
  name: string;
  level_pct: number;
  color: string;
  status_label: string;
  food_sources: string;
}

export interface GlycemicFood {
  name: string;
  glycemic_tier: 'low' | 'high';
}

export interface PhasePhysiology {
  key: PhaseKey;
  name: string;
  color: string;
  hormones: string[];
  foods: FoodSuggestion[];
  base_bmr_kcal: number;
  bmr_source_label: string;
  bmr_shift_kcal: number;
  estimated_total_kcal: number;
  bmr_explanation: string;
  macros: MacroTarget[];
  nutrients: NutrientIndicator[];
  insulin_meter_pos: number;
  insulin_description: string;
  glycemic_foods: GlycemicFood[];
  hepatic_clearance_pct: number;
  hepatic_clearance_description: string;
  hepatic_support_foods: string[];
  is_illustrative_indicator: boolean;
}

export interface DailyInsights {
  cycle: CycleStatus;
  physiology: PhasePhysiology;
  educational_disclaimer: string;
  medical_disclaimer: string;
}

export interface LearnPhase {
  key: PhaseKey;
  name: string;
  color: string;
  biology: string;
  practical_tip: string;
  default_day_range: string;
}

export interface AIMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  model_used: string | null;
  created_at: string | null;
}

export interface ConversationSummary {
  id: string;
  title: string;
  context_type: 'chat' | 'daily_insight' | 'symptom_advice';
  updated_at: string | null;
}

export interface ConversationDetail extends ConversationSummary {
  messages: AIMessage[];
}

export interface BioPulseReply {
  ok: boolean;
  reply: string;
  model_used: string;
  finish_reason?: string | null;
  fallback_used: boolean;
  error_code: string | null;
  conversation_id: string | null;
  disclaimer: string;
}

export interface LocalAuthResponse {
  access_token: string;
  token_type: string;
  user_id: string;
  email: string;
  full_name: string;
}

export interface HealthResponse {
  status: string;
  service: string;
  environment: string;
  db_backend: string;
  biopulse_configured: boolean;
  biopulse_model: string;
}
