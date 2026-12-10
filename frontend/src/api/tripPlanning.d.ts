import type { ItineraryRow, PreferenceUpdate, Trip, TripCreate, ItineraryGenerateRequest } from './client';

export interface PlanningFormValues {
  destination: string;
  origin: string;
  startDate: string;
  endDate: string;
  travellers: number;
  groupType: string;
  transport: string;
  budget: string;
  preferences: string[];
  pace: string;
}

export function budgetTierToTripBudget(label: string, travellers: number): number;
export function validateItineraryRows(value: unknown): ItineraryRow[];
export function loadTripItinerary(tripId: string, api: {
  getTrip: (tripId: string) => Promise<Trip>;
  getItineraries: (tripId: string) => Promise<ItineraryRow[]>;
}): Promise<{ trip: Trip; itinerary: ItineraryRow[] }>;
export function makeItineraryRequest(plan: PlanningFormValues): ItineraryGenerateRequest;
export function createAndGenerateItinerary(args: {
  plan: PlanningFormValues;
  existingTrip?: Trip | null;
  onTripCreated: (trip: Trip) => void;
  onStep?: (step: string) => void;
  api: {
    updatePreferences: (input: PreferenceUpdate) => Promise<unknown>;
    createTrip: (input: TripCreate) => Promise<Trip>;
    getTrips?: () => Promise<Trip[]>;
    generateItinerary: (tripId: string, input: ItineraryGenerateRequest) => Promise<unknown>;
  };
}): Promise<{ trip: Trip; itinerary: ItineraryRow[] }>;
export function createSingleFlight(): <T>(action: () => Promise<T>) => Promise<T>;
