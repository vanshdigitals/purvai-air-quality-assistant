export type AqiCategory = "good" | "satisfactory" | "moderate" | "poor" | "very_poor" | "severe";

export type MemberKind = "adult" | "child_u12" | "adult_65p" | "heart_lung" | "outdoor_worker";

export type CommuteMode = "metro" | "bus" | "car" | "scooter" | "auto" | "cycle" | "walk" | "none";

export interface ApiErrorBody {
  error?: {
    code?: string;
    message?: string;
    request_id?: string;
  };
}

export interface HealthResponse {
  status: "ok" | "degraded";
  app: string;
  version: string;
  mode: "local" | "demo";
  ai_available?: boolean;
  database: {
    status: "ok" | "error";
    storage: "persistent" | "temporary";
    schema_revision: string | null;
  };
  time: string;
}

export interface MemberInput {
  kind: MemberKind;
  count: number;
}

export interface LocationPayload {
  label: string;
  lat: number;
  lon: number;
  city?: string | null;
  admin1?: string | null;
  admin2?: string | null;
}

export interface HouseholdSettingsPayload {
  theme: "light" | "dark" | "system";
  commute_mode: CommuteMode;
  ai_enabled: boolean;
  save_chat: boolean;
  reduce_motion: boolean;
}

export interface HouseholdPayload {
  members: MemberInput[];
  location: LocationPayload;
  settings: HouseholdSettingsPayload;
}

export interface HouseholdResponse extends HouseholdPayload {
  id: string;
  mode: "local" | "demo";
  updated_at: string;
}

export interface GeocodingResult {
  label: string;
  lat: number;
  lon: number;
  city: string | null;
  admin1: string | null;
  admin2: string | null;
  nearest_station_km: number | null;
}

export interface VerdictAction {
  action_id: string;
  text: string;
  tag: "rule";
}

export interface Verdict {
  level: AqiCategory;
  household_level: AqiCategory;
  headline: string;
  action_ids: string[];
  actions: VerdictAction[];
}

export interface PollutantReading {
  value: number;
  unit: string;
  sub_index: number;
}

export interface GrapInfo {
  stage: string;
  order_date: string;
  source_url: string;
}

export interface AirQualityResponse {
  aqi: number;
  aqi_is_floor: boolean;
  category: AqiCategory;
  scale: "CPCB_NAQI";
  source_label: "Measured" | "Modelled" | "Estimated";
  source: {
    provider: string;
    station: string | null;
    distance_km: number | null;
  };
  observed_at: string;
  age_minutes: number;
  stale: boolean;
  indicative: boolean;
  served_from_cache: boolean;
  dominant_pollutant: string;
  pollutants: Record<string, PollutantReading>;
  verdict: Verdict;
  grap: GrapInfo | null;
  attribution: string[];
}

export interface ForecastHour {
  time: string;
  aqi: number;
  aqi_is_floor: boolean;
  category: AqiCategory;
  dominant_pollutant: string;
}

export interface AirForecastResponse {
  scale: "CPCB_NAQI";
  source_label: "Modelled";
  indicative: boolean;
  attribution: string[];
  generated_at: string;
  hours: ForecastHour[];
  lowest: {
    time: string;
    aqi: number;
    category: AqiCategory;
  };
}

export interface PlanItem {
  action_id: string;
  text: string;
  why?: string | null;
  tag: "rule" | "ai_wording";
}

export interface PlanPeriod {
  period: "morning" | "afternoon" | "evening" | "night";
  start: string;
  end: string;
  level: AqiCategory;
  aqi: number;
  past: boolean;
  items: PlanItem[];
}

export interface DailyPlanResponse {
  plan_date: string;
  day: "today" | "tomorrow";
  generated_by: "rules" | "gemini" | "groq" | "template";
  generated_at: string;
  source_label: "Measured" | "Modelled" | "Estimated";
  summary?: string | null;
  note?: string | null;
  periods: PlanPeriod[];
}

export interface HomeAirCalcRequest {
  length_m: number;
  width_m: number;
  height_m: number;
  cadr_m3h: number;
}

export interface HomeAirCalcResponse {
  volume_m3: number;
  ach: number;
  target_ach: number;
  meets_target: boolean;
  cadr_needed_m3h: number;
}

export interface HomeAirTip {
  tip_id: string;
  text: string;
  tag?: "rule" | "ai_wording";
}

export interface HomeAirTipsResponse {
  level: AqiCategory;
  generated_by?: "rules" | "gemini" | "groq" | "template";
  tips: HomeAirTip[];
  ventilation_hour: string | null;
}

export type DataCitedKind = "aqi" | "category" | "pollutant" | "forecast" | "grap" | "source";

export interface ChatRecommendation {
  action_id: string;
  title: string;
  why: string;
  tag: "rule" | "ai_wording";
}

export interface ChatResponse {
  schema_version: "1.0";
  verdict_level: AqiCategory;
  answer: string;
  data_cited: DataCitedKind[];
  recommendations: ChatRecommendation[];
  needs_doctor_note: boolean;
  out_of_scope: boolean;
  generated_by: "gemini" | "groq" | "template";
  note?: string | null;
  grounding_note?: string | null;
  aqi: number;
  category: AqiCategory;
  source_label: "Measured" | "Modelled" | "Estimated";
  observed_at: string;
  age_minutes: number;
  stale: boolean;
  grap_stage?: string | null;
}

export interface ConversationMessage {
  id: number;
  role: "user" | "assistant";
  text: string;
  generated_by: "user" | "gemini" | "groq" | "template";
  created_at: string;
}

export interface ConversationsResponse {
  messages: ConversationMessage[];
}

export interface ActivityItem {
  id: number;
  kind: string;
  mode: string | null;
  replaced_mode: string | null;
  distance_km: number | null;
  hours: number | null;
  co2_saved_g: number | null;
  occurred_at: string;
}

export interface ActivityCreateInput {
  kind: string;
  mode?: string | null;
  replaced_mode?: string | null;
  distance_km?: number | null;
  hours?: number | null;
}

export interface ImpactSummary {
  trips: number;
  co2_saved_g: number;
  co2_saved_kg: number;
  distance_km: number;
  days: number;
}

export interface BackupItem {
  filename: string;
  byte_size: number;
  created_at: string;
}

export interface ImportDryRunResponse {
  dry_run: true;
  counts: {
    members: number;
    locations: number;
    activities: number;
  };
}

export interface ImportApplyResponse {
  dry_run: false;
  imported: {
    members: number;
    locations: number;
    activities: number;
  };
}
