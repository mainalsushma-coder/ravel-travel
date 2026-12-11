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

export interface UserPreferences extends PreferenceUpdate { id?: string; user_id?: string; }

export interface ItineraryRow {
  id: string;
  trip_id: string;
  day_number: number;
  title: string;
  description: string | null;
  activities: string | null;
}

export type ExpenseCategory = 'transport' | 'accommodation' | 'food' | 'activities' | 'shopping' | 'miscellaneous';
export interface TripExpense { id: string; trip_id: string; category: ExpenseCategory; amount: number; description: string; expense_date: string; currency: string; }
export interface BudgetSummary { trip_id: string; currency: string; budget: number; spent: number; remaining: number; percent_used: number; category_totals: Record<string, number>; expenses: TripExpense[]; }
export interface DestinationWeather { destination: string; coordinates: { latitude: number; longitude: number }; weather: { temperature: number; feels_like: number; humidity: number; wind_speed: number; precipitation: number; condition: string; forecast: Array<{ date: string; condition: string; temperature_max: number; temperature_min: number; precipitation_probability: number | null }> }; }

export interface HotelSearchResult {
  name: string;
  location?: string | null;
  rating?: number | null;
  review_count?: number | null;
  price_per_night?: number | null;
  total_price?: number | null;
  thumbnail?: string | null;
  booking_link?: string | null;
}

export interface HotelSearchResponse {
  source: string;
  results: HotelSearchResult[];
  limitations: string[];
}

export interface HotelSearchParams {
  destination: string;
  check_in: string;
  check_out: string;
  adults: number;
}

export interface FlightAirport {
  name: string | null;
  code: string | null;
  timestamp: string | null;
}

export interface FlightSegment {
  airline: string | null;
  flight_number: string | null;
  departure: FlightAirport | null;
  arrival: FlightAirport | null;
  duration_minutes: number | null;
}

export interface FlightOption {
  airline: string | null;
  airline_logo: string | null;
  segments: FlightSegment[];
  total_duration_minutes: number | null;
  stops: number | null;
  price: number | string | null;
  currency: string | null;
  travel_class: string | null;
  booking_token: string | null;
}

export interface FlightSearchResponse {
  status: 'results' | 'no_results';
  source: string | null;
  retrieved_at: string | null;
  results: FlightOption[];
  limitations: string[];
}

export interface FlightSearchParams {
  departure_id: string;
  arrival_id: string;
  outbound_date: string;
  return_date?: string;
  adults: number;
}

export interface TrainSearchResult {
  train_name: string | null;
  train_number: string | null;
  departure_station: string | null;
  departure_time: string | null;
  arrival_station: string | null;
  arrival_time: string | null;
  duration_minutes: number | null;
  running_days: string[];
  distance_km: number | null;
  estimated_fare: number | null;
  fare_currency: string | null;
  classes: string[] | null;
  availability: string | null;
}
export interface TrainSearchResponse { status: 'results' | 'no_results'; source: string; results: TrainSearchResult[]; limitations: string[]; }
export interface TrainSearchParams { origin: string; destination: string; journey_date: string; passengers: number; }
export interface TrainStation { code: string; name: string; city: string | null; }
export function searchTrainStations(query: string): Promise<{ results: TrainStation[] }> {
  return request(`/api/transport/trains/stations?q=${encodeURIComponent(query)}`, { authenticated: false });
}

export type ItineraryIntent = 'PLAN' | 'REPLAN';

export interface ItineraryGenerateRequest {
  intent: ItineraryIntent;
  user_request?: string;
}

export interface AssistantResearchResult {
  title?: string;
  description?: string;
  snippet?: string;
  url?: string;
  source_url?: string;
  source?: string | { name?: string; url?: string; kind?: string };
  details?: { verification?: string; [key: string]: unknown };
  [key: string]: unknown;
}

export interface AssistantChatResponse {
  answer?: string;
  research?: { results?: AssistantResearchResult[]; limitations?: string[]; source?: string; [key: string]: unknown } | AssistantResearchResult[] | null;
  follow_up_question?: string | null;
  conversation_id?: string | null;
  intent?: string | null;
  itinerary_proposal?: unknown;
  proposal_id?: string | null;
  requires_confirmation?: boolean;
}

export interface AssistantChatRequest {
  message: string;
  history: Array<{ role: 'user' | 'assistant'; content: string }>;
  trip_id?: string | null;
  conversation_id?: string | null;
}

