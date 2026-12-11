import { useEffect, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { getItineraries, getTrip, searchFlights, searchTrains } from '../api/client';
import type { FlightOption, FlightSearchResponse, TrainSearchResponse } from '../api/client';
import type { ItineraryRow, Trip } from '../api/client';
import { loadTripItinerary } from '../api/tripPlanning';
import GeneratedItinerary from './GeneratedItinerary';
import './PersonalizedItineraryPage.css';
import heroMunnarItineraryPhoto from '../assets/images/itinerary-munnar-hero.jpg';
import teaBungalowPhoto from '../assets/images/itinerary-tea-bungalow.jpg';
import eucalyptusVillaPhoto from '../assets/images/itinerary-eucalyptus-villa.jpg';

/* ==========================================================================
   TYPES & ROUTER STATE
   ========================================================================== */

export interface TripPlanState {
  destination?: string;
  origin?: string;
  startDate?: string;
  endDate?: string;
  travellers?: number;
  groupType?: string;
  transport?: string;
  budget?: string;
  preferences?: string[];
  pace?: string;
  generatedTrip?: Trip;
  generatedItinerary?: ItineraryRow[];
}

type DayKey = 'day1' | 'day2' | 'day3';
type TransitFilter = 'All Modes' | 'Train' | 'Bus' | 'Air + Cab';

interface TimelineHighlight {
  icon: IconName;
  label: string;
  value: string;
}

interface TimelineStep {
  id: string;
  time: string;
  timeBadgeTone: 'secondary' | 'primary-fixed' | 'neutral';
  category: string;
  duration: string;
  title: string;
  description: string;
  transitBar?: {
    icon: IconName;
    mode: string;
    distance: string;
    buffer: string;
  };
  amenities?: Array<{ icon: IconName; label: string }>;
  highlights?: TimelineHighlight[];
  notePrefix?: string;
  noteDot?: boolean;
  actions: Array<{
    label: string;
    icon?: IconName;
    variant: 'primary' | 'secondary';
    modalTitle: string;
    modalBody: string;
  }>;
}

interface DayPlan {
  key: DayKey;
  tabLabel: string;
  number: string;
  title: string;
  subtitle: string;
  badgeText: string;
  steps: TimelineStep[];
}

interface StayOption {
  id: string;
  name: string;
  location: string;
  image: string;
  imageAlt: string;
  tags: string[];
  pricePerNight: number;
  priceFormatted: string;
}

interface TransitOption {
  id: string;
  filterCategory: Exclude<TransitFilter, 'All Modes'>;
  icon: IconName;
  badge: string;
  durationText: string;
  title: string;
  description: string;
  cost: number;
  costFormatted: string;
  impactInsight: string;
}

interface ModalInfo {
  title: string;
  subtitle: string;
  body: string;
  pendingNote: string;
}

/* ==========================================================================
   CRISP SVG ICONS (Material Symbols Outlined parity)
   ========================================================================== */

type IconName =
  | 'explore'
  | 'person'
  | 'verified'
  | 'tune'
  | 'share'
  | 'print'
  | 'filter_vintage'
  | 'location_on'
  | 'calendar_month'
  | 'group'
  | 'train'
  | 'info'
  | 'auto_awesome'
  | 'schedule'
  | 'account_balance_wallet'
  | 'route'
  | 'nature_people'
  | 'hub'
  | 'directions_car'
  | 'check_circle'
  | 'arrow_forward'
  | 'bed'
  | 'restaurant'
  | 'hiking'
  | 'wb_twilight'
  | 'photo_camera'
  | 'edit_note'
  | 'done'
  | 'pin_drop'
  | 'policy'
  | 'directions_bus'
  | 'flight_takeoff'
  | 'tips_and_updates'
  | 'filter_drama'
  | 'verified_user'
  | 'check'
  | 'download'
  | 'menu'
  | 'close';

function PiIcon({
  name,
  size = 20,
  className = '',
}: {
  name: IconName;
  size?: number;
  className?: string;
}) {
  const props = {
    width: size,
    height: size,
    viewBox: '0 0 24 24',
    fill: 'none',
    stroke: 'currentColor',
    strokeWidth: 1.85,
    strokeLinecap: 'round' as const,
    strokeLinejoin: 'round' as const,
    className: `pi-icon ${className}`.trim(),
    'aria-hidden': true as const,
  };

  switch (name) {
    case 'explore':
      return (
        <svg {...props}>
          <circle cx="12" cy="12" r="10" />
          <polygon points="16.24 7.76 14.12 14.12 7.76 16.24 9.88 9.88 16.24 7.76" />
        </svg>
      );
    case 'person':
      return (
        <svg {...props}>
          <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2" />
          <circle cx="12" cy="7" r="4" />
        </svg>
      );
    case 'verified':
      return (
        <svg {...props}>
          <path d="M12 2l2.4 2.4 3.4-.3.9 3.3 2.9 1.7-1.2 3.2 1.2 3.2-2.9 1.7-.9 3.3-3.4-.3L12 22l-2.4-2.4-3.4.3-.9-3.3-2.9-1.7 1.2-3.2-1.2-3.2 2.9-1.7.9-3.3 3.4.3L12 2z" />
          <polyline points="9 12 11 14 15 10" />
        </svg>
      );
    case 'tune':
      return (
        <svg {...props}>
          <line x1="4" y1="21" x2="4" y2="14" />
          <line x1="4" y1="10" x2="4" y2="3" />
          <line x1="12" y1="21" x2="12" y2="12" />
          <line x1="12" y1="8" x2="12" y2="3" />
          <line x1="20" y1="21" x2="20" y2="16" />
          <line x1="20" y1="12" x2="20" y2="3" />
          <line x1="2" y1="14" x2="6" y2="14" />
          <line x1="10" y1="8" x2="14" y2="8" />
          <line x1="18" y1="16" x2="22" y2="16" />
        </svg>
      );
    case 'share':
      return (
        <svg {...props}>
          <circle cx="18" cy="5" r="3" />
          <circle cx="6" cy="12" r="3" />
          <circle cx="18" cy="19" r="3" />
          <line x1="8.59" y1="13.51" x2="15.42" y2="17.49" />
          <line x1="15.41" y1="6.51" x2="8.59" y2="10.49" />
        </svg>
      );
    case 'print':
      return (
        <svg {...props}>
          <polyline points="6 9 6 2 18 2 18 9" />
          <path d="M6 18H4a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2" />
          <rect x="6" y="14" width="12" height="8" />
        </svg>
      );
    case 'filter_vintage':
      return (
        <svg {...props}>
          <circle cx="12" cy="12" r="2.5" />
          <path d="M12 2.5c1.5 2 1.5 4.5 0 6.5-1.5-2-1.5-4.5 0-6.5z" />
          <path d="M12 15c1.5 2 1.5 4.5 0 6.5-1.5-2-1.5-4.5 0-6.5z" />
          <path d="M2.5 12c2-1.5 4.5-1.5 6.5 0-2 1.5-4.5 1.5-6.5 0z" />
          <path d="M15 12c2-1.5 4.5-1.5 6.5 0-2 1.5-4.5 1.5-6.5 0z" />
          <path d="M5.3 5.3c2.4.3 4.2 2.1 4.5 4.5-2.4-.3-4.2-2.1-4.5-4.5z" />
          <path d="M14.2 14.2c2.4.3 4.2 2.1 4.5 4.5-2.4-.3-4.2-2.1-4.5-4.5z" />
          <path d="M18.7 5.3c-.3 2.4-2.1 4.2-4.5 4.5.3-2.4 2.1-4.2 4.5-4.5z" />
          <path d="M9.8 14.2c-.3 2.4-2.1 4.2-4.5 4.5.3-2.4 2.1-4.2 4.5-4.5z" />
        </svg>
      );
    case 'location_on':
    case 'pin_drop':
      return (
        <svg {...props}>
          <path d="M21 10c0 7-9 13-9 13s-9-6-9-13a9 9 0 0 1 18 0z" />
          <circle cx="12" cy="10" r="3" />
        </svg>
      );
    case 'calendar_month':
      return (
        <svg {...props}>
          <rect x="3" y="4" width="18" height="18" rx="2" ry="2" />
          <line x1="16" y1="2" x2="16" y2="6" />
          <line x1="8" y1="2" x2="8" y2="6" />
          <line x1="3" y1="10" x2="21" y2="10" />
          <rect x="7" y="14" width="2" height="2" />
          <rect x="11" y="14" width="2" height="2" />
          <rect x="15" y="14" width="2" height="2" />
        </svg>
      );
    case 'group':
      return (
        <svg {...props}>
          <path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2" />
          <circle cx="9" cy="7" r="4" />
          <path d="M23 21v-2a4 4 0 0 0-3-3.87" />
          <path d="M16 3.13a4 4 0 0 1 0 7.75" />
        </svg>
      );
    case 'train':
      return (
        <svg {...props}>
          <rect x="5" y="3" width="14" height="13" rx="2" />
          <path d="M5 10h14" />
          <path d="M12 3v7" />
          <circle cx="8.5" cy="13.5" r="0.8" fill="currentColor" />
          <circle cx="15.5" cy="13.5" r="0.8" fill="currentColor" />
          <path d="M8 16l-2 4" />
          <path d="M16 16l2 4" />
          <path d="M7 19h10" />
        </svg>
      );
    case 'info':
      return (
        <svg {...props}>
          <circle cx="12" cy="12" r="10" />
          <line x1="12" y1="16" x2="12" y2="12" />
          <line x1="12" y1="8" x2="12.01" y2="8" />
        </svg>
      );
    case 'auto_awesome':
      return (
        <svg {...props}>
          <path d="M12 3l1.7 4.3L18 9l-4.3 1.7L12 15l-1.7-4.3L6 9l4.3-1.7L12 3z" />
          <path d="M19 15l.8 2.2L22 18l-2.2.8L19 21l-.8-2.2L16 18l2.2-.8L19 15z" />
          <path d="M5 17l.6 1.4L7 19l-1.4.6L5 21l-.6-1.4L3 19l1.4-.6L5 17z" />
        </svg>
      );
    case 'schedule':
      return (
        <svg {...props}>
          <circle cx="12" cy="12" r="9" />
          <polyline points="12 7 12 12 15 14" />
        </svg>
      );
    case 'account_balance_wallet':
      return (
        <svg {...props}>
          <path d="M19 7V5a2 2 0 0 0-2-2H5a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-2" />
          <rect x="13" y="9" width="8" height="6" rx="1.5" />
          <circle cx="16.5" cy="12" r="0.8" fill="currentColor" />
        </svg>
      );
    case 'route':
      return (
        <svg {...props}>
          <circle cx="6" cy="19" r="3" />
          <path d="M9 19h8.5a3.5 3.5 0 0 0 0-7h-11a3.5 3.5 0 0 1 0-7H15" />
          <circle cx="18" cy="5" r="3" />
        </svg>
      );
    case 'nature_people':
      return (
        <svg {...props}>
          <circle cx="16" cy="7" r="4" />
          <path d="M16 11v10" />
          <circle cx="6.5" cy="9" r="2" />
          <path d="M4 21v-5a2.5 2.5 0 0 1 5 0v5" />
        </svg>
      );
    case 'hub':
      return (
        <svg {...props}>
          <circle cx="12" cy="12" r="3" />
          <circle cx="12" cy="4" r="2" />
          <circle cx="19" cy="17" r="2" />
          <circle cx="5" cy="17" r="2" />
          <line x1="12" y1="6" x2="12" y2="9" />
          <line x1="14.5" y1="13.5" x2="17.3" y2="15.8" />
          <line x1="9.5" y1="13.5" x2="6.7" y2="15.8" />
        </svg>
      );
    case 'directions_car':
      return (
        <svg {...props}>
          <path d="M5 17H3v-5l2-5h14l2 5v5h-2" />
          <circle cx="7.5" cy="17.5" r="2" />
          <circle cx="16.5" cy="17.5" r="2" />
          <line x1="9.5" y1="17" x2="14.5" y2="17" />
          <line x1="3.5" y1="12" x2="20.5" y2="12" />
        </svg>
      );
    case 'check_circle':
      return (
        <svg {...props}>
          <circle cx="12" cy="12" r="9" />
          <polyline points="8.5 12.5 11 15 15.5 9.5" />
        </svg>
      );
    case 'arrow_forward':
      return (
        <svg {...props}>
          <line x1="5" y1="12" x2="19" y2="12" />
          <polyline points="12 5 19 12 12 19" />
        </svg>
      );
    case 'bed':
      return (
        <svg {...props}>
          <path d="M3 19V7" />
          <path d="M3 15h18v4" />
          <path d="M3 11h15a3 3 0 0 1 3 3v1" />
          <circle cx="7" cy="9" r="1.5" />
        </svg>
      );
    case 'restaurant':
      return (
        <svg {...props}>
          <path d="M6 3v7a2 2 0 0 0 2 2h0a2 2 0 0 0 2-2V3" />
          <path d="M8 3v18" />
          <path d="M16 3c0 4 2 6 2 10v8" />
          <path d="M16 13h2" />
        </svg>
      );
    case 'hiking':
      return (
        <svg {...props}>
          <circle cx="13.5" cy="4.5" r="1.5" />
          <path d="M13 8l-2 5 4 3 1 5" />
          <path d="M11 13l-3 4-2 4" />
          <path d="M9 9l4-1 3 2" />
          <line x1="18" y1="9" x2="18" y2="21" />
        </svg>
      );
    case 'wb_twilight':
      return (
        <svg {...props}>
          <path d="M12 4v3" />
          <path d="M4.9 10.9l2.1 2.1" />
          <path d="M19.1 10.9l-2.1 2.1" />
          <path d="M7 18a5 5 0 0 1 10 0" />
          <line x1="3" y1="18" x2="21" y2="18" />
          <line x1="5" y1="21" x2="19" y2="21" />
        </svg>
      );
    case 'photo_camera':
      return (
        <svg {...props}>
          <path d="M23 19a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h4l2-3h6l2 3h4a2 2 0 0 1 2 2z" />
          <circle cx="12" cy="13" r="4" />
        </svg>
      );
    case 'edit_note':
      return (
        <svg {...props}>
          <path d="M4 6h12" />
          <path d="M4 10h12" />
          <path d="M4 14h6" />
          <path d="M14.5 19.5l5-5a1.4 1.4 0 0 0-2-2l-5 5-.5 2.5 2.5-.5z" />
        </svg>
      );
    case 'done':
    case 'check':
      return (
        <svg {...props} strokeWidth={2.4}>
          <polyline points="20 6 9 17 4 12" />
        </svg>
      );
    case 'policy':
    case 'verified_user':
      return (
        <svg {...props}>
          <path d="M12 2l7 3v6c0 5-3.5 9.2-7 11-3.5-1.8-7-6-7-11V5l7-3z" />
          <polyline points="9 12 11 14 15 10" />
        </svg>
      );
    case 'directions_bus':
      return (
        <svg {...props}>
          <rect x="4" y="3" width="16" height="14" rx="2" />
          <line x1="4" y1="11" x2="20" y2="11" />
          <circle cx="8" cy="14.5" r="0.8" fill="currentColor" />
          <circle cx="16" cy="14.5" r="0.8" fill="currentColor" />
          <path d="M6 17v2" />
          <path d="M18 17v2" />
        </svg>
      );
    case 'flight_takeoff':
      return (
        <svg {...props}>
          <path d="M2 19h20" />
          <path d="M21 11.5c.4-.9-.2-1.8-1.2-1.6l-5.3 1.2L9.5 6l-2 .6 3.3 5.5-4.3 1L4 11l-1.5.4 2.3 3.7 15.2-3.4c.5-.1.8-.1 1-.2z" />
        </svg>
      );
    case 'tips_and_updates':
      return (
        <svg {...props}>
          <path d="M9 18h6" />
          <path d="M10 21h4" />
          <path d="M12 3a6 6 0 0 0-3.5 10.9c.7.6 1 1.3 1 2.1h5c0-.8.3-1.5 1-2.1A6 6 0 0 0 12 3z" />
          <path d="M19 4l.5 1.5L21 6l-1.5.5L19 8l-.5-1.5L17 6l1.5-.5L19 4z" />
        </svg>
      );
    case 'filter_drama':
      return (
        <svg {...props}>
          <path d="M17.5 19H7a5 5 0 0 1-.4-9.98A6 6 0 0 1 18.2 10a4.5 4.5 0 0 1-.7 9z" />
        </svg>
      );
    case 'download':
      return (
        <svg {...props}>
          <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
          <polyline points="7 10 12 15 17 10" />
          <line x1="12" y1="15" x2="12" y2="3" />
        </svg>
      );
    case 'menu':
      return (
        <svg {...props}>
          <line x1="3" y1="6" x2="21" y2="6" />
          <line x1="3" y1="12" x2="21" y2="12" />
          <line x1="3" y1="18" x2="21" y2="18" />
        </svg>
      );
    case 'close':
      return (
        <svg {...props}>
          <line x1="18" y1="6" x2="6" y2="18" />
          <line x1="6" y1="6" x2="18" y2="18" />
        </svg>
      );
  }
}

/* ==========================================================================
   EXACT STITCH REFERENCE DATA (Labelled Sample / Demonstration Data)
   ========================================================================== */

const DAY_PLANS: Record<DayKey, DayPlan> = {
  day1: {
    key: 'day1',
    tabLabel: 'Day 1 • Arrival (Sample Timeline)',
    number: '01',
    title: 'Arrival & Valley Mist Introduction',
    subtitle: 'Saturday, 18 October 2025 • 4 Curated Steps',
    badgeText: 'Optimal Lighting Index: High',
    steps: [
      {
        id: 'd1-step1',
        time: '10:00 AM – 01:15 PM',
        timeBadgeTone: 'secondary',
        category: 'Transit Window',
        duration: 'Duration: 3h 15m',
        title: 'Arrival at Aluva / Ernakulam & Scenic Hill Climb to Munnar',
        description:
          'Chauffeur meets at arrival station with air-conditioned sedan. Ascent through Cheeyappara and Valara waterfalls corridor with elevation shift from sea level to 1,600m.',
        transitBar: {
          icon: 'directions_car',
          mode: 'Chauffeur Transfer',
          distance: '• 118 km ghat road',
          buffer: 'Buffer Included: 30m',
        },
        notePrefix:
          'Ravel AI Planning Note: Timed to clear morning Kochi outbound traffic (Sample schedule).',
        actions: [
          {
            label: 'View Route Map',
            icon: 'arrow_forward',
            variant: 'primary',
            modalTitle: 'Aluva / Ernakulam → Munnar Ghat Corridor',
            modalBody:
              'Illustrative 118 km ascent via NH-85 past Neriamangalam Bridge, Cheeyappara Waterfalls, and Valara Falls with a 30-minute weather/traffic buffer built in.',
          },
        ],
      },
      {
        id: 'd1-step2',
        time: '01:30 PM – 03:00 PM',
        timeBadgeTone: 'primary-fixed',
        category: 'Check-in & Dining',
        duration: 'Duration: 1h 30m',
        title: 'Check-in & Artisan Malabar Lunch at Boutique Tea Bungalow',
        description:
          'Priority check-in into Mountain Vista suite. Welcome spiced cardamom brew followed by traditional hot Malabar curry served on the verandah overlooking rolling plantation contours.',
        amenities: [
          { icon: 'bed', label: 'Tea Sanctuary Bungalow' },
          { icon: 'restaurant', label: 'Organic Farm-to-Table' },
        ],
        notePrefix: 'No transit needed • On-property',
        noteDot: true,
        actions: [
          {
            label: 'Bungalow Concierge',
            icon: 'tune',
            variant: 'primary',
            modalTitle: 'Tea Sanctuary Bungalow Concierge (Sample)',
            modalBody:
              'Illustrative check-in preferences: early 01:30 PM priority suite access, welcome spiced cardamom tea, and verandah seating for Malabar lunch.',
          },
        ],
      },
      {
        id: 'd1-step3',
        time: '04:00 PM – 06:15 PM',
        timeBadgeTone: 'secondary',
        category: 'Curated Activity',
        duration: 'Duration: 2h 15m',
        title: 'Pothamedu Viewpoint Sunset Walk',
        description:
          'Leisurely guided walk traversing tea slope terraces and fragrant cardamom orchards. Panoramic view of Munnar gorge bathed in late-afternoon amber mist.',
        highlights: [
          { icon: 'hiking', label: 'Difficulty', value: 'Easy • 2.2 km' },
          { icon: 'wb_twilight', label: 'Golden Hour', value: '05:15 PM' },
          { icon: 'photo_camera', label: 'Scenic Rating', value: 'Premier Panoramic' },
        ],
        notePrefix: 'Travel Time: 12 min cab from hotel',
        actions: [
          {
            label: 'Swap Activity',
            variant: 'secondary',
            modalTitle: 'Swap Activity — Pothamedu Viewpoint',
            modalBody:
              'Alternative nearby afternoon stops (illustrative): Blossom Hydel Park Walk (Easy, 15 min) or Attukad Waterfall Viewpoint.',
          },
          {
            label: 'View Guide Notes',
            variant: 'primary',
            modalTitle: 'Guide Notes — Pothamedu Sunset Walk',
            modalBody:
              'Gentle paved estate trail through cardamom and tea plantations. Recommended light fleece layer after 05:30 PM as valley mist settles.',
          },
        ],
      },
      {
        id: 'd1-step4',
        time: '07:30 PM – 09:30 PM',
        timeBadgeTone: 'neutral',
        category: 'Dinner Pairing',
        duration: 'Duration: 2h 00m',
        title: 'Authentic Kerala Spice-Infused Dinner',
        description:
          'Chef’s five-course regional tasting menu featuring Malabar pepper stew, appams, organic valley greens, and dessert infused with wild forest honey.',
        notePrefix: 'Reservation automatically provisioned under couple booking',
        actions: [
          {
            label: 'Dietary Notes',
            icon: 'edit_note',
            variant: 'primary',
            modalTitle: 'Evening Dining & Dietary Preferences (Sample)',
            modalBody:
              'Chef tasting notes support vegetarian, spice-mild, or coastal seafood pairings upon final confirmation with the property.',
          },
        ],
      },
    ],
  },
  day2: {
    key: 'day2',
    tabLabel: 'Day 2 • Peaks',
    number: '02',
    title: 'Cloud Peaks, Tea Heritage & Reservoir Echoes',
    subtitle: 'Sunday, 19 October 2025 • 4 Curated Steps (Sample)',
    badgeText: 'Clear Morning Window',
    steps: [
      {
        id: 'd2-step1',
        time: '07:00 AM – 09:45 AM',
        timeBadgeTone: 'secondary',
        category: 'Nature Trail',
        duration: 'Duration: 2h 45m',
        title: 'Eravikulam National Park High-Range Ridge Walk',
        description:
          'Early morning ascent into rolling shola-grassland slopes when mountain visibility is highest and visitor density remains low (illustrative schedule).',
        highlights: [
          { icon: 'hiking', label: 'Difficulty', value: 'Moderate • 3.4 km' },
          { icon: 'wb_twilight', label: 'Mist Clears', value: '07:30 AM' },
          { icon: 'photo_camera', label: 'Scenic Rating', value: 'Nilgiri Panorama' },
        ],
        notePrefix: 'Travel Time: 25 min hill drive from bungalow (Sample)',
        actions: [
          {
            label: 'View Guide Notes',
            variant: 'primary',
            modalTitle: 'Eravikulam Ridge Advisory (Sample)',
            modalBody:
              'Morning slot selected by Weather & Route workflow to catch clear views before afternoon cloud cover builds around 01:00 PM.',
          },
        ],
      },
      {
        id: 'd2-step2',
        time: '10:30 AM – 12:30 PM',
        timeBadgeTone: 'primary-fixed',
        category: 'Culture & Heritage',
        duration: 'Duration: 2h 00m',
        title: 'Tata Tea Museum & Tasting Verandah Session',
        description:
          'Guided walkthrough of century-old orthodox tea processing machinery followed by single-origin high-altitude Assamica and white-tip tasting.',
        amenities: [
          { icon: 'verified', label: 'Estate Heritage Tour' },
          { icon: 'restaurant', label: 'Artisanal Tea Pairing' },
        ],
        notePrefix: 'Clustered on return ridge corridor to minimize road loops',
        actions: [
          {
            label: 'Swap Activity',
            variant: 'secondary',
            modalTitle: 'Swap Activity — Tea Museum',
            modalBody:
              'Alternative cultural stop (illustrative): Lockhart Tea Factory Courtyard or Carmelia Spice Garden Walk.',
          },
        ],
      },
      {
        id: 'd2-step3',
        time: '02:00 PM – 05:00 PM',
        timeBadgeTone: 'secondary',
        category: 'Scenic Route',
        duration: 'Duration: 3h 00m',
        title: 'Mattupetty Reservoir & Kundala Lake Valley Drive',
        description:
          'Relaxed afternoon drive past eucalyptus groves, reflective dam waters, and quiet lakeside overlooks timed ahead of evening ghat fog.',
        transitBar: {
          icon: 'directions_car',
          mode: 'Private Valley Cab',
          distance: '• 26 km loop',
          buffer: 'Buffer Included: 20m',
        },
        notePrefix: 'Sample cluster curated for unhurried scenic pauses.',
        actions: [
          {
            label: 'View Route Map',
            icon: 'arrow_forward',
            variant: 'primary',
            modalTitle: 'Mattupetty & Kundala Scenic Loop (Sample)',
            modalBody:
              '13 km eastbound ridge drive along gently graded estate roads with lakeside viewpoints and spice market stops.',
          },
        ],
      },
      {
        id: 'd2-step4',
        time: '07:00 PM – 09:00 PM',
        timeBadgeTone: 'neutral',
        category: 'Evening Dining',
        duration: 'Duration: 2h 00m',
        title: 'Estate Courtyard Lantern Dinner & Acoustic Evening',
        description:
          'Warm cardamom-pepper broth, wood-fired local flatbreads, and calm bonfire lounge beside the bungalow rhododendron garden.',
        notePrefix: 'On-property leisure evening (Sample)',
        noteDot: true,
        actions: [
          {
            label: 'Dietary Notes',
            icon: 'edit_note',
            variant: 'primary',
            modalTitle: 'Dinner Preferences (Sample)',
            modalBody:
              'Regional vegetarian and heritage Kerala coastal courses can be requested upon booking confirmation.',
          },
        ],
      },
    ],
  },
  day3: {
    key: 'day3',
    tabLabel: 'Day 3 • Trails',
    number: '03',
    title: 'Top Station Sunrise, Spice Orchards & Departure Prep',
    subtitle: 'Monday, 20 October 2025 • 3 Curated Steps (Sample)',
    badgeText: 'Unhurried Farewell Flow',
    steps: [
      {
        id: 'd3-step1',
        time: '06:30 AM – 09:30 AM',
        timeBadgeTone: 'secondary',
        category: 'Sunrise Ridge',
        duration: 'Duration: 3h 00m',
        title: 'Top Station Cloud Balcony & Shola Mist Trail',
        description:
          'Early excursion to the Tamil Nadu border ridge overlooking the dramatic Theni valley drop-off and mist waves rolling across tea hills.',
        highlights: [
          { icon: 'wb_twilight', label: 'Sunrise Light', value: '06:35 AM' },
          { icon: 'hiking', label: 'Trail Grade', value: 'Gentle • 1.8 km' },
          { icon: 'photo_camera', label: 'Scenic Rating', value: 'Cloud Balcony' },
        ],
        notePrefix: 'Optimal photography window highlighted by Weather Agent (Sample)',
        actions: [
          {
            label: 'View Guide Notes',
            variant: 'primary',
            modalTitle: 'Top Station Ridge Notes (Sample)',
            modalBody:
              'Temperatures dip to ~14°C at dawn on the eastern ridge; fleece jacket and gripped walking shoes advised.',
          },
        ],
      },
      {
        id: 'd3-step2',
        time: '11:30 AM – 02:00 PM',
        timeBadgeTone: 'primary-fixed',
        category: 'Wellness & Spice',
        duration: 'Duration: 2h 30m',
        title: 'Ayurvedic Herbal Refreshment & Cardamom Spice Walk',
        description:
          'Slow-paced botanical tour through shade-grown black pepper, nutmeg, and cardamom groves followed by a restful plantation lunch.',
        amenities: [
          { icon: 'nature_people', label: 'Guided Plantation Walk' },
          { icon: 'restaurant', label: 'Harvest Lunch' },
        ],
        notePrefix: 'Aligned with Relaxation & Food preferences (Sample)',
        noteDot: true,
        actions: [
          {
            label: 'Swap Activity',
            variant: 'secondary',
            modalTitle: 'Swap Activity — Spice Orchard Walk',
            modalBody:
              'Alternative relaxation choice (illustrative): Unhurried verandah reading afternoon or Kolukkumalai viewpoint jeep transfer.',
          },
        ],
      },
      {
        id: 'd3-step3',
        time: '04:30 PM – 07:30 PM',
        timeBadgeTone: 'neutral',
        category: 'Return Transfer',
        duration: 'Duration: 3h 00m',
        title: 'Bungalow Check-out & Scenic Descent toward Kochi / Rail Hub',
        description:
          'Timed late-afternoon descent avoiding late-night mountain fog on NH-85 hairpin bends, with comfortable buffer before return connection.',
        transitBar: {
          icon: 'directions_car',
          mode: 'Pre-Assigned Chauffeur',
          distance: '• 118 km descent',
          buffer: 'Buffer Included: 45m',
        },
        notePrefix: 'Departure schedule aligns with selected Day 4 / onward rail window (Sample).',
        actions: [
          {
            label: 'View Route Map',
            icon: 'arrow_forward',
            variant: 'primary',
            modalTitle: 'Return Ghat Corridor Overview (Sample)',
            modalBody:
              'Early descent scheduled before 05:30 PM ridge fog window noted in Ghat Advisory.',
          },
        ],
      },
    ],
  },
};

const STAY_OPTIONS: StayOption[] = [
  {
    id: 'tea-sanctuary',
    name: 'Munnar Valley Tea Sanctuary Bungalow',
    location: 'Chinnakanal, Munnar • 1,720m altitude',
    image: teaBungalowPhoto,
    imageAlt:
      'Colonial era tea bungalow sanctuary nestled in lush green valley hills in Munnar with polished teak wood verandah',
    tags: ['Forest View', 'Artisan Breakfast', 'Eco-Certified'],
    pricePerNight: 4800,
    priceFormatted: '₹4,800',
  },
  {
    id: 'eucalyptus-ridge',
    name: 'Eucalyptus Ridge Heritage Villa',
    location: 'Old Munnar Town • 1,550m altitude',
    image: eucalyptusVillaPhoto,
    imageAlt:
      'Quiet eucalyptus hillside boutique resort with stone cottages, private balcony and evening outdoor firepit',
    tags: ['Mountain Ridge View', 'Bonfire Lounge', 'Tea Trail Access'],
    pricePerNight: 3950,
    priceFormatted: '₹3,950',
  },
];

const TRANSIT_OPTIONS: TransitOption[] = [
  {
    id: 'rail-cab',
    filterCategory: 'Train',
    icon: 'train',
    badge: 'Recommended Option',
    durationText: 'Est. 4h 10m total transit',
    title: 'Scenic Express Train + Private Hill Taxi',
    description:
      'Departure BLR 06:15 AM → Arrival ERS 10:00 AM, connected seamlessly with pre-assigned hill chauffeur.',
    cost: 2400,
    costFormatted: '₹2,400',
    impactInsight:
      'Choosing the 10:00 AM rail arrival allows Day 1 afternoon exploration to begin right at 01:30 PM after check-in, perfectly synchronizing with peak daylight across Pothamedu tea slopes.',
  },
  {
    id: 'sleeper-bus',
    filterCategory: 'Bus',
    icon: 'directions_bus',
    badge: 'Overnight Sleeper',
    durationText: 'Est. 7h 30m direct',
    title: 'Direct Intercity Luxury Sleeper Bus',
    description:
      'Overnight multi-axle sleeper direct into Munnar town center with reclining berths. Arrives 07:00 AM Day 1.',
    cost: 1650,
    costFormatted: '₹1,650',
    impactInsight:
      'Choosing the 07:00 AM overnight bus arrival provides early morning baggage drop at the bungalow and avoids mid-day NH-85 ghat traffic, freeing extra quiet morning verandah time.',
  },
  {
    id: 'flight-cab',
    filterCategory: 'Air + Cab',
    icon: 'flight_takeoff',
    badge: 'Fastest Door-to-Door',
    durationText: 'Est. 2h 45m door-to-door',
    title: 'Domestic Flight to Kochi (COK) + Airport Cab',
    description:
      '1h flight plus direct private pickup at Cochin International Airport terminal for scenic ghat transit.',
    cost: 5200,
    costFormatted: '₹5,200',
    impactInsight:
      'Choosing the flight + direct COK airport transfer trims highway fatigue to under 3 hours while keeping Day 1 afternoon sunset walks and Malabar lunch comfortably on schedule.',
  },
];

/* ==========================================================================
   HELPER FUNCTIONS FOR ROUTER STATE DISPLAY
   ========================================================================== */

function formatDateRange(startDate?: string, endDate?: string): { range: string; nightsLabel: string } {
  if (!startDate || !endDate) {
    return {
      range: '18–21 Oct (Illustrative)',
      nightsLabel: '3 Nights / 4 Days • Sample Dates',
    };
  }
  const s = new Date(`${startDate}T00:00:00`);
  const e = new Date(`${endDate}T00:00:00`);
  if (Number.isNaN(s.getTime()) || Number.isNaN(e.getTime())) {
    return {
      range: `${startDate} – ${endDate}`,
      nightsLabel: 'Submitted Dates • Sample Timeline',
    };
  }
  const diffDays = Math.max(1, Math.round((e.getTime() - s.getTime()) / (1000 * 60 * 60 * 24)));
  const fmt = (d: Date) => d.toLocaleDateString('en-IN', { day: '2-digit', month: 'short' });
  return {
    range: `${fmt(s)} – ${fmt(e)}`,
    nightsLabel: `${diffDays} Night${diffDays !== 1 ? 's' : ''} / ${diffDays + 1} Days • User Dates`,
  };
}

function mapInitialTransitFilter(transport?: string): string {
  if (!transport) return 'rail-cab';
  const lower = transport.toLowerCase();
  if (lower.includes('bus')) return 'sleeper-bus';
  if (lower.includes('flight')) return 'flight-cab';
  return 'rail-cab';
}

const CITY_AIRPORTS: Record<string, string> = {
  bengaluru: 'BLR', bangalore: 'BLR', delhi: 'DEL', mumbai: 'BOM', hyderabad: 'HYD', chennai: 'MAA',
};

function airportForCity(city?: string): string | null {
  return city ? CITY_AIRPORTS[city.trim().toLocaleLowerCase()] ?? null : null;
}

function formatFlightTime(value: string | null | undefined): string | null {
  if (!value) return null;
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString('en-IN', { dateStyle: 'medium', timeStyle: 'short' });
}

function formatFlightDuration(minutes: number | null | undefined): string | null {
  if (minutes == null || !Number.isFinite(minutes)) return null;
  const hours = Math.floor(minutes / 60);
  const remaining = minutes % 60;
  return hours ? `${hours}h ${remaining}m` : `${remaining}m`;
}

/* ==========================================================================
   MAIN COMPONENT
   ========================================================================== */

export function PersonalizedItineraryPage() {
  const navigate = useNavigate();
  const location = useLocation();
  const routerState = (location.state as TripPlanState | null) ?? null;
  const [storedRecovery] = useState(() => {
    try {
      const value = sessionStorage.getItem('ravel.recovery_trip');
      return value ? JSON.parse(value) as { tripId?: string; plan?: TripPlanState } : null;
    } catch {
      return null;
    }
  });
  const storedPlanMatches = !routerState?.destination || (
    storedRecovery?.plan?.destination === routerState.destination &&
    storedRecovery?.plan?.startDate === routerState.startDate &&
    storedRecovery?.plan?.endDate === routerState.endDate
  );
  const recoveryTripId = routerState?.generatedTrip?.id || (storedPlanMatches ? storedRecovery?.tripId : undefined);
  const [recovered, setRecovered] = useState<{ trip: Trip; itinerary: ItineraryRow[] } | null>(() =>
    routerState?.generatedTrip && routerState.generatedItinerary?.length
      ? { trip: routerState.generatedTrip, itinerary: routerState.generatedItinerary }
      : null
  );
  const [recoveryStatus, setRecoveryStatus] = useState<'idle' | 'loading' | 'empty' | 'error'>(() =>
    routerState?.generatedTrip && routerState.generatedItinerary?.length ? 'idle' : recoveryTripId ? 'loading' : 'idle'
  );
  const [recoveryMessage, setRecoveryMessage] = useState('');
  const recoveredPlan = storedPlanMatches ? storedRecovery?.plan : undefined;
  const effectivePlan = {
    destination: routerState?.destination ?? recoveredPlan?.destination ?? recovered?.trip.destination ?? '',
    origin: routerState?.origin ?? recoveredPlan?.origin ?? recovered?.trip.starting_city ?? '',
    startDate: routerState?.startDate ?? recoveredPlan?.startDate ?? recovered?.trip.start_date ?? '',
    endDate: routerState?.endDate ?? recoveredPlan?.endDate ?? recovered?.trip.end_date ?? '',
    travellers: routerState?.travellers ?? recoveredPlan?.travellers ?? recovered?.trip.travellers ?? 1,
    groupType: routerState?.groupType ?? recoveredPlan?.groupType ?? '',
    transport: routerState?.transport ?? recoveredPlan?.transport ?? 'Not specified',
    budget: routerState?.budget ?? recoveredPlan?.budget ?? '',
    preferences: routerState?.preferences ?? recoveredPlan?.preferences ?? [],
    pace: routerState?.pace ?? recoveredPlan?.pace ?? '',
  };
  useEffect(() => {
    if (!recoveryTripId || (routerState?.generatedTrip && routerState.generatedItinerary?.length)) return;
    let active = true;
    setRecoveryStatus('loading');
    void loadTripItinerary(recoveryTripId, { getTrip, getItineraries }).then(value => {
      if (!active) return;
      setRecovered(value);
      setRecoveryStatus('idle');
    }).catch(error => {
      if (!active) return;
      const message = error instanceof Error ? error.message : 'The saved itinerary could not be loaded.';
      setRecoveryMessage(message);
      setRecoveryStatus(/no itinerary days|no complete generated itinerary/i.test(message) ? 'empty' : 'error');
    });
    return () => { active = false; };
  }, [recoveryTripId, routerState?.generatedTrip, routerState?.generatedItinerary]);

  /* ---- Interactive state ---- */
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [activeDay, setActiveDay] = useState<DayKey>('day1');
  const [selectedStayId, setSelectedStayId] = useState<string>('tea-sanctuary');
  const [transitFilter, setTransitFilter] = useState<TransitFilter>('All Modes');
  const [selectedTransitId, setSelectedTransitId] = useState<string>(() =>
    mapInitialTransitFilter(effectivePlan?.transport)
  );
  useEffect(() => {
    setSelectedTransitId(mapInitialTransitFilter(effectivePlan.transport));
  }, [effectivePlan.transport]);
  const [modalInfo, setModalInfo] = useState<ModalInfo | null>(null);
  const [actionToast, setActionToast] = useState<string | null>(null);
  const [approvedDraft, setApprovedDraft] = useState<boolean>(false);
  const [flightResponse, setFlightResponse] = useState<FlightSearchResponse | null>(null);
  const [flightSearchPending, setFlightSearchPending] = useState(false);
  const [flightSearchError, setFlightSearchError] = useState<string | null>(null);
  const [trainResponse, setTrainResponse] = useState<TrainSearchResponse | null>(null);
  const [trainSearchPending, setTrainSearchPending] = useState(false);
  const [trainSearchError, setTrainSearchError] = useState<string | null>(null);
  const [trainQuery, setTrainQuery] = useState({ origin: '', destination: '', journey_date: effectivePlan.startDate });

  const handleTrainSearch = (query: { origin: string; destination: string; journey_date: string; passengers: number }) => {
    setTrainQuery(query);
    setTrainResponse(null);
    setTrainSearchError(null);
    setTrainSearchPending(true);
    void searchTrains(query).then(setTrainResponse)
      .catch(error => setTrainSearchError(error instanceof Error ? error.message : 'Train search is unavailable.'))
      .finally(() => setTrainSearchPending(false));
  };

  useEffect(() => {
    let active = true;
    setFlightResponse(null);
    setFlightSearchError(null);
    setFlightSearchPending(false);
    if (effectivePlan?.transport?.toLowerCase() !== 'flight') {
      return () => { active = false; };
    }
    const departure = airportForCity(effectivePlan.origin);
    const arrival = airportForCity(effectivePlan.destination);
    if (!departure || !arrival || !effectivePlan.startDate || !effectivePlan.endDate) {
      return () => { active = false; };
    }
    setFlightSearchPending(true);
    searchFlights({
      departure_id: departure,
      arrival_id: arrival,
      outbound_date: effectivePlan.startDate,
      return_date: effectivePlan.endDate,
      adults: Math.min(9, Math.max(1, effectivePlan.travellers || 1)),
    }).then(response => { if (active) setFlightResponse(response); })
      .catch(error => { if (active) setFlightSearchError(error instanceof Error ? error.message : 'Live flight search is unavailable.'); })
      .finally(() => { if (active) setFlightSearchPending(false); });
    return () => { active = false; };
  }, [effectivePlan?.transport, effectivePlan?.origin, effectivePlan?.destination, effectivePlan?.startDate, effectivePlan?.endDate, effectivePlan?.travellers]);

  /* ---- Derive summary labels from router state OR exact Stitch sample defaults ---- */
  const hasSubmittedTrip = Boolean(routerState?.destination || routerState?.origin || routerState?.startDate);

  const displayDestination = routerState?.destination?.trim()
    ? routerState.destination.trim()
    : 'Munnar, Kerala';

  const displayDestinationSub = routerState?.origin?.trim()
    ? `From ${routerState.origin.trim()} (Sample Plan)`
    : 'Highlands Valley (Sample)';

  const { range: displayDateRange, nightsLabel: displayNightsLabel } = formatDateRange(
    routerState?.startDate,
    routerState?.endDate
  );

  const travellerCount = routerState?.travellers && routerState.travellers > 0 ? routerState.travellers : 2;
  const displayTravellers = hasSubmittedTrip
    ? `${travellerCount} ${travellerCount === 1 ? 'Traveller' : 'Travellers'}`
    : '2 Adults';

  const displayGroupSub = routerState?.groupType
    ? `${routerState.groupType}${routerState?.pace ? ` • ${routerState.pace}` : ''}`
    : 'Couple / Private suite';

  const displayTransitLabel = routerState?.transport && routerState.transport !== 'No Preference'
    ? routerState.transport
    : 'Rail + Chauffeur';

  const displayBudgetTarget = routerState?.budget || '₹10,000 – ₹20,000';

  const preferenceSummaryText =
    routerState?.preferences && routerState.preferences.length > 0
      ? `High alignment with your selected ${routerState.preferences.join(', ')} vibes across every scheduled stop.`
      : 'High alignment with your selected Adventure, Food & Cuisine, and Serene Relaxation vibes across every scheduled stop.';

  const currentDayPlan = DAY_PLANS[activeDay];

  const filteredTransitOptions =
    transitFilter === 'All Modes'
      ? TRANSIT_OPTIONS
      : TRANSIT_OPTIONS.filter(opt => opt.filterCategory === transitFilter);

  const visibleTransitOptions = filteredTransitOptions.filter(opt =>
    !(effectivePlan.transport.toLowerCase() === 'flight' && opt.id === 'flight-cab'));
  const flightMappingUnavailable = effectivePlan.transport.toLowerCase() === 'flight'
    && (!airportForCity(effectivePlan.origin) || !airportForCity(effectivePlan.destination));
  const flightQuery = [
    effectivePlan.origin && `Flights from ${effectivePlan.origin}`,
    effectivePlan.destination && `to ${effectivePlan.destination}`,
    effectivePlan.startDate && `on ${effectivePlan.startDate}`,
    effectivePlan.endDate && `returning ${effectivePlan.endDate}`,
  ].filter(Boolean).join(' ');
  const googleFlightsUrl = flightQuery
    ? `https://www.google.com/travel/flights?q=${encodeURIComponent(flightQuery)}`
    : undefined;

  const activeTransitOption =
    TRANSIT_OPTIONS.find(opt => opt.id === selectedTransitId) ?? TRANSIT_OPTIONS[0];

  /* ---- Dynamic sample budget reflects selected stay while matching ₹26,000 exact Stitch default ---- */
  const selectedStay = STAY_OPTIONS.find(s => s.id === selectedStayId) ?? STAY_OPTIONS[0];
  const stayNights = 3;
  const accommodationCost = selectedStay.pricePerNight * stayNights;
  const transitCostTotal = selectedTransitId === 'rail-cab' ? 4800 : activeTransitOption.cost * 2;
  const walksCost = 2200;
  const diningCost = 3500;
  const bufferCost = 1100;
  const totalEstimatedCost = accommodationCost + transitCostTotal + walksCost + diningCost + bufferCost;
  const perPersonCost = Math.round(totalEstimatedCost / travellerCount);

  const showToast = (msg: string) => {
    setActionToast(msg);
    window.setTimeout(() => {
      setActionToast(prev => (prev === msg ? null : prev));
    }, 4500);
  };

  const handleShare = async () => {
    const summary = `RAVEL Draft Itinerary #RV-9041 — ${displayDestination} (${displayDateRange}, ${displayTravellers})`;
    try {
      if (navigator.clipboard && window.isSecureContext) {
        await navigator.clipboard.writeText(summary);
        showToast('Draft itinerary summary copied to clipboard.');
        return;
      }
    } catch {
      // Fallback below
    }
    showToast(`Ready to share: ${summary}`);
  };

  const handleExportPrint = () => {
    window.print();
  };

  const handleApproveBlueprint = () => {
    setApprovedDraft(true);
    setModalInfo({
      title: 'Draft Blueprint Confirmed Locally (#RV-9041)',
      subtitle: 'Pending FastAPI Backend & Provider Confirmation',
      body:
        `Your draft plan for ${displayDestination} (${displayDateRange}) with ${selectedStay.name} and ${activeTransitOption.title} is marked as reviewed in this session.`,
      pendingNote:
        'Live hotel holds, transport seat reservation, payment coordination, and Active Trip Monitoring require the FastAPI backend and connected provider APIs (not yet connected).',
    });
  };

  const handleModifyPreferences = () => {
    navigate('/plan', {
      state: routerState ?? {
        destination: 'Munnar',
        origin: 'Bangalore',
        travellers: 2,
        groupType: 'Couple',
        transport: 'Train',
        budget: '₹10,000–₹20,000',
        preferences: ['Adventure', 'Food & Cuisine', 'Relaxation'],
        pace: 'Balanced',
      },
    });
  };

  if (recovered) {
    return (
      <GeneratedItinerary
        trip={recovered.trip}
        itinerary={recovered.itinerary}
        submittedPlan={effectivePlan}
        flightResponse={flightResponse}
        flightSearchPending={flightSearchPending}
        flightSearchError={flightSearchError}
        flightMappingUnavailable={flightMappingUnavailable}
        googleFlightsUrl={googleFlightsUrl}
        trainResponse={trainResponse}
        trainSearchPending={trainSearchPending}
        trainSearchError={trainSearchError}
        trainOrigin={trainQuery.origin}
        trainDestination={trainQuery.destination}
        trainJourneyDate={trainQuery.journey_date}
        onTrainSearch={handleTrainSearch}
        onModify={() => {
          const planState = { ...(routerState ?? storedRecovery?.plan ?? {}) };
          delete planState.generatedTrip;
          delete planState.generatedItinerary;
          navigate('/plan', { state: planState });
        }}
        onPrint={() => window.print()}
      />
    );
  }

  if (recoveryStatus === 'loading') {
    return <main className="pi-page pi-generated-page pi-generated-main" role="status"><h1 className="pi-page-heading">Loading your saved itinerary</h1><p className="pi-page-subhead">Retrieving the trip and generated days from Ravel.</p></main>;
  }

  if (recoveryStatus === 'empty' || recoveryStatus === 'error') {
    return <main className="pi-page pi-generated-page pi-generated-main" role="alert"><h1 className="pi-page-heading">{recoveryStatus === 'empty' ? 'No generated itinerary is available' : 'Unable to load your itinerary'}</h1><p className="pi-page-subhead">{recoveryMessage}</p><button type="button" className="pi-btn-modify" onClick={() => navigate('/plan', { state: routerState ?? storedRecovery?.plan })}>Return to trip planning</button></main>;
  }

  if (routerState?.destination || routerState?.origin || routerState?.startDate) {
    return (
      <main className="pi-page pi-generated-page pi-generated-main" role="alert">
        <h1 className="pi-page-heading">No generated itinerary is available</h1>
        <p className="pi-page-subhead">
          The trip details were submitted, but the backend did not return a valid itinerary. No sample itinerary has been substituted.
        </p>
        <button type="button" className="pi-btn-modify" onClick={() => navigate('/plan', { state: routerState })}>
          Return to trip planning
        </button>
      </main>
    );
  }

  return (
    <div className="pi-page">
      {/* ====================================================================
          RAVEL WORKSPACE HEADER (80px fixed, frosted parchment)
          ==================================================================== */}
      <header className="pi-header" role="banner">
        <div className="pi-header-inner">
          <div className="pi-header-left">
            <a
              href="/"
              className="pi-brand-link"
              onClick={e => {
                e.preventDefault();
                navigate('/');
              }}
            >
              <div className="pi-brand-circle" aria-hidden="true">
                <PiIcon name="explore" size={20} />
              </div>
              <div className="pi-brand-wordmark">
                <span className="pi-brand-title">RAVEL</span>
                <span className="pi-brand-sub">AI Travel Planner</span>
              </div>
            </a>

            <nav className="pi-nav" aria-label="Primary Workspace Navigation">
              <button type="button" className="pi-nav-item" onClick={() => navigate('/')}>
                Home
              </button>
              <button type="button" className="pi-nav-item" onClick={() => navigate('/plan')}>
                Plan a Trip
              </button>
              <button type="button" className="pi-nav-item active" aria-current="page">
                My Trips
              </button>
              <button
                type="button"
                className="pi-nav-item"
                onClick={() => navigate('/active-trip')}
              >
                Active Trip
              </button>
              <button type="button" className="pi-nav-item" onClick={() => navigate('/')}>
                Explore
              </button>
            </nav>
          </div>

          <div className="pi-header-right">
            <button
              type="button"
              className="pi-assistant-status-pill"
              onClick={() =>
                setModalInfo({
                  title: 'Ravel Travel Assistant',
                  subtitle: 'Multi-Agent Coordination Status',
                  body:
                    'The Ravel Travel Assistant interface coordinates itinerary preferences, transit timings, weather safeguards, and budget targets.',
                  pendingNote:
                    'Live AI conversational planning and real-time provider sync are pending FastAPI backend integration. Currently displaying labelled demonstration data.',
                })
              }
            >
              <span className="pi-ping-wrap" aria-hidden="true">
                <span className="pi-ping-halo" />
                <span className="pi-ping-core" />
              </span>
              <span className="pi-assistant-status-text">Ravel Travel Assistant</span>
            </button>

            <button type="button" className="pi-user-avatar" title="My Account" aria-label="My Account" onClick={() => navigate('/account')}>
              <PiIcon name="person" size={18} />
            </button>

            <button
              type="button"
              className="pi-mobile-menu-btn"
              aria-label="Toggle workspace menu"
              aria-expanded={mobileMenuOpen}
              onClick={() => setMobileMenuOpen(v => !v)}
            >
              <PiIcon name={mobileMenuOpen ? 'close' : 'menu'} size={22} />
            </button>
          </div>
        </div>

        {mobileMenuOpen && (
          <div className="pi-mobile-drawer" role="dialog" aria-modal="true" aria-label="Navigation menu">
            <button type="button" className="pi-mobile-nav-link" onClick={() => { setMobileMenuOpen(false); navigate('/'); }}>
              Home
            </button>
            <button type="button" className="pi-mobile-nav-link" onClick={() => { setMobileMenuOpen(false); navigate('/plan'); }}>
              Plan a Trip
            </button>
            <button type="button" className="pi-mobile-nav-link" onClick={() => { setMobileMenuOpen(false); navigate('/account'); }}>
              My Account
            </button>
            <button type="button" className="pi-mobile-nav-link active" onClick={() => setMobileMenuOpen(false)}>
              My Trips
            </button>
            <button type="button" className="pi-mobile-nav-link" onClick={() => { setMobileMenuOpen(false); navigate('/'); }}>
              Explore
            </button>
          </div>
        )}
      </header>

      {/* ====================================================================
          MAIN WORKSPACE
          ==================================================================== */}
      <main className="pi-main" id="main-content">
        {/* Top Utility Contextual Breadcrumb Bar */}
        <div className="pi-breadcrumb-bar">
          <div className="pi-breadcrumb-inner">
            <div className="pi-breadcrumbs">
              <a
                href="/plan"
                className="pi-breadcrumb-link"
                onClick={e => {
                  e.preventDefault();
                  navigate('/plan');
                }}
              >
                Workspace
              </a>
              <span>/</span>
              <a
                href="#summary-hero"
                className="pi-breadcrumb-link"
                onClick={e => e.preventDefault()}
              >
                {routerState?.destination?.trim() ? routerState.destination.trim() : 'Kerala High Ranges'}
              </a>
              <span>/</span>
              <span className="pi-breadcrumb-current">Itinerary #RV-9041</span>
            </div>

            <div className="pi-breadcrumb-meta">
              <PiIcon name="verified" size={16} className="pi-text-primary" />
              <span>Coordinated via Ravel AI Planning Engine</span>
              <span className="pi-meta-dot" aria-hidden="true" />
              <span>Version 1.4 (Draft)</span>
            </div>
          </div>
        </div>

        {/* Inline feedback toast */}
        {actionToast && (
          <div className="pi-toast-container" role="status" aria-live="polite">
            <div className="pi-toast">
              <PiIcon name="check_circle" size={16} className="pi-text-primary" />
              <span>{actionToast}</span>
            </div>
          </div>
        )}

        <div className="pi-container">
          {/* ================================================================
              1. HEADER & TRIP SUMMARY HERO
              ================================================================ */}
          <section id="summary-hero" className="pi-hero-section">
            <div className="pi-title-row">
              <div className="pi-title-col">
                <div className="pi-draft-pill">
                  <PiIcon name="tune" size={14} />
                  <span>Orchestrated Draft • Sample Demonstration Data</span>
                </div>
                <h1 className="pi-page-heading">Your Personalized Travel Plan</h1>
                <p className="pi-page-subhead">
                  Curated by Ravel AI based on your travel style, budget, and cadence preferences. Review your synchronized itinerary below.
                </p>
              </div>

              <div className="pi-header-actions-group">
                <button type="button" className="pi-utility-pill-btn" onClick={handleShare}>
                  <PiIcon name="share" size={18} />
                  <span>Share Itinerary</span>
                </button>
                <button type="button" className="pi-utility-pill-btn" onClick={handleExportPrint}>
                  <PiIcon name="print" size={18} />
                  <span>Export View</span>
                </button>
              </div>
            </div>

            {/* Hero Visual Accent Card */}
            <div className="pi-hero-card">
              <div
                className="pi-hero-banner"
                style={{ backgroundImage: `url(${heroMunnarItineraryPhoto})` }}
                role="img"
                aria-label="Scenic panoramic view of misty rolling green tea plantations in Munnar Kerala during early morning sunrise"
              >
                <div className="pi-hero-scrim" aria-hidden="true" />
                <div className="pi-hero-banner-content">
                  <div className="pi-hero-banner-text">
                    <span className="pi-hero-kicker">Bespoke Mountain Sanctuaries</span>
                    <h2 className="pi-hero-dest-title">Munnar Highlands &amp; Cloud Forests</h2>
                    <p className="pi-hero-dest-desc">
                      Curated for {travellerCount} {travellerCount === 1 ? 'traveler' : 'travelers'} seeking high-altitude Ceylon-hybrid tea estate strolls, quiet cardamom trails, and architectural heritage rest.
                    </p>
                  </div>
                  <div className="pi-elevation-pill">
                    <PiIcon name="filter_vintage" size={20} className="pi-text-primary-fixed" />
                    <span>3 Nights • High Elevation</span>
                  </div>
                </div>
              </div>

              {/* 5-Metric Trip Summary Strip */}
              <div className="pi-metrics-strip">
                <div className="pi-metric-cell">
                  <span className="pi-metric-label">Destination</span>
                  <div className="pi-metric-value">
                    <PiIcon name="location_on" size={18} className="pi-text-primary" />
                    <span className="pi-truncate">{displayDestination}</span>
                  </div>
                  <span className="pi-metric-sub">{displayDestinationSub}</span>
                </div>

                <div className="pi-metric-cell">
                  <span className="pi-metric-label">Travel Dates (Sample)</span>
                  <div className="pi-metric-value">
                    <PiIcon name="calendar_month" size={18} className="pi-text-primary" />
                    <span className="pi-truncate">{displayDateRange}</span>
                  </div>
                  <span className="pi-metric-sub">{displayNightsLabel}</span>
                </div>

                <div className="pi-metric-cell">
                  <span className="pi-metric-label">Travellers</span>
                  <div className="pi-metric-value">
                    <PiIcon name="group" size={18} className="pi-text-primary" />
                    <span>{displayTravellers}</span>
                  </div>
                  <span className="pi-metric-sub">{displayGroupSub}</span>
                </div>

                <div className="pi-metric-cell">
                  <span className="pi-metric-label">Primary Transit</span>
                  <div className="pi-metric-value">
                    <PiIcon name="train" size={18} className="pi-text-primary" />
                    <span className="pi-truncate">{displayTransitLabel}</span>
                  </div>
                  <span className="pi-metric-sub">Configurable option</span>
                </div>

                <div className="pi-metric-cell pi-metric-cost-highlight">
                  <span className="pi-metric-label pi-text-primary pi-font-bold">Estimated Cost</span>
                  <div className="pi-metric-cost-val">
                    <span>₹18,500</span>
                    <span className="pi-metric-cost-range">– ₹20,000</span>
                  </div>
                  <span className="pi-metric-sub">
                    Sample est. ({routerState?.budget ? `Target: ${routerState.budget}` : 'Target: ₹20k'})
                  </span>
                </div>
              </div>

              {/* Sample Data Notice Footer Strip */}
              <div className="pi-sample-notice-bar">
                <div className="pi-sample-notice-left">
                  <PiIcon name="info" size={16} />
                  <p>
                    <strong>Sample Data Notice:</strong> All timings, routes, and figures are illustrative estimates for platform demonstration.
                    {hasSubmittedTrip && routerState?.destination && !routerState.destination.toLowerCase().includes('munnar')
                      ? ` Showing Munnar sample blueprint alongside your submitted ${routerState.destination} preferences until AI backend generation connects.`
                      : ''}
                  </p>
                </div>
                <span className="pi-engine-synced-badge">Engine Synced ✓</span>
              </div>
            </div>
          </section>

          {/* ================================================================
              2. AI PLANNING & OPTIMIZATION SUMMARY
              ================================================================ */}
          <section className="pi-optimization-card" aria-labelledby="opt-heading">
            <div className="pi-opt-header">
              <div className="pi-engine-eyebrow">
                <PiIcon name="auto_awesome" size={20} />
                <span>RAVEL AI PLANNING ENGINE</span>
              </div>
              <h2 id="opt-heading" className="pi-section-heading">Your Itinerary, Optimized</h2>
              <p className="pi-opt-subtitle">
                How Ravel coordinates your journey across four synchronized background engines without manual guesswork:
              </p>
            </div>

            <div className="pi-pillars-grid">
              <div className="pi-pillar-box">
                <div className="pi-pillar-icon pi-pillar-icon--teal">
                  <PiIcon name="schedule" size={20} />
                </div>
                <div className="pi-pillar-copy">
                  <h3 className="pi-pillar-title">Time Optimization</h3>
                  <p className="pi-pillar-desc">
                    Chronologically aligned transfer buffers, check-in windows, and daylight exploration pacing around mountain fog intervals.
                  </p>
                </div>
              </div>

              <div className="pi-pillar-box">
                <div className="pi-pillar-icon pi-pillar-icon--slate">
                  <PiIcon name="account_balance_wallet" size={20} />
                </div>
                <div className="pi-pillar-copy">
                  <h3 className="pi-pillar-title">Budget Optimization</h3>
                  <p className="pi-pillar-desc">
                    Balanced allocation between boutique heritage stay, scenic regional transit, and curated culinary experiences.
                  </p>
                </div>
              </div>

              <div className="pi-pillar-box">
                <div className="pi-pillar-icon pi-pillar-icon--sand">
                  <PiIcon name="route" size={20} />
                </div>
                <div className="pi-pillar-copy">
                  <h3 className="pi-pillar-title">Distance Optimization</h3>
                  <p className="pi-pillar-desc">
                    Clustered nearby tea gardens, viewpoints, and waterfalls to minimize hairpin ghat transit fatigue and road friction.
                  </p>
                </div>
              </div>

              <div className="pi-pillar-box">
                <div className="pi-pillar-icon pi-pillar-icon--mint">
                  <PiIcon name="nature_people" size={20} />
                </div>
                <div className="pi-pillar-copy">
                  <h3 className="pi-pillar-title">Preference Matching</h3>
                  <p className="pi-pillar-desc">{preferenceSummaryText}</p>
                </div>
              </div>
            </div>

            {/* Engine status / Multi-Agent Planning Workflow box */}
            <div className="pi-workflow-box">
              <PiIcon name="hub" size={20} className="pi-text-primary pi-shrink-0 pi-mt-xs" />
              <div className="pi-workflow-copy">
                <span className="pi-workflow-title">Ravel Multi-Agent Planning Workflow</span>
                <p className="pi-workflow-desc">
                  Coordinated activities run across: <em>Transport Options Search</em>, <em>Hotel Discovery</em>,{' '}
                  <em>Attractions &amp; Restaurant Discovery</em>, and <em>Weather &amp; Route Information</em>. Demonstration figures and schedules are illustrative; final booking and schedule confirmations occur upon connected provider integration.
                </p>
              </div>
            </div>
          </section>

          {/* ================================================================
              3. MAIN WORKSPACE: TWO COLUMNS (8 cols / 4 cols)
              ================================================================ */}
          <div className="pi-workspace-grid">
            {/* LEFT MAIN COLUMN (8 of 12 cols) */}
            <div className="pi-left-col">
              {/* SECTION A: DAY-BY-DAY JOURNEY FLOW */}
              <section className="pi-section-stack" aria-labelledby="timeline-heading">
                <div className="pi-section-top-row">
                  <div>
                    <span className="pi-micro-eyebrow">Chronological Blueprint</span>
                    <h2 id="timeline-heading" className="pi-section-heading">Day-by-Day Journey Flow</h2>
                  </div>

                  <div className="pi-day-tabs" role="tablist" aria-label="Itinerary days">
                    {(['day1', 'day2', 'day3'] as DayKey[]).map(key => {
                      const plan = DAY_PLANS[key];
                      const isActive = activeDay === key;
                      return (
                        <button
                          key={key}
                          type="button"
                          role="tab"
                          aria-selected={isActive}
                          className={`pi-day-tab ${isActive ? 'active' : ''}`}
                          onClick={() => setActiveDay(key)}
                        >
                          {plan.tabLabel}
                        </button>
                      );
                    })}
                  </div>
                </div>

                {/* Day Details Bar */}
                <div className="pi-day-banner">
                  <div className="pi-day-banner-left">
                    <div className="pi-day-num-box">{currentDayPlan.number}</div>
                    <div>
                      <p className="pi-day-title">{currentDayPlan.title}</p>
                      <p className="pi-day-subtitle">{currentDayPlan.subtitle}</p>
                    </div>
                  </div>
                  <span className="pi-lighting-pill">{currentDayPlan.badgeText}</span>
                </div>

                {/* Timeline Step Cards */}
                {currentDayPlan.steps.map(step => (
                  <article key={step.id} className="pi-step-card">
                    <div className="pi-step-top">
                      <div className="pi-step-badges">
                        <span className={`pi-time-badge pi-time-badge--${step.timeBadgeTone}`}>
                          {step.time}
                        </span>
                        <span className="pi-category-badge">{step.category}</span>
                      </div>
                      <span className="pi-step-duration">{step.duration}</span>
                    </div>

                    <div className="pi-step-body">
                      <h3 className="pi-step-title">{step.title}</h3>
                      <p className="pi-step-desc">{step.description}</p>
                    </div>

                    {step.transitBar && (
                      <div className="pi-transit-node-bar">
                        <div className="pi-transit-node-left">
                          <PiIcon name={step.transitBar.icon} size={20} className="pi-text-primary" />
                          <span className="pi-font-medium">{step.transitBar.mode}</span>
                          <span className="pi-text-secondary">{step.transitBar.distance}</span>
                        </div>
                        <div className="pi-transit-node-right">
                          <span>{step.transitBar.buffer}</span>
                          <PiIcon name="check_circle" size={16} />
                        </div>
                      </div>
                    )}

                    {step.amenities && (
                      <div className="pi-step-amenities">
                        {step.amenities.map(am => (
                          <div key={am.label} className="pi-amenity-item">
                            <PiIcon name={am.icon} size={18} className="pi-text-primary" />
                            <span>{am.label}</span>
                          </div>
                        ))}
                      </div>
                    )}

                    {step.highlights && (
                      <div className="pi-step-highlights">
                        {step.highlights.map(hl => (
                          <div key={hl.label} className="pi-highlight-cell">
                            <PiIcon name={hl.icon} size={20} className="pi-text-primary" />
                            <div>
                              <p className="pi-highlight-label">{hl.label}</p>
                              <p className="pi-highlight-val">{hl.value}</p>
                            </div>
                          </div>
                        ))}
                      </div>
                    )}

                    <div className="pi-step-footer">
                      <div className="pi-step-note">
                        {step.noteDot && <span className="pi-inline-dot" aria-hidden="true" />}
                        <span>{step.notePrefix}</span>
                      </div>
                      <div className="pi-step-actions">
                        {step.actions.map(act => (
                          <button
                            key={act.label}
                            type="button"
                            className={`pi-step-action-btn ${act.variant === 'primary' ? 'primary' : 'secondary'}`}
                            onClick={() =>
                              setModalInfo({
                                title: act.modalTitle,
                                subtitle: `${currentDayPlan.tabLabel} • Sample Planning Detail`,
                                body: act.modalBody,
                                pendingNote:
                                  'Live activity substitution, interactive route maps, and concierge updates require FastAPI backend integration.',
                              })
                            }
                          >
                            <span>{act.label}</span>
                            {act.icon && <PiIcon name={act.icon} size={14} />}
                          </button>
                        ))}
                      </div>
                    </div>
                  </article>
                ))}
              </section>

              {/* SECTION B: RECOMMENDED STAYS */}
              <section className="pi-section-stack" aria-labelledby="stays-heading">
                <div className="pi-section-top-row">
                  <div>
                    <span className="pi-micro-eyebrow">Lodging Intelligence</span>
                    <h2 id="stays-heading" className="pi-section-heading">Recommended Stays</h2>
                  </div>
                  <span className="pi-section-aside-note">
                    Sample estimates based on connected boutique partners
                  </span>
                </div>

                <div className="pi-stays-grid">
                  {STAY_OPTIONS.map(stay => {
                    const isSelected = stay.id === selectedStayId;
                    return (
                      <article
                        key={stay.id}
                        className={`pi-stay-card ${isSelected ? 'selected' : ''}`}
                      >
                        {isSelected && (
                          <div className="pi-stay-selected-ribbon">
                            <PiIcon name="done" size={12} />
                            <span>Selected Stay</span>
                          </div>
                        )}

                        <div className="pi-stay-upper">
                          <div
                            className="pi-stay-image"
                            style={{ backgroundImage: `url(${stay.image})` }}
                            role="img"
                            aria-label={stay.imageAlt}
                          />

                          <div className="pi-stay-info">
                            <h3 className="pi-stay-name">{stay.name}</h3>
                            <div className="pi-stay-location">
                              <PiIcon name="pin_drop" size={16} className="pi-text-primary" />
                              <span>{stay.location}</span>
                            </div>
                          </div>

                          <div className="pi-stay-tags">
                            {stay.tags.map(tag => (
                              <span key={tag} className="pi-stay-tag">{tag}</span>
                            ))}
                          </div>
                        </div>

                        <div className="pi-stay-price-bar">
                          <div>
                            <span className="pi-stay-price">{stay.priceFormatted}</span>
                            <span className="pi-stay-price-unit"> / night (Sample estimate)</span>
                          </div>
                          <button
                            type="button"
                            className={`pi-stay-select-btn ${isSelected ? 'selected' : ''}`}
                            onClick={() => {
                              setSelectedStayId(stay.id);
                              showToast(`Selected stay updated to ${stay.name} (Sample estimate).`);
                            }}
                          >
                            {isSelected ? 'Selected Stay ✓' : 'Select Hotel'}
                          </button>
                        </div>
                      </article>
                    );
                  })}
                </div>

                <div className="pi-policy-note">
                  <PiIcon name="policy" size={14} />
                  <span>
                    Room availability, final tariff, and cancellation policies are subject to real-time provider confirmation upon checkout.
                  </span>
                </div>
              </section>

              {/* SECTION C: TRANSIT & ROUTE OPTIONS */}
              <section className="pi-section-stack" aria-labelledby="transit-heading">
                <div className="pi-section-top-row">
                  <div>
                    <span className="pi-micro-eyebrow">Transit Modality</span>
                    <h2 id="transit-heading" className="pi-section-heading">Transit &amp; Route Options</h2>
                  </div>

                  <div className="pi-transit-filter-tabs" role="tablist" aria-label="Filter transport modes">
                    {(['All Modes', 'Train', 'Bus', 'Air + Cab'] as TransitFilter[]).map(filter => {
                      const active = transitFilter === filter;
                      return (
                        <button
                          key={filter}
                          type="button"
                          role="tab"
                          aria-selected={active}
                          className={`pi-transit-tab ${active ? 'active' : ''}`}
                          onClick={() => setTransitFilter(filter)}
                        >
                          {filter}
                        </button>
                      );
                    })}
                  </div>
                </div>

                <div className="pi-transit-list">
                  {visibleTransitOptions.map(opt => {
                    const isActive = opt.id === selectedTransitId;
                    return (
                      <article key={opt.id} className="pi-transit-card">
                        <div className="pi-transit-card-main">
                          <div className={`pi-transit-icon-box ${isActive ? 'active' : ''}`}>
                            <PiIcon name={opt.icon} size={24} />
                          </div>
                          <div className="pi-transit-text">
                            <div className="pi-transit-badges">
                              <span className={`pi-transit-badge ${isActive ? 'active' : ''}`}>
                                {opt.badge}
                              </span>
                              <span className="pi-transit-duration">{opt.durationText}</span>
                            </div>
                            <h3 className="pi-transit-title">{opt.title}</h3>
                            <p className="pi-transit-desc">{opt.description}</p>
                          </div>
                        </div>

                        <div className="pi-transit-card-aside">
                          <div className="pi-transit-price-wrap">
                            <div className="pi-transit-price">{opt.costFormatted}</div>
                            <span className="pi-transit-price-note">Sample estimate</span>
                          </div>
                          <button
                            type="button"
                            className={`pi-transit-action-btn ${isActive ? 'active' : ''}`}
                            onClick={() => {
                              setSelectedTransitId(opt.id);
                              showToast(`Transit preference switched to ${opt.title} (Sample estimate).`);
                            }}
                          >
                            {isActive ? 'Active Choice' : 'Switch Mode'}
                          </button>
                        </div>
                      </article>
                    );
                  })}
                </div>

                {effectivePlan.transport.toLowerCase() === 'flight' && (
                  <div className="pi-flight-results" aria-live="polite">
                    <h3 className="pi-flight-heading">Live flight search</h3>
                    {flightMappingUnavailable ? (
                      <p role="status">Airport mapping is unavailable for {effectivePlan.origin || 'your origin'} or {effectivePlan.destination || 'your destination'}. {googleFlightsUrl && <a href={googleFlightsUrl} target="_blank" rel="noreferrer">Search Google Flights</a>}.</p>
                    ) : !effectivePlan.startDate || !effectivePlan.endDate ? (
                      <p role="status">Travel dates are missing. {googleFlightsUrl && <a href={googleFlightsUrl} target="_blank" rel="noreferrer">Search Google Flights</a>}.</p>
                    ) : flightSearchPending ? (
                      <p role="status">Searching live flight options…</p>
                    ) : flightSearchError ? (
                      <p role="alert">{flightSearchError}</p>
                    ) : flightResponse?.results.length ? (
                      <>
                        <p className="pi-flight-meta">{flightResponse.source && `Provider: ${flightResponse.source}`}{flightResponse.retrieved_at && ` · Retrieved ${formatFlightTime(flightResponse.retrieved_at)}`}</p>
                        <div className="pi-flight-grid">
                          {flightResponse.results.map((flight: FlightOption, index) => (
                            <article className="pi-flight-card" key={`${flight.airline ?? 'flight'}-${index}`}>
                              <div className="pi-flight-airline">
                                {flight.airline_logo && <img src={flight.airline_logo} alt="" />}
                                {flight.airline && <strong>{flight.airline}</strong>}
                              </div>
                              {flight.segments.map((segment, segmentIndex) => (
                                <div className="pi-flight-segment" key={`${segment.flight_number ?? 'segment'}-${segmentIndex}`}>
                                  {segment.flight_number && <strong>{segment.flight_number}</strong>}
                                  <span>{[segment.departure?.name, segment.departure?.code].filter(Boolean).join(' · ')}</span>
                                  {formatFlightTime(segment.departure?.timestamp) && <time>{formatFlightTime(segment.departure?.timestamp)}</time>}
                                  <span>to {[segment.arrival?.name, segment.arrival?.code].filter(Boolean).join(' · ')}</span>
                                  {formatFlightTime(segment.arrival?.timestamp) && <time>{formatFlightTime(segment.arrival?.timestamp)}</time>}
                                </div>
                              ))}
                              <div className="pi-flight-details">
                                {formatFlightDuration(flight.total_duration_minutes) && <span>{formatFlightDuration(flight.total_duration_minutes)}</span>}
                                {flight.stops != null && <span>{flight.stops === 0 ? 'Nonstop' : `${flight.stops} stop${flight.stops === 1 ? '' : 's'}`}</span>}
                                {(flight.price != null || flight.currency) && <strong>{[flight.currency, flight.price].filter(value => value != null && value !== '').join(' ')}</strong>}
                                {flight.travel_class && <span>{flight.travel_class}</span>}
                              </div>
                            </article>
                          ))}
                        </div>
                      </>
                    ) : flightResponse ? (
                      <p role="status">No flight results were found for these dates.</p>
                    ) : null}
                  </div>
                )}

                {/* Arrival Impact Insight */}
                <div className="pi-impact-callout">
                  <PiIcon name="tips_and_updates" size={20} className="pi-text-primary pi-shrink-0 pi-mt-xxs" />
                  <div className="pi-impact-copy">
                    <span className="pi-impact-title">Arrival Impact Insight</span>
                    <p className="pi-impact-desc">{activeTransitOption.impactInsight}</p>
                  </div>
                </div>
              </section>
            </div>

            {/* RIGHT SIDEBAR / HUD COLUMN (4 of 12 cols) */}
            <aside className="pi-right-col" aria-label="Weather, budget, and approval controls">
              {/* D. WEATHER AND ROUTE FEASIBILITY */}
              <section className="pi-side-card" aria-labelledby="weather-heading">
                <div className="pi-side-top-row">
                  <div className="pi-engine-eyebrow pi-engine-eyebrow--compact">
                    <PiIcon name="auto_awesome" size={20} />
                    <span>RAVEL AI PLANNING ENGINE</span>
                  </div>
                  <span className="pi-radar-badge">Sample Radar / Forecast</span>
                </div>

                <div>
                  <h3 id="weather-heading" className="pi-side-heading">Destination Weather &amp; Ghat Advisory</h3>
                  <p className="pi-side-subhead">Munnar High Ranges (Elevation 1,600m)</p>
                </div>

                {/* Weather Capsule */}
                <div className="pi-weather-capsule">
                  <div className="pi-weather-left">
                    <PiIcon name="filter_drama" size={36} className="pi-text-primary" />
                    <div className="pi-weather-temps">
                      <span className="pi-weather-range">19°C – 23°C</span>
                      <span className="pi-weather-cond">Mild Mist • Drizzle Chance 25%</span>
                    </div>
                  </div>
                  <div className="pi-weather-right">
                    <span className="pi-humidity-label">Humidity</span>
                    <p className="pi-humidity-val">78%</p>
                  </div>
                </div>

                {/* Route & Road Condition Note */}
                <div className="pi-road-note">
                  <div className="pi-road-note-header">
                    <PiIcon name="verified_user" size={18} className="pi-text-primary" />
                    <span>Ghat Route Feasibility</span>
                  </div>
                  <p className="pi-road-note-text">
                    NH-85 Munnar-Bodimettu corridor reported clear and well-paved. Moderate fog anticipated after 05:30 PM on higher passes.
                  </p>
                </div>

                {/* Smart Recommendations */}
                <div className="pi-gear-block">
                  <span className="pi-gear-title">Smart Gear Recommendations</span>
                  <ul className="pi-gear-list">
                    <li>
                      <PiIcon name="check" size={16} className="pi-text-primary pi-shrink-0" />
                      <span>Pack lightweight waterproof layers &amp; fleece jacket</span>
                    </li>
                    <li>
                      <PiIcon name="check" size={16} className="pi-text-primary pi-shrink-0" />
                      <span>Walking shoes with rubber lug grip for wet tea paths</span>
                    </li>
                    <li>
                      <PiIcon name="check" size={16} className="pi-text-primary pi-shrink-0" />
                      <span>Optimal photography light window: 06:30 AM – 08:30 AM</span>
                    </li>
                  </ul>
                </div>
              </section>

              {/* E. ESTIMATED BUDGET BREAKDOWN */}
              <section className="pi-side-card" aria-labelledby="budget-heading">
                <div className="pi-side-top-row">
                  <div className="pi-engine-eyebrow pi-engine-eyebrow--compact">
                    <PiIcon name="auto_awesome" size={20} />
                    <span>RAVEL AI PLANNING ENGINE</span>
                  </div>
                  <span className="pi-budget-cap-note">Target: ₹20,000 max</span>
                </div>

                <div>
                  <h3 id="budget-heading" className="pi-side-heading">Comprehensive Budget Breakdown</h3>
                  <p className="pi-side-subhead">
                    Computed for {travellerCount} {travellerCount === 1 ? 'adult' : 'adults'} over {stayNights} nights • Sample figures
                  </p>
                </div>

                {/* Progress Bar Visualization */}
                <div className="pi-budget-bar-block">
                  <div className="pi-budget-bar-top">
                    <span>Target Allocation Fit</span>
                    <span className="pi-text-primary pi-font-bold">100% Within Budget Band</span>
                  </div>
                  <div className="pi-stacked-bar" aria-label="Cost category proportions">
                    <div className="pi-bar-seg pi-seg-primary" style={{ width: '55%' }} title="Accommodation 55%" />
                    <div className="pi-bar-seg pi-seg-primary-container" style={{ width: '18%' }} title="Transit 18%" />
                    <div className="pi-bar-seg pi-seg-secondary" style={{ width: '14%' }} title="Dining 14%" />
                    <div className="pi-bar-seg pi-seg-tint" style={{ width: '13%' }} title="Activities & Contingency 13%" />
                  </div>
                  <div className="pi-bar-scale">
                    <span>₹0</span>
                    <span>Selected Tier: {displayBudgetTarget}</span>
                    <span>₹20,000 Cap</span>
                  </div>
                </div>

                {/* Line Item Table */}
                <div className="pi-budget-lines">
                  <div className="pi-budget-line">
                    <div className="pi-budget-line-left">
                      <span className="pi-dot pi-dot-primary" />
                      <span>Accommodation ({stayNights} Nights @ {selectedStay.priceFormatted})</span>
                    </div>
                    <span className="pi-budget-amount">₹{accommodationCost.toLocaleString('en-IN')}</span>
                  </div>
                  <div className="pi-budget-line">
                    <div className="pi-budget-line-left">
                      <span className="pi-dot pi-dot-container" />
                      <span>Scenic Transit &amp; Dedicated Chauffeur</span>
                    </div>
                    <span className="pi-budget-amount">₹{transitCostTotal.toLocaleString('en-IN')}</span>
                  </div>
                  <div className="pi-budget-line">
                    <div className="pi-budget-line-left">
                      <span className="pi-dot pi-dot-tint" />
                      <span>Curated Tea Walks &amp; Estate Permits</span>
                    </div>
                    <span className="pi-budget-amount">₹{walksCost.toLocaleString('en-IN')}</span>
                  </div>
                  <div className="pi-budget-line">
                    <div className="pi-budget-line-left">
                      <span className="pi-dot pi-dot-secondary" />
                      <span>Artisan Dining Estimator (Pairings)</span>
                    </div>
                    <span className="pi-budget-amount">₹{diningCost.toLocaleString('en-IN')}</span>
                  </div>
                  <div className="pi-budget-line">
                    <div className="pi-budget-line-left">
                      <span className="pi-dot pi-dot-variant" />
                      <span>Local Forest Levies &amp; Buffer</span>
                    </div>
                    <span className="pi-budget-amount">₹{bufferCost.toLocaleString('en-IN')}</span>
                  </div>
                </div>

                {/* Total Calculation Card */}
                <div className="pi-total-box">
                  <div className="pi-total-top">
                    <span className="pi-total-label">Total Estimated Cost</span>
                    <span className="pi-total-val">₹{totalEstimatedCost.toLocaleString('en-IN')}</span>
                  </div>
                  <div className="pi-total-split">
                    <span>{travellerCount} {travellerCount === 1 ? 'Traveler' : 'Travelers'} Shared</span>
                    <span>₹{perPersonCost.toLocaleString('en-IN')} per person</span>
                  </div>
                  <div className="pi-total-target-pill">
                    <span>✓ On Target with Selected {displayBudgetTarget} Budget Tier</span>
                  </div>
                </div>
              </section>

              {/* F. DECISION & ACTIONS PANEL (Sticky HUD Box) */}
              <section className="pi-decision-card" aria-labelledby="decision-heading">
                <div className="pi-ready-row">
                  <span className="pi-ping-wrap pi-ping-wrap--md" aria-hidden="true">
                    <span className="pi-ping-halo" />
                    <span className="pi-ping-core pi-ping-core--md" />
                  </span>
                  <span className="pi-ready-text">
                    {approvedDraft ? 'Draft Reviewed • Backend Pending' : 'Ready for Review'}
                  </span>
                </div>

                <div className="pi-decision-copy">
                  <h3 id="decision-heading" className="pi-decision-title">Confirm Itinerary Blueprint</h3>
                  <p className="pi-decision-desc">
                    Lock in your personalized draft to initiate synchronized partner holds and itinerary sync.
                  </p>
                </div>

                <div className="pi-decision-actions">
                  <button type="button" className="pi-btn-approve" onClick={handleApproveBlueprint}>
                    <span>{approvedDraft ? 'Draft Approved (Sample)' : 'Approve My Itinerary'}</span>
                    <PiIcon name={approvedDraft ? 'done' : 'arrow_forward'} size={20} />
                  </button>

                  <button type="button" className="pi-btn-modify" onClick={handleModifyPreferences}>
                    <PiIcon name="tune" size={18} />
                    <span>Modify Preferences</span>
                  </button>

                  <button type="button" className="pi-btn-download" onClick={handleExportPrint}>
                    <PiIcon name="download" size={18} />
                    <span>Download Itinerary PDF</span>
                  </button>
                </div>

                <div className="pi-governance-note">
                  <p>
                    Approval initiates booking and payment coordination across connected provider APIs subject to your final confirmation. Modifying preferences allows you to re-adjust dates, budget tiers, or transit modes.
                  </p>
                </div>
              </section>
            </aside>
          </div>

          {/* Bottom Advisory Banner */}
          <div className="pi-bottom-advisory">
            <div className="pi-bottom-advisory-left">
              <PiIcon name="verified_user" size={22} className="pi-text-primary pi-shrink-0" />
              <span>
                Need custom modifications? You can chat directly with Ravel AI Travel Assistant at any stage.
              </span>
            </div>
            <button
              type="button"
              className="pi-bottom-advisory-btn"
              onClick={() =>
                setModalInfo({
                  title: 'Ravel AI Travel Assistant',
                  subtitle: 'Interactive Assistant Integration Pending',
                  body:
                    'Use the Ravel AI Assistant to adjust pacing, switch lodging styles, or request alternative mountain viewpoints once the FastAPI orchestration backend is connected.',
                  pendingNote:
                    'Backend LLM orchestration endpoint is not yet connected. Currently displaying sample demonstration itinerary.',
                })
              }
            >
              Open Ravel AI Assistant →
            </button>
          </div>
        </div>
      </main>

      {/* ====================================================================
          ORIGINAL FOOTER
          ==================================================================== */}
      <footer className="pi-footer" role="contentinfo">
        <div className="pi-footer-inner">
          <div className="pi-footer-grid">
            <div className="pi-footer-brand-col">
              <div className="pi-footer-brand-row">
                <span className="pi-footer-brand-name">RAVEL</span>
                <span className="pi-footer-brand-sub">AI Travel Planner</span>
              </div>
              <p className="pi-footer-brand-desc">
                Your AI-powered travel planner for personalized itineraries, transport discovery, weather-aware planning and dynamic replanning.
              </p>
            </div>

            <div className="pi-footer-col">
              <span className="pi-footer-col-title">EXPLORE</span>
              <div className="pi-footer-links">
                <a href="/" className="pi-footer-link" onClick={e => { e.preventDefault(); navigate('/'); }}>
                  Destinations
                </a>
                <a href="/plan" className="pi-footer-link" onClick={e => { e.preventDefault(); navigate('/plan'); }}>
                  Plan a Trip
                </a>
                <a href="/itinerary" className="pi-footer-link" onClick={e => { e.preventDefault(); window.scrollTo({ top: 0, behavior: 'smooth' }); }}>
                  My Trips
                </a>
              </div>
            </div>

            <div className="pi-footer-col">
              <span className="pi-footer-col-title">FEATURES</span>
              <div className="pi-footer-links">
                <a href="#opt-heading" className="pi-footer-link">AI Itinerary Planning</a>
                <a href="#stays-heading" className="pi-footer-link">Hotel &amp; Transport Discovery</a>
                <a href="#weather-heading" className="pi-footer-link">Weather &amp; Route Updates</a>
                <a href="#budget-heading" className="pi-footer-link">Budget Optimization</a>
              </div>
            </div>

            <div className="pi-footer-col">
              <span className="pi-footer-col-title">SUPPORT &amp; INFORMATION</span>
              <div className="pi-footer-links">
                <button
                  type="button"
                  className="pi-footer-link"
                  onClick={() =>
                    setModalInfo({
                      title: 'Ravel AI Assistant',
                      subtitle: 'Support & Guidance',
                      body: 'Review sample trip steps above or click Modify Preferences to adjust your origin, dates, group size, budget, or vibe.',
                      pendingNote: 'Live assistant chat requires FastAPI backend integration.',
                    })
                  }
                >
                  Ravel AI Assistant
                </button>
                <a href="/" className="pi-footer-link" onClick={e => { e.preventDefault(); navigate('/'); }}>
                  About Ravel
                </a>
                <a href="#summary-hero" className="pi-footer-link" onClick={e => { e.preventDefault(); }}>
                  Privacy Policy
                </a>
                <a href="#summary-hero" className="pi-footer-link" onClick={e => { e.preventDefault(); }}>
                  Terms of Service
                </a>
              </div>
            </div>
          </div>

          <div className="pi-footer-bottom">
            <p>© 2026 RAVEL | Academic Project</p>
            <p className="pi-footer-tagline">Intelligent Travel Planning Platform</p>
          </div>
        </div>
      </footer>

      {/* ====================================================================
          INTERACTIVE INFO MODAL (Sample Action & Pending Backend Notices)
          ==================================================================== */}
      {modalInfo && (
        <div
          className="pi-modal-backdrop"
          role="dialog"
          aria-modal="true"
          aria-labelledby="pi-modal-title"
          onClick={() => setModalInfo(null)}
        >
          <div className="pi-modal-sheet" onClick={e => e.stopPropagation()}>
            <div className="pi-modal-header">
              <div>
                <span className="pi-micro-eyebrow">{modalInfo.subtitle}</span>
                <h3 id="pi-modal-title" className="pi-modal-title">{modalInfo.title}</h3>
              </div>
              <button
                type="button"
                className="pi-modal-close"
                aria-label="Close dialog"
                onClick={() => setModalInfo(null)}
              >
                <PiIcon name="close" size={18} />
              </button>
            </div>
            <p className="pi-modal-body">{modalInfo.body}</p>
            <div className="pi-modal-pending">
              <PiIcon name="info" size={16} className="pi-text-primary pi-shrink-0" />
              <span>{modalInfo.pendingNote}</span>
            </div>
            <div className="pi-modal-footer">
              <button type="button" className="pi-modal-ok-btn" onClick={() => setModalInfo(null)}>
                Got it
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default PersonalizedItineraryPage;
