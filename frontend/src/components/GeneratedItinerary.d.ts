import type { FlightSearchResponse, ItineraryRow, Trip } from '../api/client';
import type { PlanningFormValues } from '../api/tripPlanning';

export interface GeneratedItineraryProps {
  trip: Trip;
  itinerary: ItineraryRow[];
  submittedPlan: PlanningFormValues;
  flightResponse?: FlightSearchResponse | null;
  flightSearchPending?: boolean;
  flightSearchError?: string | null;
  flightMappingUnavailable?: boolean;
  googleFlightsUrl?: string;
  onModify: () => void;
  onPrint: () => void;
}

export default function GeneratedItinerary(props: GeneratedItineraryProps): import('react').ReactElement;
