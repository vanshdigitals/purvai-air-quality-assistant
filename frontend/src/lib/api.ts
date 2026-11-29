import { apiFetch, apiJson } from "./apiClient";
import type {
  AirForecastResponse,
  AirQualityResponse,
  ChatResponse,
  ConversationsResponse,
  DailyPlanResponse,
  GeocodingResult,
  HealthResponse,
  HomeAirCalcRequest,
  HomeAirCalcResponse,
  HomeAirTipsResponse,
  HouseholdPayload,
  HouseholdResponse,
} from "./apiTypes";

export * from "./apiTypes";
export {
  ApiError,
  HOUSEHOLD_STORAGE_KEY,
  apiFetch,
  apiJson,
  getOrCreateDemoHouseholdId,
} from "./apiClient";
export * from "./apiData";

export function fetchHealth(): Promise<HealthResponse> {
  return apiFetch<HealthResponse>("/health");
}

export function fetchHousehold(): Promise<HouseholdResponse> {
  return apiFetch<HouseholdResponse>("/household");
}

export function saveHousehold(payload: HouseholdPayload): Promise<HouseholdResponse> {
  return apiJson<HouseholdResponse>("/household", "PUT", payload);
}

export function searchLocations(query: string): Promise<GeocodingResult[]> {
  return apiFetch<GeocodingResult[]>(`/locations/search?q=${encodeURIComponent(query)}`);
}

export function fetchAir(lat: number, lon: number): Promise<AirQualityResponse> {
  return apiFetch<AirQualityResponse>(`/air?lat=${lat}&lon=${lon}`);
}

export function fetchAirForecast(
  lat: number,
  lon: number,
  hours = 12
): Promise<AirForecastResponse> {
  return apiFetch<AirForecastResponse>(`/air/forecast?lat=${lat}&lon=${lon}&hours=${hours}`);
}

export function buildPlan(day: "today" | "tomorrow", rebuild = false): Promise<DailyPlanResponse> {
  return apiJson<DailyPlanResponse>("/plan", "POST", { day, rebuild });
}

export function calcHomeAir(payload: HomeAirCalcRequest): Promise<HomeAirCalcResponse> {
  return apiJson<HomeAirCalcResponse>("/home-air/calc", "POST", payload);
}

export function fetchHomeAirTips(lat: number, lon: number): Promise<HomeAirTipsResponse> {
  return apiFetch<HomeAirTipsResponse>(`/home-air/tips?lat=${lat}&lon=${lon}`);
}

export function postChat(message: string): Promise<ChatResponse> {
  return apiJson<ChatResponse>("/chat", "POST", { message });
}

export function fetchConversations(): Promise<ConversationsResponse> {
  return apiFetch<ConversationsResponse>("/conversations");
}

export function deleteConversations(): Promise<void> {
  return apiFetch<unknown>("/conversations", {
    method: "DELETE",
  }).then(() => undefined);
}
