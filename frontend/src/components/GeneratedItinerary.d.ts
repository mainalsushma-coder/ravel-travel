import type { ItineraryRow, Trip } from '../api/client';
import type { PlanningFormValues } from '../api/tripPlanning';

export interface GeneratedItineraryProps {
  trip: Trip;
  itinerary: ItineraryRow[];
  submittedPlan: PlanningFormValues;
  onModify: () => void;
  onPrint: () => void;
}

export default function GeneratedItinerary(props: GeneratedItineraryProps): import('react').ReactElement;