export interface AssistantProposalResult {
  status: 'confirmed' | 'discarded' | string;
  itinerary?: ItineraryRow[];
}

const TOKEN_KEY = 'ravel.access_token';
const API_BASE_URL = (
  import.meta.env?.VITE_API_BASE_URL ||
  (import.meta.env?.DEV ? 'http://localhost:8000' : 'https://ravel-travel.onrender.com')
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
    idempotencyKey?: string;
  } = {},
): Promise<T> {
  const headers = new Headers({ Accept: 'application/json' });
  if (options.body !== undefined) headers.set('Content-Type', 'application/json');
  if (options.idempotencyKey) headers.set('Idempotency-Key', options.idempotencyKey);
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

export function getPreferences(): Promise<UserPreferences> {
  return request<UserPreferences>('/api/auth/me/preferences');
}

export function updateProfile(input: { name: string; email: string }): Promise<UserProfile> {
  return request<UserProfile>('/api/auth/me', { method: 'PUT', body: input });
}

export function logoutUser(): void { clearAccessToken(); }

export function createTrip(input: TripCreate): Promise<Trip> {
  return request('/api/trips', { method: 'POST', body: input });
}

export function getTrips(): Promise<Trip[]> {
  return request('/api/trips');
}

export function getTrip(tripId: string): Promise<Trip> {
  return request(`/api/trips/${encodeURIComponent(tripId)}`);
}

export function getItineraries(tripId: string): Promise<ItineraryRow[]> {
  return request(`/trips/${encodeURIComponent(tripId)}/itineraries/`);
}

export function getBudgetSummary(tripId: string): Promise<BudgetSummary> { return request(`/api/trips/${encodeURIComponent(tripId)}/budget`); }
export function createExpense(tripId: string, input: Pick<TripExpense, 'category'|'amount'|'description'|'expense_date'>, idempotencyKey?: string): Promise<TripExpense> { return request(`/api/trips/${encodeURIComponent(tripId)}/budget/expenses`, { method: 'POST', body: input, idempotencyKey }); }
export function updateExpense(tripId: string, expenseId: string, input: Pick<TripExpense, 'category'|'amount'|'description'|'expense_date'>): Promise<TripExpense> { return request(`/api/trips/${encodeURIComponent(tripId)}/budget/expenses/${encodeURIComponent(expenseId)}`, { method: 'PUT', body: input }); }
export function deleteExpense(tripId: string, expenseId: string): Promise<void> { return request(`/api/trips/${encodeURIComponent(tripId)}/budget/expenses/${encodeURIComponent(expenseId)}`, { method: 'DELETE' }); }
export function getDestinationWeather(destination: string): Promise<DestinationWeather> { return request(`/destinations/${encodeURIComponent(destination)}/weather`, { authenticated: false }); }

export function chatWithAssistant(input: AssistantChatRequest): Promise<AssistantChatResponse> {
  return request('/api/assistant/chat', { method: 'POST', body: input });
}

export function confirmAssistantProposal(proposalId: string): Promise<AssistantProposalResult> {
  return request(`/api/assistant/proposals/${encodeURIComponent(proposalId)}/confirm`, { method: 'POST' });
}

export function discardAssistantProposal(proposalId: string): Promise<AssistantProposalResult> {
  return request(`/api/assistant/proposals/${encodeURIComponent(proposalId)}`, { method: 'DELETE' });
}

export function searchHotels(params: HotelSearchParams): Promise<HotelSearchResponse> {
  const query = new URLSearchParams({
    destination: params.destination,
    check_in: params.check_in,
    check_out: params.check_out,
    adults: String(params.adults),
  });
  return request(`/api/hotels/search?${query.toString()}`, { authenticated: false });
}

export function searchFlights(params: FlightSearchParams): Promise<FlightSearchResponse> {
  const queryParams: Record<string, string> = {
    departure_id: params.departure_id,
    arrival_id: params.arrival_id,
    outbound_date: params.outbound_date,
    adults: String(params.adults),
  };
  if (params.return_date) queryParams.return_date = params.return_date;
  return request(`/api/transport/flights/search?${new URLSearchParams(queryParams).toString()}`, {
    authenticated: false,
  });
}

export function searchTrains(params: TrainSearchParams): Promise<TrainSearchResponse> {
  const query = new URLSearchParams({ origin: params.origin, destination: params.destination, journey_date: params.journey_date, passengers: String(params.passengers) });
  return request(`/api/transport/trains/search?${query.toString()}`, { authenticated: false });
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
