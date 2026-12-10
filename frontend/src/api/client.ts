export interface UserProfile {
  id: string;
  name: string;
  email: string;
}

export interface AuthToken {
  access_token: string;
  token_type: string;
}

export interface TripCreate {
  starting_city: string;
  destination: string;
  start_date: string;
  end_date: string;
  budget: number;
  travellers: number;
}

export interface Trip extends Omit<TripCreate, 'starting_city'> {
  id: string;
  starting_city: string | null;
}

export interface PreferenceUpdate {
  travel_style?: string | null;
  interests?: string[] | null;
  accommodation_preference?: string | null;
  transport_preference?: string | null;
  food_preference?: string | null;
  travel_pace?: string | null;
}

export interface ItineraryRow {
  id: string;
  trip_id: string;
  day_number: number;
  title: string;
  description: string | null;
  activities: string | null;
}

export interface ResearchItem {
  category: 'destination' | 'weather' | 'transport' | 'accommodation';
  title: string;
  details: Record<string, unknown>;
  source: { name: string; url: string; kind: 'provider' | 'official' | 'data' };
}

export interface ResearchResponse {
  query: string;
  destination: string | null;
  origin: string | null;
  results: ResearchItem[];
  limitations: string[];
}

export interface HotelResult {
  name: string;
  location: string | null;
  rating: number | null;
  review_count: number | null;
  price_per_night: string | null;
  total_price: string | null;
  thumbnail: string | null;
  booking_link: string | null;
}

export interface HotelSearchResponse {
  source: string;
  results: HotelResult[];
  limitations: string[];
}

export interface AssistantMessage { role: 'user' | 'assistant'; content: string }
export interface AssistantReply { answer: string; research: ResearchResponse; follow_up_question: string | null }

export type ItineraryIntent = 'PLAN' | 'REPLAN';

export interface ItineraryGenerateRequest {
  intent: ItineraryIntent;
  user_request?: string;
}

const TOKEN_KEY = 'ravel.access_token';
const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL ||
  (import.meta.env.DEV ? 'http://localhost:8000' : '')
).replace(/\/+$/, '');

export class ApiError extends Error {
  readonly status: number;
  readonly detail: unknown;

  constructor(message: string, status: number, detail: unknown) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.detail = detail;
  }
}

export function getAccessToken(): string | null {
  return localStorage.getItem(TOKEN_KEY) || sessionStorage.getItem(TOKEN_KEY);
}

export function storeAccessToken(token: string, remember: boolean): void {
  localStorage.removeItem(TOKEN_KEY);
  sessionStorage.removeItem(TOKEN_KEY);
  (remember ? localStorage : sessionStorage).setItem(TOKEN_KEY, token);
}

export function clearAccessToken(): void {
  localStorage.removeItem(TOKEN_KEY);
  sessionStorage.removeItem(TOKEN_KEY);
}

function messageFromDetail(detail: unknown, fallback: string): string {
  if (typeof detail === 'string') return detail;
  if (Array.isArray(detail)) {
    return detail.map(item => {
      if (item && typeof item === 'object' && 'msg' in item) return String(item.msg);
      return String(item);
    }).join('; ');
  }
  if (detail && typeof detail === 'object' && 'message' in detail) {
    return String(detail.message);
  }
  return fallback;
}

async function request<T>(
  path: string,
  options: {
    method?: string;
    body?: unknown;
    authenticated?: boolean;
  } = {},
): Promise<T> {
  const headers = new Headers({ Accept: 'application/json' });
  if (options.body !== undefined) headers.set('Content-Type', 'application/json');
  if (options.authenticated !== false) {
    const token = getAccessToken();
    if (token) headers.set('Authorization', `Bearer ${token}`);
  }

  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      method: options.method || 'GET',
      headers,
      body: options.body === undefined ? undefined : JSON.stringify(options.body),
    });
  } catch {
    throw new ApiError('Cannot reach the Ravel server. Check your connection and try again.', 0, null);
  }

  let payload: unknown = null;
  if (response.status !== 204) {
    const contentType = response.headers.get('content-type') || '';
    if (contentType.includes('application/json')) {
      try {
        payload = await response.json();
      } catch {
        payload = null;
      }
    } else {
      payload = await response.text().catch(() => null);
    }
  }

  if (!response.ok) {
    const detail = payload && typeof payload === 'object' && 'detail' in payload
      ? payload.detail
      : payload;
    if (response.status === 401 && options.authenticated !== false) clearAccessToken();
    const fallback = response.status === 401
      ? 'Your session has expired. Please sign in again.'
      : `The server returned an error (${response.status}).`;
    throw new ApiError(messageFromDetail(detail, fallback), response.status, detail);
  }
  return payload as T;
}

export function registerUser(input: { name: string; email: string; password: string }): Promise<UserProfile> {
  return request<UserProfile>('/api/auth/register', {
    method: 'POST', body: input, authenticated: false,
  });
}

export async function loginUser(
  input: { email: string; password: string },
  remember: boolean,
): Promise<UserProfile> {
  const token = await request<AuthToken>('/api/auth/login', {
    method: 'POST', body: input, authenticated: false,
  });
  storeAccessToken(token.access_token, remember);
  try {
    return await getCurrentUser();
  } catch (error) {
    clearAccessToken();
    throw error;
  }
}

export function getCurrentUser(): Promise<UserProfile> {
  return request<UserProfile>('/api/auth/me');
}

export function updatePreferences(input: PreferenceUpdate): Promise<PreferenceUpdate & { id: string; user_id: string }> {
  return request<PreferenceUpdate & { id: string; user_id: string }>(
    '/api/auth/me/preferences', { method: 'PUT', body: input },
  );
}

export function createTrip(input: TripCreate): Promise<Trip> {
  return request('/api/trips', { method: 'POST', body: input });
}

export function getTrips(): Promise<Trip[]> {
  return request('/api/trips');
}

export function chatWithAssistant(input: { message: string; history: AssistantMessage[]; trip_id?: string }): Promise<AssistantReply> {
  return request('/api/assistant/chat', { method: 'POST', body: input });
}

export function getTrip(tripId: string): Promise<Trip> {
  return request(`/api/trips/${encodeURIComponent(tripId)}`);
}

export function getItineraries(tripId: string): Promise<ItineraryRow[]> {
  return request(`/trips/${encodeURIComponent(tripId)}/itineraries/`);
}

export function searchHotels(input: {
  destination: string; check_in: string; check_out: string; adults: number;
}): Promise<HotelSearchResponse> {
  const query = new URLSearchParams({ ...input, adults: String(input.adults), currency: 'INR' });
  return request<HotelSearchResponse>(`/api/hotels/search?${query.toString()}`);
}

export function generateItinerary(
  tripId: string,
  input: ItineraryGenerateRequest,
): Promise<ItineraryRow[]> {
  return request(`/trips/${encodeURIComponent(tripId)}/itineraries/generate`, {
    method: 'POST', body: input,
  });
}

export function errorMessage(error: unknown, fallback: string): string {
  return error instanceof Error ? error.message : fallback;
}
