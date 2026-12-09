import { useEffect, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import {
  ApiError,
  clearAccessToken,
  errorMessage,
  generateItinerary,
  getAccessToken,
  getItineraries,
  getTrip,
  getTrips,
  type ItineraryRow,
  type Trip,
} from '../api/client';
import './LiveItineraryPage.css';

interface ItineraryNavigationState {
  tripId?: string;
  trip?: Trip;
  itineraryRows?: ItineraryRow[];
  destination?: string;
}

const EMPTY_NAVIGATION_STATE: ItineraryNavigationState = {};

function loginForSession(navigate: ReturnType<typeof useNavigate>, state: ItineraryNavigationState) {
  navigate('/login', {
    state: {
      returnTo: '/my-trips',
      returnState: state.tripId ? state : undefined,
      message: 'Sign in to view your saved trips.',
    },
  });
}

function activitiesFor(day: ItineraryRow): string[] {
  return day.activities == null ? [] : day.activities.split(/\r?\n/);
}

export default function LiveItineraryPage() {
  const navigate = useNavigate();
  const location = useLocation();
  const initial = (location.state as ItineraryNavigationState | null) ?? EMPTY_NAVIGATION_STATE;
  const [trips, setTrips] = useState<Trip[]>([]);
  const [trip, setTrip] = useState<Trip | null>(initial.trip ?? null);
  const [rows, setRows] = useState<ItineraryRow[] | null>(initial.itineraryRows ?? null);
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [replanRequest, setReplanRequest] = useState('');
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    const load = async () => {
      setLoading(true);
      setError(null);
      if (!getAccessToken()) {
        loginForSession(navigate, initial);
        setLoading(false);
        return;
      }
      try {
        if (initial.tripId) {
          const loadedTrip = initial.trip ?? await getTrip(initial.tripId);
          const loadedRows = initial.itineraryRows ?? await getItineraries(loadedTrip.id);
          if (!active) return;
          setTrip(loadedTrip);
          setRows(loadedRows);
        } else {
          const savedTrips = await getTrips();
          if (active) setTrips(savedTrips);
        }
      } catch (cause) {
        if (!active) return;
        if (cause instanceof ApiError && cause.status === 401) {
          loginForSession(navigate, initial);
          return;
        }
        setError(errorMessage(cause, 'Unable to load your saved trips.'));
      } finally {
        if (active) setLoading(false);
      }
    };
    void load();
    return () => { active = false; };
  }, [location.key, initial, navigate]);

  const openTrip = async (tripId: string) => {
    if (!getAccessToken()) {
      loginForSession(navigate, { tripId });
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const selectedTrip = await getTrip(tripId);
      let selectedRows = await getItineraries(selectedTrip.id);
      if (!selectedRows.length) {
        setGenerating(true);
        selectedRows = await generateItinerary(selectedTrip.id, { intent: 'PLAN' });
      }
      if (!selectedRows.length) throw new Error('The backend returned an empty itinerary. Please try generating it again.');
      setTrip(selectedTrip);
      setRows(selectedRows);
      setReplanRequest('');
    } catch (cause) {
      if (cause instanceof ApiError && cause.status === 401) {
        loginForSession(navigate, { tripId });
        return;
      }
      setError(errorMessage(cause, 'Unable to load this trip itinerary.'));
    } finally {
      setLoading(false);
      setGenerating(false);
    }
  };

  const submitReplan = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const instruction = replanRequest.trim();
    if (!trip) {
      setError('Load a saved trip before requesting a replan.');
      return;
    }
    if (!getAccessToken()) {
      loginForSession(navigate, { tripId: trip.id, trip, itineraryRows: rows ?? [] });
      return;
    }
    if (!instruction) {
      setError('Describe the itinerary change you want before requesting a replan.');
      return;
    }
    setGenerating(true);
    setError(null);
    try {
      const updatedRows = await generateItinerary(trip.id, {
        intent: 'REPLAN', user_request: instruction,
      });
      if (!updatedRows.length) throw new Error('The backend returned an empty revised itinerary. Your saved itinerary was not changed.');
      setRows(updatedRows);
      setReplanRequest('');
    } catch (cause) {
      if (cause instanceof ApiError && cause.status === 401) {
        loginForSession(navigate, { tripId: trip.id, trip, itineraryRows: rows ?? [] });
        return;
      }
      setError(errorMessage(cause, 'Replanning failed. Your saved itinerary is still shown.'));
    } finally {
      setGenerating(false);
    }
  };

  return (
    <main className="live-itinerary-page">
      <header className="live-itinerary-header">
        <div>
          <p className="live-eyebrow">Ravel travel planner</p>
          <h1>{trip ? `Your itinerary for ${trip.destination}` : 'Your saved trips'}</h1>
          {trip && <p>{trip.start_date} to {trip.end_date} · {trip.travellers} travellers</p>}
        </div>
        <div className="live-header-actions">
          <button type="button" className="live-button secondary" onClick={() => navigate('/plan')}>Plan a trip</button>
          <button type="button" className="live-button secondary" onClick={() => navigate('/assistant')}>Travel assistant</button>
          {trip && rows && <button
            type="button"
            className="live-button secondary"
            onClick={() => navigate('/active-trip', { state: {
              tripId: trip.id, trip, itineraryRows: rows,
              destination: trip.destination, origin: trip.starting_city ?? '',
              startDate: trip.start_date, endDate: trip.end_date, travellers: trip.travellers,
            } })}
          >Trip monitoring</button>}
          <button type="button" className="live-button secondary" onClick={() => { clearAccessToken(); navigate('/login'); }}>Sign out</button>
        </div>
      </header>

      {error && <div className="live-error" role="alert">{error}</div>}
      {loading && <p className="live-status" role="status">Loading your trips…</p>}

      {!loading && !trip && !error && (
        <section className="live-trip-list" aria-label="Saved trips">
          {trips.length ? trips.map(savedTrip => (
            <article className="live-trip-card" key={savedTrip.id}>
              <div>
                <h2>{savedTrip.destination}</h2>
                <p>{savedTrip.starting_city} · {savedTrip.start_date} to {savedTrip.end_date}</p>
              </div>
              <button type="button" className="live-button" onClick={() => void openTrip(savedTrip.id)}>
                Open itinerary
              </button>
            </article>
          )) : (
            <div className="live-empty">
              <p>You don’t have any saved trips yet.</p>
              <button type="button" className="live-button" onClick={() => navigate('/plan')}>Create a trip</button>
            </div>
          )}
        </section>
      )}

      {!loading && trip && rows && (
        <>
          <section className="live-day-list" aria-label="Generated itinerary">
            {!rows.length && <p className="live-empty">No itinerary is available for this trip yet.</p>}
            {rows.map(day => (
              <article className="live-day-card" key={day.id || `${day.trip_id}-${day.day_number}`}>
                <div className="live-day-heading">
                  <span>Day {day.day_number}</span>
                  <h2>{day.title}</h2>
                </div>
                {day.description && <p className="live-day-description">{day.description}</p>}
                <ul>
                  {activitiesFor(day).length
                    ? activitiesFor(day).map((activity, index) => (
                      <li key={`${day.day_number}-${index}`}>{activity || <span className="live-muted">(no activity text)</span>}</li>
                    ))
                    : <li className="live-muted">No activities were provided for this day.</li>}
                </ul>
              </article>
            ))}
          </section>

          <form className="live-replan-form" onSubmit={submitReplan}>
            <h2>Request an itinerary change</h2>
            <label htmlFor="replan-request">What would you like to change?</label>
            <textarea
              id="replan-request"
              value={replanRequest}
              onChange={event => setReplanRequest(event.target.value)}
              placeholder="For example: Make day 2 less strenuous and add more museums."
              rows={3}
              disabled={generating}
            />
            <button type="submit" className="live-button" disabled={generating || !replanRequest.trim()}>
              {generating ? 'Generating…' : 'Replan itinerary'}
            </button>
          </form>
        </>
      )}

      {generating && <p className="live-status" role="status">The AI workflow is preparing your itinerary…</p>}
    </main>
  );
}
