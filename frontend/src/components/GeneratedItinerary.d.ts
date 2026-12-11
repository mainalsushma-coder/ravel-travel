import type { FlightSearchResponse, ItineraryRow, TrainSearchResponse, Trip } from '../api/client';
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
  trainResponse?: TrainSearchResponse | null;
  trainSearchPending?: boolean;
  trainSearchError?: string | null;
  trainOrigin?: string;
  trainDestination?: string;
  trainJourneyDate?: string;
  onTrainSearch?: (values: { origin: string; destination: string; journey_date: string; passengers: number }) => void;
  onModify: () => void;
  onPrint: () => void;
}

export default function GeneratedItinerary(props: GeneratedItineraryProps): import('react').ReactElement;
