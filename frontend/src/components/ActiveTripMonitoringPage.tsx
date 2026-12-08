import { useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import './ActiveTripMonitoringPage.css';
import activeMunnarHeroPhoto from '../assets/images/active-munnar-hero.jpg';
import type { TripPlanState } from './PersonalizedItineraryPage';
import { ApiError, errorMessage, generateItinerary, getAccessToken, type ItineraryRow, type Trip } from '../api/client';

/* ==========================================================================
   TYPES
   ========================================================================== */

interface ActiveTripState extends TripPlanState {
  selectedStay?: string;
  selectedTransit?: string;
  tripId?: string;
  trip?: Trip;
  itineraryRows?: ItineraryRow[];
}

type ReplanDecision = 'pending' | 'kept' | 'applied';

interface AuditLogEntry {
  id: string;
  icon: AtmIconName;
  tone: 'tertiary' | 'primary' | 'outline';
  message: string;
  source: string;
  timestamp: string;
  highlight?: boolean;
}

interface ModalDialogData {
  title: string;
  eyebrow: string;
  body: string;
  notice: string;
  confirmLabel?: string;
  onConfirm?: () => void;
}

/* ==========================================================================
   INLINE SVG ICONS (Material Symbols Outlined parity)
   ========================================================================== */

type AtmIconName =
  | 'person'
  | 'track_changes'
  | 'emergency'
  | 'share'
  | 'schedule'
  | 'landscape'
  | 'check_circle'
  | 'auto_awesome'
  | 'rainy'
  | 'cloud_sync'
  | 'directions_car'
  | 'verified_user'
  | 'alt_route'
  | 'navigation'
  | 'crisis_alert'
  | 'cancel'
  | 'lock'
  | 'arrow_forward'
  | 'thunderstorm'
  | 'auto_mode'
  | 'pending_actions'
  | 'smart_toy'
  | 'warning'
  | 'menu'
  | 'close'
  | 'info';

function AtmIcon({
  name,
  size = 18,
  className = '',
}: {
  name: AtmIconName;
  size?: number;
  className?: string;
}) {
  const props = {
    width: size,
    height: size,
    viewBox: '0 0 24 24',
    fill: 'none',
    stroke: 'currentColor',
    strokeWidth: 1.9,
    strokeLinecap: 'round' as const,
    strokeLinejoin: 'round' as const,
    className: `atm-icon ${className}`.trim(),
    'aria-hidden': true as const,
  };

  switch (name) {
    case 'person':
      return (
        <svg {...props}>
          <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2" />
          <circle cx="12" cy="7" r="4" />
        </svg>
      );
    case 'track_changes':
      return (
        <svg {...props}>
          <circle cx="12" cy="12" r="9" />
          <circle cx="12" cy="12" r="5" />
          <circle cx="12" cy="12" r="1.5" fill="currentColor" />
        </svg>
      );
    case 'emergency':
      return (
        <svg {...props}>
          <line x1="12" y1="3" x2="12" y2="21" />
          <line x1="4.2" y1="7.5" x2="19.8" y2="16.5" />
          <line x1="19.8" y1="7.5" x2="4.2" y2="16.5" />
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
    case 'schedule':
      return (
        <svg {...props}>
          <circle cx="12" cy="12" r="9" />
          <polyline points="12 7 12 12 15 14" />
        </svg>
      );
    case 'landscape':
      return (
        <svg {...props}>
          <path d="M3 19l6-10 4.5 6.5L16.5 11 21 19H3z" />
        </svg>
      );
    case 'check_circle':
      return (
        <svg {...props}>
          <circle cx="12" cy="12" r="9" />
          <polyline points="8.5 12.5 11 15 15.5 9.5" />
        </svg>
      );
    case 'auto_awesome':
      return (
        <svg {...props}>
          <path d="M12 3l1.7 4.3L18 9l-4.3 1.7L12 15l-1.7-4.3L6 9l4.3-1.7L12 3z" />
          <path d="M19 15l.8 2.2L22 18l-2.2.8L19 21l-.8-2.2L16 18l2.2-.8L19 15z" />
        </svg>
      );
    case 'rainy':
      return (
        <svg {...props}>
          <path d="M17.5 14H7a4 4 0 0 1-.4-7.98A5.5 5.5 0 0 1 17.7 7.5a3.5 3.5 0 0 1-.2 6.5z" />
          <line x1="8" y1="17" x2="7" y2="20" />
          <line x1="12" y1="17" x2="11" y2="20" />
          <line x1="16" y1="17" x2="15" y2="20" />
        </svg>
      );
    case 'cloud_sync':
      return (
        <svg {...props}>
          <path d="M17.5 17H7a4.5 4.5 0 0 1-.5-8.97A5.5 5.5 0 0 1 17.4 9a4 4 0 0 1 .1 8z" />
          <path d="M12 13v4" />
          <path d="M10 15h4" />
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
    case 'verified_user':
      return (
        <svg {...props}>
          <path d="M12 2l7 3v6c0 5-3.5 9.2-7 11-3.5-1.8-7-6-7-11V5l7-3z" />
          <polyline points="9 12 11 14 15 10" />
        </svg>
      );
    case 'alt_route':
      return (
        <svg {...props}>
          <circle cx="6" cy="18" r="2" />
          <circle cx="18" cy="6" r="2" />
          <path d="M6 16V9a3 3 0 0 1 3-3h7" />
          <path d="M12 6l4 4" />
        </svg>
      );
    case 'navigation':
      return (
        <svg {...props}>
          <polygon points="3 11 22 2 13 21 11 13 3 11" />
        </svg>
      );
    case 'crisis_alert':
    case 'warning':
      return (
        <svg {...props}>
          <circle cx="12" cy="12" r="9" />
          <line x1="12" y1="8" x2="12" y2="12" />
          <line x1="12" y1="16" x2="12.01" y2="16" />
        </svg>
      );
    case 'cancel':
      return (
        <svg {...props}>
          <circle cx="12" cy="12" r="9" />
          <line x1="15" y1="9" x2="9" y2="15" />
          <line x1="9" y1="9" x2="15" y2="15" />
        </svg>
      );
    case 'lock':
      return (
        <svg {...props}>
          <rect x="5" y="11" width="14" height="10" rx="2" />
          <path d="M8 11V7a4 4 0 0 1 8 0v4" />
        </svg>
      );
    case 'arrow_forward':
      return (
        <svg {...props}>
          <line x1="5" y1="12" x2="19" y2="12" />
          <polyline points="12 5 19 12 12 19" />
        </svg>
      );
    case 'thunderstorm':
      return (
        <svg {...props}>
          <path d="M17.5 14H7a4 4 0 0 1-.4-7.98A5.5 5.5 0 0 1 17.7 7.5a3.5 3.5 0 0 1-.2 6.5z" />
          <polyline points="13 14 10 18 14 18 11 22" />
        </svg>
      );
    case 'auto_mode':
      return (
        <svg {...props}>
          <path d="M21 12a9 9 0 0 1-15.4 6.36" />
          <path d="M3 12a9 9 0 0 1 15.4-6.36" />
          <polyline points="16 5 19 6 18 3" />
          <polyline points="8 19 5 18 6 21" />
        </svg>
      );
    case 'pending_actions':
      return (
        <svg {...props}>
          <rect x="4" y="4" width="16" height="16" rx="2" />
          <line x1="8" y1="9" x2="16" y2="9" />
          <line x1="8" y1="13" x2="13" y2="13" />
          <circle cx="15.5" cy="15.5" r="2" />
        </svg>
      );
    case 'smart_toy':
      return (
        <svg {...props}>
          <rect x="4" y="7" width="16" height="12" rx="3" />
          <line x1="12" y1="3" x2="12" y2="7" />
          <circle cx="9.5" cy="12.5" r="1" fill="currentColor" />
          <circle cx="14.5" cy="12.5" r="1" fill="currentColor" />
          <path d="M9 16h6" />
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
    case 'info':
      return (
        <svg {...props}>
          <circle cx="12" cy="12" r="9" />
          <line x1="12" y1="16" x2="12" y2="12" />
          <line x1="12" y1="8" x2="12.01" y2="8" />
        </svg>
      );
  }
}

/* ==========================================================================
   INITIAL AUDIT LOG ENTRIES (Illustrative Sample Data)
   ========================================================================== */

const INITIAL_AUDIT_LOG: AuditLogEntry[] = [
  {
    id: 'log-1',
    icon: 'thunderstorm',
    tone: 'tertiary',
    message: 'Weather Alert: Cloudburst advisory issued for Devikulam / Pothamedu catchment.',
    source: 'Source: Regional Weather Advisory Bulletin (Sample)',
    timestamp: '01:30 PM IST (Sample)',
  },
  {
    id: 'log-2',
    icon: 'directions_car',
    tone: 'primary',
    message: 'Transport Advisory: Pre-arranged transit schedule confirmed with local provider for scheduled window.',
    source: 'Source: Transport Provider Coordination Feed (Sample)',
    timestamp: '01:15 PM IST',
  },
  {
    id: 'log-3',
    icon: 'auto_mode',
    tone: 'primary',
    message: 'Dynamic Replanning Draft Generated: Review replacement options.',
    source: 'Source: Ravel AI-Assisted Replanning Engine (Sample)',
    timestamp: '01:18 PM IST',
  },
  {
    id: 'log-4',
    icon: 'pending_actions',
    tone: 'outline',
    message: 'Itinerary Update Confirmation: Pending your review.',
    source: 'Active Prompt on Screen',
    timestamp: 'Now',
    highlight: true,
  },
];

function formatActiveDates(startDate?: string, endDate?: string): { label: string; sub: string } {
  if (!startDate || !endDate) {
    return { label: '18–21 Oct', sub: 'Sample Dates' };
  }
  const s = new Date(`${startDate}T00:00:00`);
  const e = new Date(`${endDate}T00:00:00`);
  if (Number.isNaN(s.getTime()) || Number.isNaN(e.getTime())) {
    return { label: `${startDate} – ${endDate}`, sub: 'Submitted Dates (Demo)' };
  }
  const fmt = (d: Date) => d.toLocaleDateString('en-IN', { day: '2-digit', month: 'short' });
  return { label: `${fmt(s)} – ${fmt(e)}`, sub: 'Submitted Dates (Demo)' };
}

/* ==========================================================================
   MAIN COMPONENT
   ========================================================================== */

export function ActiveTripMonitoringPage() {
  const navigate = useNavigate();
  const location = useLocation();
  const incomingState = (location.state as ActiveTripState | null) ?? null;

  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [decision, setDecision] = useState<ReplanDecision>('pending');
  const [replanRequest, setReplanRequest] = useState('');
  const [isReplanning, setIsReplanning] = useState(false);
  const [replanError, setReplanError] = useState<string | null>(null);
  const [auditLogs, setAuditLogs] = useState<AuditLogEntry[]>(INITIAL_AUDIT_LOG);
  const [toastMsg, setToastMsg] = useState<string | null>(null);
  const [modal, setModal] = useState<ModalDialogData | null>(null);

  const displayDest = incomingState?.destination?.trim() || 'Munnar Highlands';
  const displayDates = formatActiveDates(incomingState?.startDate, incomingState?.endDate);
  const displayTravellers =
    incomingState?.travellers && incomingState.travellers > 0
      ? `${incomingState.travellers} ${incomingState.travellers === 1 ? 'Adult' : 'Adults'}`
      : '2 Adults';
  const displayGroupSub = incomingState?.groupType
    ? `${incomingState.groupType} / Suite`
    : 'Couple / Suite';
  const displayTransit =
    incomingState?.selectedTransit || incomingState?.transport || 'Pre-Arranged Cab';

  const triggerToast = (msg: string) => {
    setToastMsg(msg);
    window.setTimeout(() => {
      setToastMsg(prev => (prev === msg ? null : prev));
    }, 4500);
  };

  const handleShareStatus = async () => {
    const shareText = `RAVEL Active Trip #RV-9041-ACT — ${displayDest} (${displayDates.label}, Day 2 of 4 Demo Status: 1 Active Weather Advisory for Pothamedu Ridge)`;
    if (navigator.share) {
      try {
        await navigator.share({
          title: 'RAVEL Active Trip Status (#RV-9041-ACT)',
          text: shareText,
        });
        triggerToast('Shared trip status snapshot.');
        return;
      } catch {
        // User cancelled or share unsupported; fall back to clipboard below
      }
    }
    try {
      if (navigator.clipboard && window.isSecureContext) {
        await navigator.clipboard.writeText(shareText);
        triggerToast('Live trip status summary copied to clipboard (Sample #RV-9041-ACT).');
        return;
      }
    } catch {
      // Clipboard blocked; show status text in toast
    }
    triggerToast(`Status Ready: ${shareText}`);
  };

  const handleEmergencyAssistance = () => {
    setModal({
      eyebrow: 'Safety & Concierge Notice',
      title: 'Emergency Assistance (Demonstration Mode)',
      body:
        'In a connected deployment, Emergency Assistance routes urgent support requests to local emergency services, pre-arranged chauffeurs, and boutique stay duty managers.',
      notice:
        'Pending Backend Integration: Live SOS dispatch, GPS location sharing, SMS/WhatsApp emergency relays, and 24/7 concierge routing are not yet connected. In an actual emergency, dial local authorities (112 in India).',
    });
  };

  const handleKeepOriginal = () => {
    setDecision('kept');
    setAuditLogs(prev => [
      {
        id: `log-kept-${Date.now()}`,
        icon: 'info',
        tone: 'outline',
        message: 'User Decision Recorded: Kept Original Schedule (Advisory #DSR-409 dismissed locally).',
        source: 'Source: Explicit User Confirmation (Session Only)',
        timestamp: 'Just now',
        highlight: true,
      },
      ...prev.map(entry => ({ ...entry, highlight: false })),
    ]);
    triggerToast('Original schedule retained in demo session. Proposed changes dismissed.');
  };

  const performReplan = async () => {
    if (!incomingState?.tripId || !replanRequest.trim()) return;
    setIsReplanning(true);
    setReplanError(null);
    try {
      const itineraryRows = await generateItinerary(incomingState.tripId, {
        intent: 'REPLAN',
        user_request: replanRequest.trim(),
      });
      if (!itineraryRows.length) throw new Error('The backend returned an empty revised itinerary.');
      setDecision('applied');
      navigate('/itinerary', { state: { ...incomingState, itineraryRows } });
    } catch (cause) {
      if (cause instanceof ApiError && cause.status === 401) {
        navigate('/login', {
          state: { returnTo: '/active-trip', returnState: incomingState, message: cause.message },
        });
      } else {
        setReplanError(errorMessage(cause, 'Replanning failed. Your saved itinerary remains unchanged.'));
      }
    } finally {
      setIsReplanning(false);
    }
  };

  const handleApplyUpdatedClick = () => {
    if (!incomingState?.tripId) {
      setReplanError('Open a saved trip before requesting a replan.');
      return;
    }
    if (!getAccessToken()) {
      navigate('/login', {
        state: { returnTo: '/active-trip', returnState: incomingState, message: 'Sign in to replan this trip.' },
      });
      return;
    }
    if (!replanRequest.trim()) {
      setReplanError('Describe the change you want before requesting a replan.');
      return;
    }
    setReplanError(null);
    setModal({
      eyebrow: 'Confirm itinerary replan',
      title: 'Generate the requested changes?',
      body: `Ravel will ask the itinerary workflow to apply this request: ?${replanRequest.trim()}?`,
      notice: 'The saved itinerary is replaced only if the backend successfully generates and validates a revised itinerary.',
      confirmLabel: 'Generate revised itinerary',
      onConfirm: () => {
        setModal(null);
        void performReplan();
      },
    });
  };

  return (
    <div className="atm-page">
      {/* ====================================================================
          HEADER: RAVEL AI CONCIERGE
          ==================================================================== */}
      <header className="atm-header" role="banner">
        <div className="atm-header-inner">
          <div className="atm-header-left">
            <a
              href="/"
              className="atm-brand-link"
              onClick={e => {
                e.preventDefault();
                navigate('/');
              }}
            >
              <span className="atm-brand-word">Ravel</span>
              <span className="atm-brand-badge">AI Concierge</span>
            </a>
          </div>

          <nav className="atm-nav" aria-label="Workspace Navigation">
            <button type="button" className="atm-nav-item" onClick={() => navigate('/')}>
              Home
            </button>
            <button type="button" className="atm-nav-item" onClick={() => navigate('/plan')}>
              Plan a Trip
            </button>
            <button
              type="button"
              className="atm-nav-item active"
              aria-current="page"
              onClick={() => navigate('/itinerary')}
            >
              My Trips
            </button>
            <button type="button" className="atm-nav-item" onClick={() => navigate('/')}>
              Explore
            </button>
          </nav>

          <div className="atm-header-right">
            <button
              type="button"
              className="atm-assistant-pill"
              onClick={() =>
                setModal({
                  eyebrow: 'Workspace Engine Notice',
                  title: 'Travel Assistant Active (Demonstration Mode)',
                  body:
                    'Shows the active trip monitoring and dynamic replanning workflow layout with labelled sample data.',
                  notice:
                    'Pending Backend Integration: Continuous background weather polling, transit webhooks, and live notifications require FastAPI orchestration and provider APIs.',
                })
              }
            >
              <span className="atm-pulse-dot" aria-hidden="true" />
              <span>Travel Assistant Active</span>
            </button>

            <div className="atm-avatar" title="Account" aria-label="Traveller profile">
              <AtmIcon name="person" size={18} />
            </div>

            <button
              type="button"
              className="atm-mobile-toggle"
              aria-label="Toggle navigation menu"
              aria-expanded={mobileMenuOpen}
              onClick={() => setMobileMenuOpen(v => !v)}
            >
              <AtmIcon name={mobileMenuOpen ? 'close' : 'menu'} size={22} />
            </button>
          </div>
        </div>

        {mobileMenuOpen && (
          <div className="atm-mobile-drawer" role="dialog" aria-modal="true" aria-label="Mobile menu">
            <button type="button" className="atm-mobile-nav-link" onClick={() => { setMobileMenuOpen(false); navigate('/'); }}>
              Home
            </button>
            <button type="button" className="atm-mobile-nav-link" onClick={() => { setMobileMenuOpen(false); navigate('/plan'); }}>
              Plan a Trip
            </button>
            <button type="button" className="atm-mobile-nav-link active" onClick={() => { setMobileMenuOpen(false); navigate('/itinerary'); }}>
              My Trips
            </button>
            <button type="button" className="atm-mobile-nav-link" onClick={() => { setMobileMenuOpen(false); navigate('/'); }}>
              Explore
            </button>
          </div>
        )}
      </header>

      {/* ====================================================================
          MAIN CONTENT
          ==================================================================== */}
      <main className="atm-main" id="main-content">
        <div className="atm-container">
          {toastMsg && (
            <div className="atm-toast" role="status" aria-live="polite">
              <AtmIcon name="check_circle" size={16} className="atm-text-primary" />
              <span>{toastMsg}</span>
            </div>
          )}

          {/* SECTION 1: WORKSPACE META & HEADER */}
          <section className="atm-meta-section">
            <div className="atm-meta-top">
              <div className="atm-breadcrumbs">
                <span className="atm-bc-label">Workspace</span>
                <span className="atm-bc-sep">/</span>
                <span className="atm-bc-region">Kerala High Ranges</span>
                <span className="atm-bc-sep">/</span>
                <span className="atm-id-chip">
                  <span className="atm-id-dot" aria-hidden="true" />
                  #RV-9041-ACT
                </span>
              </div>

              <div className="atm-telemetry-ribbon">
                <span className="atm-pulse-dot" aria-hidden="true" />
                <span>Coordinated via Ravel AI Planning Engine • Sample Demonstration Data</span>
              </div>
            </div>

            {/* Main Headline + Actions Bar */}
            <div className="atm-headline-row">
              <div className="atm-headline-col">
                <div className="atm-status-pill">
                  <AtmIcon name="track_changes" size={14} />
                  <span>
                    {decision === 'applied'
                      ? 'Trip in Progress • Day 2 of 4 (Updated Schedule Applied — Demo)'
                      : decision === 'kept'
                        ? 'Trip in Progress • Day 2 of 4 (Original Schedule Retained — Demo)'
                        : 'Trip in Progress • Day 2 of 4 (On Schedule with 1 Active Advisory)'}
                  </span>
                </div>
                <h1 className="atm-hero-heading">Your Active Trip</h1>
                <p className="atm-hero-subtitle">
                  Real-time travel monitoring, environmental telemetry, and dynamic itinerary re-orchestration for your ongoing journey.
                </p>
              </div>

              <div className="atm-hero-actions">
                <button
                  type="button"
                  className="atm-btn-emergency"
                  onClick={handleEmergencyAssistance}
                >
                  <AtmIcon name="emergency" size={18} className="atm-text-tertiary" />
                  <span>Emergency Assistance</span>
                </button>
                <button
                  type="button"
                  className="atm-btn-share"
                  onClick={handleShareStatus}
                >
                  <AtmIcon name="share" size={18} />
                  <span>Share Live Trip Status</span>
                </button>
              </div>
            </div>
          </section>

          {/* SECTION 2: HERO CARD & ROUTE WAYPOINTS */}
          <section className="atm-overview-card" aria-label="Active trip overview and route waypoints">
            <div className="atm-overview-grid">
              {/* Visual Snapshot */}
              <div className="atm-dest-visual">
                <div
                  className="atm-dest-bg"
                  style={{ backgroundImage: `url(${activeMunnarHeroPhoto})` }}
                  role="img"
                  aria-label="Lush green panoramic sweep of Munnar high-range tea estates in Kerala during misty golden hour"
                />
                <div className="atm-dest-scrim" aria-hidden="true" />
                <div className="atm-dest-content">
                  <span className="atm-sample-dest-badge">Sample Destination</span>
                  <h2 className="atm-dest-title">{displayDest}</h2>
                  <p className="atm-dest-sub">Cloud Forests &amp; Historic Estates, Kerala</p>
                  <div className="atm-dest-meta">
                    <span className="atm-dest-meta-item">
                      <AtmIcon name="schedule" size={16} className="atm-text-primary-fixed" />
                      01:45 PM IST
                    </span>
                    <span>•</span>
                    <span className="atm-dest-meta-item">
                      <AtmIcon name="landscape" size={16} className="atm-text-primary-fixed" />
                      1,580m Elev
                    </span>
                  </div>
                </div>
              </div>

              {/* Metric Mosaic + Waypoints */}
              <div className="atm-overview-right">
                <div className="atm-metric-mosaic">
                  <div className="atm-mosaic-cell">
                    <span className="atm-mosaic-label">Dates</span>
                    <span className="atm-mosaic-val">{displayDates.label}</span>
                    <span className="atm-mosaic-sub">{displayDates.sub}</span>
                  </div>
                  <div className="atm-mosaic-cell">
                    <span className="atm-mosaic-label">Travellers</span>
                    <span className="atm-mosaic-val">{displayTravellers}</span>
                    <span className="atm-mosaic-sub">{displayGroupSub}</span>
                  </div>
                  <div className="atm-mosaic-cell">
                    <span className="atm-mosaic-label">Transit Mode</span>
                    <span className="atm-mosaic-val">{displayTransit}</span>
                    <span className="atm-mosaic-sub">Selected Transport: {displayTransit}</span>
                  </div>
                  <div className="atm-mosaic-cell">
                    <span className="atm-mosaic-label">Active Corridor</span>
                    <span className="atm-mosaic-val">Old Munnar Valley</span>
                    <span className="atm-mosaic-sub">Tea Sanctuary Node</span>
                  </div>
                </div>

                {/* Stylized Waypoint Map Sequence */}
                <div className="atm-waypoints-panel">
                  <div className="atm-waypoints-header">
                    <span className="atm-waypoints-title">Route Waypoints &amp; Operational Telemetry</span>
                    <span className="atm-waypoints-tag">Active Trajectory</span>
                  </div>

                  <div className="atm-waypoints-grid">
                    <div className="atm-waypoint-card">
                      <div className="atm-wp-top">
                        <span className="atm-wp-num atm-text-primary">Stop 1</span>
                        <AtmIcon name="check_circle" size={16} className="atm-text-primary" />
                      </div>
                      <span className="atm-wp-name">Aluva / Kochi Arrival</span>
                      <span className="atm-wp-status">Completed (09:40 AM)</span>
                    </div>

                    <div className="atm-waypoint-card">
                      <div className="atm-wp-top">
                        <span className="atm-wp-num atm-text-primary">Stop 2</span>
                        <AtmIcon name="check_circle" size={16} className="atm-text-primary" />
                      </div>
                      <span className="atm-wp-name">Tea Sanctuary</span>
                      <span className="atm-wp-status">Active Check-In</span>
                    </div>

                    <div
                      className={`atm-waypoint-card ${
                        decision === 'applied' ? 'atm-wp-rescheduled' : 'atm-wp-disrupted'
                      }`}
                    >
                      <div className="atm-wp-top">
                        <span
                          className={`atm-wp-num ${
                            decision === 'applied' ? 'atm-text-primary' : 'atm-text-tertiary'
                          }`}
                        >
                          Stop 3
                        </span>
                        <AtmIcon
                          name={decision === 'applied' ? 'schedule' : 'warning'}
                          size={16}
                          className={decision === 'applied' ? 'atm-text-primary' : 'atm-text-tertiary'}
                        />
                      </div>
                      <span className="atm-wp-name">Pothamedu Ridge</span>
                      <span
                        className={`atm-wp-status ${
                          decision === 'applied' ? '' : 'atm-text-tertiary'
                        }`}
                      >
                        {decision === 'applied'
                          ? 'Moved to Day 3 (07:30 AM)'
                          : 'Weather Advisory ⚠'}
                      </span>
                    </div>

                    <div
                      className={`atm-waypoint-card ${
                        decision === 'applied' ? 'atm-wp-confirmed-alt' : 'atm-wp-alt'
                      }`}
                    >
                      <div className="atm-wp-top">
                        <span className="atm-wp-num atm-text-primary">Stop 4</span>
                        <AtmIcon
                          name={decision === 'applied' ? 'check_circle' : 'auto_awesome'}
                          size={16}
                          className="atm-text-primary"
                        />
                      </div>
                      <span className="atm-wp-name">Tata Tea Museum</span>
                      <span className="atm-wp-status">
                        {decision === 'applied' ? 'Applied (02:30 PM)' : 'Proposed Alt ✦'}
                      </span>
                    </div>

                    <div className="atm-waypoint-card atm-wp-upcoming">
                      <div className="atm-wp-top">
                        <span className="atm-wp-num">Stop 5</span>
                        <AtmIcon name="schedule" size={16} className="atm-text-outline" />
                      </div>
                      <span className="atm-wp-name">Spice Pavilion</span>
                      <span className="atm-wp-status">Upcoming (07:00 PM)</span>
                    </div>
                  </div>

                  <p className="atm-waypoints-footnote">
                    Route stops and timings are illustrative sample data for demonstration.
                  </p>
                </div>
              </div>
            </div>
          </section>

          {/* SECTION 3: TRAVEL MONITORING OVERVIEW (DEMO) */}
          <section className="atm-monitoring-section" aria-labelledby="mon-overview-heading">
            <div className="atm-section-title-row">
              <h3 id="mon-overview-heading" className="atm-section-h3">Travel Monitoring Overview (Demo)</h3>
              <span className="atm-sample-tag-pill">SAMPLE DEMONSTRATION DATA</span>
            </div>

            <div className="atm-telemetry-grid">
              {/* Telemetry Card 1 */}
              <div className="atm-telemetry-card">
                <div>
                  <div className="atm-tel-top">
                    <span className="atm-tel-eyebrow">Destination Weather (Sample)</span>
                    <AtmIcon name="rainy" size={20} className="atm-text-primary" />
                  </div>
                  <div className="atm-tel-metric-row">
                    <span className="atm-tel-temp">17°C</span>
                    <span className="atm-tel-status-warn">Rain Approaching</span>
                  </div>
                  <p className="atm-tel-desc">
                    Pothamedu Ridge catchment: 85% probability between 03:00 PM – 06:00 PM (Sample forecast).
                  </p>
                  <div className="atm-advisory-callout">
                    <AtmIcon name="cloud_sync" size={18} className="atm-text-tertiary atm-shrink-0" />
                    <p>
                      <strong className="atm-text-tertiary">Active Advisory:</strong> Surface slippery, trail visibility minimal. Ridge walking discouraged.
                    </p>
                  </div>
                </div>
                <div className="atm-tel-footer-2col">
                  <div>Wind: <strong>14 km/h gusts</strong></div>
                  <div>Humidity: <strong>92%</strong></div>
                </div>
              </div>

              {/* Telemetry Card 2 */}
              <div className="atm-telemetry-card">
                <div>
                  <div className="atm-tel-top">
                    <span className="atm-tel-eyebrow">Transport Status (Sample)</span>
                    <AtmIcon name="directions_car" size={20} className="atm-text-primary" />
                  </div>
                  <div className="atm-tel-metric-row">
                    <span className="atm-tel-headline">On Schedule</span>
                  </div>
                  <p className="atm-tel-desc">
                    Selected Transport Mode: Private Cab / Transit coordinated for Day 2 itinerary activities.
                  </p>
                  <div className="atm-neutral-callout">
                    <AtmIcon name="verified_user" size={18} className="atm-text-primary atm-shrink-0" />
                    <p>
                      <strong className="atm-text-primary">Integration Notice:</strong> Delay or disruption notifications and alternative transport suggestions will display here if schedule changes occur. Note: Live status depends on connected transport provider integrations.
                    </p>
                  </div>
                </div>
                <div className="atm-tel-footer-1col">
                  <span>Pre-arranged transit staged: Hotel pickup on schedule</span>
                </div>
              </div>

              {/* Telemetry Card 3 */}
              <div className="atm-telemetry-card">
                <div>
                  <div className="atm-tel-top">
                    <span className="atm-tel-eyebrow">Route Conditions &amp; Road Feasibility (Sample)</span>
                    <AtmIcon name="alt_route" size={20} className="atm-text-primary" />
                  </div>
                  <div className="atm-tel-metric-row">
                    <span className="atm-tel-headline atm-text-primary">SH-18 Corridor Clear</span>
                  </div>
                  <p className="atm-tel-desc">
                    Paved state highway routes dry and safe. Dense mist localized near Top Station pass.
                  </p>
                  <div className="atm-neutral-callout">
                    <AtmIcon name="navigation" size={18} className="atm-text-primary atm-shrink-0" />
                    <p>
                      Alternative bypass via Tea Museum road available if required. Route timings are illustrative estimates.
                    </p>
                  </div>
                </div>
                <div className="atm-tel-footer-2col">
                  <div>Corridor: <strong className="atm-text-primary">SH-18 Open</strong></div>
                  <div>Status: <strong>Optimal</strong></div>
                </div>
              </div>
            </div>
          </section>

          {/* SECTION 4: BASELINE STATUS & DISRUPTION ADVISORY */}
          <div className="atm-baseline-card">
            <div className="atm-baseline-left">
              <div className="atm-baseline-icon">
                <AtmIcon name="check_circle" size={22} className="atm-text-primary" />
              </div>
              <div>
                <div className="atm-baseline-badges">
                  <span className="atm-baseline-pill">Normal Monitoring Status</span>
                  <span className="atm-baseline-sub">Standard Operations Baseline</span>
                </div>
                <h4 className="atm-baseline-title">
                  No disruptions detected. Your original itinerary remains on schedule.
                </h4>
                <p className="atm-baseline-desc">
                  Standard monitoring baseline: When conditions are clear, Ravel verifies upcoming travel and activity windows against connected provider feeds without modifying your plans.
                </p>
              </div>
            </div>
            <span className="atm-clear-status-pill">Status: Clear &amp; Monitored</span>
          </div>

          <section className="atm-disruption-card" aria-label="Active disruption simulation scenario">
            <div className="atm-disruption-inner">
              <div className="atm-disruption-left">
                <div className="atm-disruption-icon">
                  <AtmIcon name="crisis_alert" size={28} className="atm-text-tertiary" />
                </div>
                <div>
                  <div className="atm-disruption-badges">
                    <span className="atm-disruption-pill">
                      Active Disruption Simulation (Example Scenario) • Advisory #DSR-409
                    </span>
                    <span className="atm-disruption-time">Logged 01:30 PM IST (Sample)</span>
                  </div>
                  <h3 className="atm-disruption-title">
                    Heavy Rainfall &amp; Dense Cloudburst along Pothamedu Ridge
                  </h3>
                  <p className="atm-disruption-desc">
                    <strong>Affected:</strong> Pothamedu Viewpoint Ridge Trek (02:00 PM – 05:00 PM). Forecast indicates 100% trail dampening, zero sunset visibility, and slippery footpaths. Ravel AI has pre-discovered{' '}
                    <span className="atm-text-primary atm-font-semibold">2 indoor alternatives</span> and{' '}
                    <span className="atm-text-primary atm-font-semibold">1 rescheduled slot</span> below.
                  </p>
                </div>
              </div>

              <div className="atm-disruption-right">
                <span className="atm-sim-mode-pill">Sample Simulation Mode</span>
                <span className="atm-sim-confirm-hint">
                  {decision === 'applied'
                    ? 'Updated schedule applied in demo view'
                    : decision === 'kept'
                      ? 'Advisory dismissed — original plan kept'
                      : 'User confirmation required to update route'}
                </span>
              </div>
            </div>
          </section>

          {/* SECTION 5: TRAVEL & ROUTE MONITORING */}
          <section className="atm-monitoring-section" aria-labelledby="travel-route-heading">
            <div className="atm-section-title-row">
              <h3 id="travel-route-heading" className="atm-section-h3">Travel &amp; Route Monitoring</h3>
              <span className="atm-sample-tag-pill">SAMPLE DEMONSTRATION DATA</span>
            </div>

            <div className="atm-telemetry-grid">
              {/* Destination Weather */}
              <div className="atm-telemetry-card atm-telemetry-card--elevated">
                <div>
                  <div className="atm-tel-top">
                    <span className="atm-tel-eyebrow">Destination Weather (Sample)</span>
                    <AtmIcon name="rainy" size={20} className="atm-text-primary" />
                  </div>
                  <div className="atm-tel-metric-row">
                    <span className="atm-tel-temp">17°C</span>
                    <span className="atm-tel-status-warn">Rain Approaching</span>
                  </div>
                  <p className="atm-tel-desc">
                    Pothamedu Ridge catchment: 85% probability between 03:00 PM – 06:00 PM (Sample forecast).
                  </p>
                  <div className="atm-advisory-callout">
                    <AtmIcon name="cloud_sync" size={18} className="atm-text-tertiary atm-shrink-0" />
                    <p>
                      <strong className="atm-text-tertiary">Active Advisory:</strong> Surface slippery, trail visibility minimal. Ridge walking discouraged.
                    </p>
                  </div>
                </div>
                <div className="atm-tel-footer-2col">
                  <div>Wind: <strong>14 km/h gusts</strong></div>
                  <div>Humidity: <strong>92%</strong></div>
                </div>
              </div>

              {/* Transport Status */}
              <div className="atm-telemetry-card">
                <div>
                  <div className="atm-tel-top">
                    <span className="atm-tel-eyebrow">Transport Status (Sample)</span>
                    <AtmIcon name="directions_car" size={20} className="atm-text-primary" />
                  </div>
                  <div className="atm-tel-metric-row">
                    <span className="atm-tel-headline">On Schedule</span>
                  </div>
                  <p className="atm-tel-desc">
                    Private Cab / Chauffeur (Pre-arranged) staged for Day 2 schedule.
                  </p>
                  <div className="atm-neutral-callout">
                    <AtmIcon name="verified_user" size={18} className="atm-text-primary atm-shrink-0" />
                    <p>
                      <strong className="atm-text-primary">Integration Notice:</strong> Transport schedule coordinated for Day 2 activities. Live tracking depends on connected transport provider integrations.
                    </p>
                  </div>
                </div>
                <div className="atm-tel-footer-1col">
                  <span>Standard route standby: Portico pickup ready</span>
                </div>
              </div>

              {/* Route Conditions & Road Feasibility */}
              <div className="atm-telemetry-card">
                <div>
                  <div className="atm-tel-top">
                    <span className="atm-tel-eyebrow">Route Conditions &amp; Road Feasibility (Sample)</span>
                    <AtmIcon name="alt_route" size={20} className="atm-text-primary" />
                  </div>
                  <div className="atm-tel-metric-row">
                    <span className="atm-tel-headline atm-text-primary">SH-18 Corridor Clear</span>
                  </div>
                  <p className="atm-tel-desc">
                    Paved state highway routes dry and safe. Dense mist localized near Top Station pass.
                  </p>
                  <div className="atm-neutral-callout">
                    <AtmIcon name="navigation" size={18} className="atm-text-primary atm-shrink-0" />
                    <p>
                      Alternative bypass via Tea Museum road available if required. Route timings are illustrative estimates.
                    </p>
                  </div>
                </div>
                <div className="atm-tel-footer-2col">
                  <div>Corridor: <strong className="atm-text-primary">SH-18 Open</strong></div>
                  <div>Status: <strong>Optimal</strong></div>
                </div>
              </div>
            </div>
          </section>

          {/* SECTION 6: DYNAMIC REPLANNING (Side-by-Side Comparison) */}
          <section className="atm-replan-card" aria-labelledby="replan-heading">
            <div className="atm-replan-header">
              <div>
                <span className="atm-engine-eyebrow">Engine Proposal</span>
                <h3 id="replan-heading" className="atm-replan-heading">
                  Ravel Dynamic Replanning Comparison
                </h3>
              </div>

              <div className="atm-replan-sync-pill">
                <span className="atm-pulse-dot" aria-hidden="true" />
                <span>Coordinated via Ravel AI Planning Engine • Sample Demonstration Data</span>
              </div>
            </div>

            <div className="atm-comparison-grid">
              {incomingState?.itineraryRows?.length ? (
                <div className="atm-live-itinerary">
                  <h4>Saved itinerary</h4>
                  {incomingState.itineraryRows.map(day => (
                    <article className="atm-live-day" key={day.id || day.day_number}>
                      <strong>Day {day.day_number}: {day.title}</strong>
                      {day.description && <p>{day.description}</p>}
                      {day.activities ? (
                        <ul>{day.activities.split(/\r?\n/).map((activity, index) => (
                          <li key={`${day.day_number}-${index}`}>{activity || '(no activity text)'}</li>
                        ))}</ul>
                      ) : <p>No activities were provided for this day.</p>}
                    </article>
                  ))}
                </div>
              ) : (
                <>
              {/* Original Schedule (Disrupted) */}
              <div className={`atm-schedule-box atm-schedule-original ${decision === 'kept' ? 'selected-ring' : ''}`}>
                <div>
                  <div className="atm-schedule-top">
                    <span className="atm-schedule-title atm-text-tertiary">
                      <AtmIcon name="cancel" size={18} />
                      Original Schedule (Disrupted)
                    </span>
                    <span className="atm-flag-badge atm-flag-hazard">
                      {decision === 'kept' ? 'Retained by User' : 'Hazard Flagged'}
                    </span>
                  </div>

                  <ul className="atm-schedule-list">
                    <li className="atm-schedule-item">
                      <span className="atm-time-strong">02:00 PM:</span>
                      <span>
                        Chauffeur pickup at Tea Sanctuary veranda toward Pothamedu Ridge trailhead (Sample).
                      </span>
                    </li>
                    <li className="atm-schedule-item atm-schedule-item--hazard">
                      <span className="atm-time-hazard">02:30 PM – 05:00 PM:</span>
                      <span>
                        Pothamedu Viewpoint Ridge Trek — Heavy rainfall &amp; dense cloudburst advisory (#DSR-409).
                      </span>
                    </li>
                    <li className="atm-schedule-item">
                      <span className="atm-time-strong">05:30 PM:</span>
                      <span>
                        Sunset plateau lookout &amp; return ghat transfer to Old Munnar property (Sample).
                      </span>
                    </li>
                  </ul>
                </div>

                <div className="atm-schedule-cost-row">
                  <span>Day 2 Allocated Cost:</span>
                  <strong>₹3,200 (Permits + Guide)</strong>
                </div>
              </div>

              {/* Updated Schedule (Ravel Recommended) */}
              <div className={`atm-schedule-box atm-schedule-updated ${decision === 'applied' ? 'selected-ring-teal' : ''}`}>
                <div>
                  <div className="atm-schedule-top">
                    <span className="atm-schedule-title atm-text-primary">
                      <AtmIcon name="check_circle" size={18} />
                      Example revised schedule (illustrative only)
                    </span>
                    <span className="atm-flag-badge atm-flag-optimized">
                      Illustrative example
                    </span>
                  </div>

                  <ul className="atm-schedule-list">
                    <li className="atm-schedule-item">
                      <span className="atm-time-teal">02:15 PM:</span>
                      <span>Pre-arranged transit pickup from Bungalow Verandah</span>
                    </li>
                    <li className="atm-schedule-item atm-schedule-item--highlight">
                      <span className="atm-time-teal">02:30 PM – 04:45 PM:</span>
                      <span>Private Guided Tour &amp; Clonal Tasting at Heritage Tea Museum (Dry &amp; Warm)</span>
                    </li>
                    <li className="atm-schedule-item">
                      <span className="atm-time-teal">05:00 PM:</span>
                      <span>Artisan Cardamom Hot Brew at Covered Tea Lounge</span>
                    </li>
                    <li className="atm-schedule-item">
                      <span className="atm-time-teal">Rescheduled:</span>
                      <span>Pothamedu Trek shifted smoothly to Day 3, 07:30 AM</span>
                    </li>
                  </ul>
                </div>

                <div className="atm-schedule-cost-row">
                  <span>Revised Day 2 Cost:</span>
                  <strong className="atm-text-primary">₹2,900 (-₹300 Net Refund on Ridge Permits)</strong>
                </div>
              </div>
                </>
              )}
            </div>

            <div className="atm-replan-request">
              <label htmlFor="active-trip-replan-request">Describe the change you want</label>
              <textarea
                id="active-trip-replan-request"
                value={replanRequest}
                onChange={event => setReplanRequest(event.target.value)}
                placeholder="For example: Make day 2 less strenuous and add more museums."
                rows={3}
                disabled={isReplanning}
              />
              {replanError && <p className="atm-replan-error" role="alert">{replanError}</p>}
            </div>

            {/* Governance Notice & User Action Buttons */}
            <div className="atm-governance-bar">
              <div className="atm-governance-left">
                <AtmIcon name="lock" size={20} className="atm-text-primary atm-shrink-0" />
                <span>
                  User confirmation required. Ravel will never alter your active bookings or itinerary directions without your explicit approval.
                </span>
              </div>

              <div className="atm-governance-actions">
                <button
                  type="button"
                  className="atm-btn-keep"
                  onClick={handleKeepOriginal}
                >
                  {decision === 'kept' ? 'Original Plan Kept ✓' : 'Keep Original Plan (Dismiss)'}
                </button>
                <button
                  type="button"
                  className="atm-btn-apply"
                  onClick={handleApplyUpdatedClick}
                  disabled={isReplanning}
                >
                  <span>
                  {isReplanning ? 'Generating revised itinerary…' : 'Request revised itinerary'}
                  </span>
                  <AtmIcon name={decision === 'applied' ? 'check_circle' : 'arrow_forward'} size={18} />
                </button>
              </div>
            </div>
          </section>

          {/* SECTION 7: NOTIFICATION & TELEMETRY AUDIT LOG */}
          <section className="atm-audit-card" aria-labelledby="audit-heading">
            <div className="atm-audit-header">
              <div>
                <h3 id="audit-heading" className="atm-section-h3">Notification &amp; Telemetry Audit Log</h3>
                <p className="atm-audit-subtitle">
                  Real-time alerts generated by Ravel AI agents during Day 2 (Illustrative Sample Log).
                </p>
              </div>
              <button
                type="button"
                className="atm-config-link"
                onClick={() =>
                  setModal({
                    eyebrow: 'Notification Channels',
                    title: 'Configure In-App Notifications',
                    body:
                      'Alert preferences cover weather disruptions, transport schedule delays, and route feasibility advisories.',
                    notice:
                      'Pending Backend Integration: Automated push, email, SMS, and WhatsApp notification delivery require backend notification services (not yet connected).',
                  })
                }
              >
                Configure In-App Notifications →
              </button>
            </div>

            <div className="atm-audit-list">
              {auditLogs.map(log => (
                <div
                  key={log.id}
                  className={`atm-audit-row ${log.highlight ? 'atm-audit-row--highlight' : ''}`}
                >
                  <div className="atm-audit-left">
                    <AtmIcon
                      name={log.icon}
                      size={18}
                      className={`atm-audit-icon atm-audit-icon--${log.tone}`}
                    />
                    <div>
                      <p className="atm-audit-msg">{log.message}</p>
                      <span
                        className={`atm-audit-source ${
                          log.highlight ? 'atm-text-primary atm-font-semibold' : ''
                        }`}
                      >
                        {log.source}
                      </span>
                    </div>
                  </div>
                  <span
                    className={`atm-audit-time ${
                      log.highlight ? 'atm-text-primary atm-font-semibold' : ''
                    }`}
                  >
                    {log.timestamp}
                  </span>
                </div>
              ))}
            </div>
          </section>

          {/* SECTION 8: BOTTOM ASSISTANCE BANNER */}
          <section className="atm-concierge-banner" aria-label="Direct concierge coordination">
            <div>
              <span className="atm-concierge-eyebrow">Direct Concierge Coordination</span>
              <h3 className="atm-concierge-heading">
                Need custom route alterations or immediate assistance?
              </h3>
              <p className="atm-concierge-desc">
                Chat with Ravel AI Travel Assistant for instant custom restaurant reservations, driver reroutes, or customized pacing adjustments.
              </p>
            </div>

            <button
              type="button"
              className="atm-concierge-btn"
              onClick={() =>
                setModal({
                  eyebrow: 'RAVEL AI Assistant',
                  title: 'AI Travel Concierge Chat',
                  body:
                    'Ask the Ravel AI Assistant for sheltered alternatives, revised pickup times, or pacing updates without losing confirmed stays.',
                  notice:
                    'Pending Backend Integration: Live LLM orchestration and real-time provider rerouting are awaiting FastAPI backend connectivity.',
                })
              }
            >
              <AtmIcon name="smart_toy" size={20} className="atm-text-primary" />
              <span>Open Ravel AI Assistant →</span>
            </button>
          </section>

          {/* SAMPLE DATA DISCLAIMER */}
          <p className="atm-disclaimer">
            All real-time weather forecasts, transport schedules, vehicle locations, and disruption alerts displayed on this screen are illustrative sample data for academic demonstration. Operational features depend on connected provider APIs and traveller confirmation.
          </p>
        </div>
      </main>

      {/* ====================================================================
          FOOTER
          ==================================================================== */}
      <footer className="atm-footer" role="contentinfo">
        <div className="atm-footer-inner">
          <div className="atm-footer-grid">
            <div>
              <div className="atm-footer-brand">
                <span className="atm-brand-word">Ravel</span>
              </div>
              <p className="atm-footer-desc">
                Your AI-powered travel planner for personalized itineraries, transport discovery, weather-aware planning and dynamic replanning.
              </p>
              <div className="atm-footer-demo-pill">
                <span className="atm-id-dot" aria-hidden="true" />
                <span>AI Monitoring Engine (Demo)</span>
              </div>
            </div>

            <div>
              <h4 className="atm-footer-title">Explore</h4>
              <ul className="atm-footer-list">
                <li>
                  <button type="button" className="atm-footer-link" onClick={() => navigate('/')}>
                    Destinations
                  </button>
                </li>
                <li>
                  <button type="button" className="atm-footer-link" onClick={() => navigate('/plan')}>
                    Plan a Trip
                  </button>
                </li>
                <li>
                  <button type="button" className="atm-footer-link" onClick={() => navigate('/itinerary')}>
                    My Trips
                  </button>
                </li>
                <li>
                  <button type="button" className="atm-footer-link" onClick={() => navigate('/')}>
                    Curated Highlights
                  </button>
                </li>
              </ul>
            </div>

            <div>
              <h4 className="atm-footer-title">Features</h4>
              <ul className="atm-footer-list">
                <li>
                  <button type="button" className="atm-footer-link" onClick={() => navigate('/itinerary')}>
                    AI Itinerary Planning
                  </button>
                </li>
                <li>
                  <button type="button" className="atm-footer-link" onClick={() => navigate('/itinerary')}>
                    Hotel &amp; Transport Discovery
                  </button>
                </li>
                <li>
                  <button type="button" className="atm-footer-link" onClick={() => window.scrollTo({ top: 0, behavior: 'smooth' })}>
                    Weather &amp; Route Updates
                  </button>
                </li>
                <li>
                  <button type="button" className="atm-footer-link" onClick={() => navigate('/itinerary')}>
                    Budget Optimization
                  </button>
                </li>
                <li>
                  <button type="button" className="atm-footer-link" onClick={() => window.scrollTo({ top: 0, behavior: 'smooth' })}>
                    AI-Assisted Replanning
                  </button>
                </li>
              </ul>
            </div>

            <div>
              <h4 className="atm-footer-title">Support &amp; Information</h4>
              <ul className="atm-footer-list">
                <li>
                  <button
                    type="button"
                    className="atm-footer-link atm-footer-link--ai"
                    onClick={() =>
                      setModal({
                        eyebrow: 'RAVEL AI Assistant',
                        title: 'AI Travel Concierge Support',
                        body:
                          'Review active route advisories and compare original vs recommended schedules before confirming changes.',
                        notice: 'Live assistant chat requires FastAPI backend integration.',
                      })
                    }
                  >
                    <AtmIcon name="smart_toy" size={16} />
                    <span>Ravel AI Assistant</span>
                  </button>
                </li>
                <li><span className="atm-footer-link">Ravel Help &amp; Support</span></li>
                <li><button type="button" className="atm-footer-link" onClick={() => navigate('/')}>About Ravel</button></li>
                <li><span className="atm-footer-link">Privacy Policy</span></li>
                <li><span className="atm-footer-link">Terms of Service</span></li>
              </ul>
            </div>
          </div>

          <div className="atm-footer-bottom">
            <p>© 2026 RAVEL. All rights reserved.</p>
            <p className="atm-footer-tagline">Plan smarter. Travel better.</p>
          </div>
        </div>
      </footer>

      {/* ====================================================================
          MODAL (Confirmations, Emergency Notice, Pending Integrations)
          ==================================================================== */}
      {modal && (
        <div
          className="atm-modal-backdrop"
          role="dialog"
          aria-modal="true"
          aria-labelledby="atm-modal-title"
          onClick={() => setModal(null)}
        >
          <div className="atm-modal-card" onClick={e => e.stopPropagation()}>
            <div className="atm-modal-top">
              <div>
                <span className="atm-engine-eyebrow">{modal.eyebrow}</span>
                <h3 id="atm-modal-title" className="atm-modal-title">{modal.title}</h3>
              </div>
              <button
                type="button"
                className="atm-modal-close"
                aria-label="Close modal"
                onClick={() => setModal(null)}
              >
                <AtmIcon name="close" size={18} />
              </button>
            </div>

            <p className="atm-modal-body">{modal.body}</p>

            <div className="atm-modal-notice">
              <AtmIcon name="info" size={16} className="atm-text-primary atm-shrink-0" />
              <span>{modal.notice}</span>
            </div>

            <div className="atm-modal-actions">
              {modal.confirmLabel && modal.onConfirm ? (
                <>
                  <button
                    type="button"
                    className="atm-btn-keep"
                    onClick={() => setModal(null)}
                  >
                    Cancel
                  </button>
                  <button
                    type="button"
                    className="atm-btn-apply"
                    onClick={modal.onConfirm}
                  >
                    {modal.confirmLabel}
                  </button>
                </>
              ) : (
                <button
                  type="button"
                  className="atm-btn-apply"
                  onClick={() => setModal(null)}
                >
                  Close
                </button>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default ActiveTripMonitoringPage;
