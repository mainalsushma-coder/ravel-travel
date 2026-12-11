import React, { createElement as h, useEffect, useRef, useState } from 'react';
import { errorMessage, searchHotels, searchTrainStations } from '../api/client.ts';

function TrainStationInput({ label, value, onChange }) {
  const [query, setQuery] = useState('');
  const [results, setResults] = useState([]);
  const [error, setError] = useState('');
  useEffect(() => {
    let active = true;
    const text = query.trim();
    if (text.length < 2) return () => { active = false; };
    const timer = setTimeout(() => searchTrainStations(text)
      .then(response => { if (active) { setResults(response.results || []); setError(''); } })
      .catch(reason => { if (active) { setResults([]); setError(errorMessage(reason, 'Station search is unavailable.')); } }), 250);
    return () => { active = false; clearTimeout(timer); };
  }, [query]);
  return h('label', { className: 'pi-train-station-field' }, label,
    h('input', { value: value ? `${value.name} (${value.code})` : query, onChange: event => { onChange(null); setResults([]); setError(''); setQuery(event.target.value); }, placeholder: 'Type a city or station name', autoComplete: 'off', role: 'combobox', 'aria-expanded': results.length > 0, 'aria-autocomplete': 'list' }),
    results.length ? h('ul', { className: 'pi-train-station-options', role: 'listbox' }, ...results.map(station => h('li', { key: station.code, role: 'option', 'aria-selected': false },
      h('button', { type: 'button', onClick: () => { onChange(station); setQuery(''); setResults([]); setError(''); } },
        h('strong', null, station.name), h('span', null, station.code), station.city ? h('small', null, station.city) : null,
      ),
    ))) : query.trim().length >= 2 && !error ? h('span', { className: 'pi-train-station-empty', role: 'status' }, 'No matching stations found.') : null,
    error ? h('span', { className: 'pi-train-station-error', role: 'alert' }, error) : null,
    value ? h('input', { type: 'hidden', value: value.code }) : null,
  );
}

function TrainSearchForm({ trip, trainJourneyDate, trainSearchPending, trainSearchError, trainResponse, onTrainSearch }) {
  const [origin, setOrigin] = useState(null);
  const [destination, setDestination] = useState(null);
  const [journeyDate, setJourneyDate] = useState(trainJourneyDate || trip.start_date);
  const [validationError, setValidationError] = useState('');
  return h(React.Fragment, null,
    h('p', { className: 'pi-generated-provider-note' }, 'Schedules and station matches are supplied by irctc.dev, an independent train data provider. Provider fare estimates are estimates; live seat availability and classes appear only when supplied.'),
    h('form', { className: 'pi-train-search-form', onSubmit: event => { event.preventDefault(); if (!origin || !destination) { setValidationError('Select a matching origin and destination station from the suggestions.'); return; } if (origin.code === destination.code) { setValidationError('Choose two different stations.'); return; } setValidationError(''); onTrainSearch?.({ origin: origin.code, destination: destination.code, journey_date: journeyDate, passengers: trip.travellers }); } },
      h(TrainStationInput, { label: 'From', value: origin, onChange: setOrigin }),
      h(TrainStationInput, { label: 'To', value: destination, onChange: setDestination }),
      h('label', null, 'Journey date', h('input', { name: 'journey_date', type: 'date', required: true, value: journeyDate, onChange: event => setJourneyDate(event.target.value) })),
      h('button', { type: 'submit', disabled: trainSearchPending || !origin || !destination || origin.code === destination.code }, trainSearchPending ? 'Searching…' : 'Search trains'),
    ),
    validationError ? h('p', { role: 'alert' }, validationError) : null,
    trainSearchPending ? h('p', { role: 'status' }, 'Searching the configured train provider…') : null,
    trainSearchError ? h('p', { role: 'alert' }, trainSearchError) : null,
    trainResponse?.status === 'no_results' ? h('p', { role: 'status' }, 'The provider returned no trains for this route and date.') : null,
    trainResponse?.results?.length ? h('div', { className: 'pi-flight-grid' }, ...trainResponse.results.map((train, index) => h('article', { className: 'pi-flight-card', key: `${train.train_number || 'train'}-${index}` },
      h('h3', null, [train.train_name, train.train_number && `(${train.train_number})`].filter(Boolean).join(' ') || 'Train'),
      h('p', null, `${train.departure_station || 'Departure'}${train.departure_time ? ` · ${formatTrainTime(train.departure_time)}` : ''}`),
      h('p', null, `→ ${train.arrival_station || 'Arrival'}${train.arrival_time ? ` · ${formatTrainTime(train.arrival_time)}` : ''}`),
      h('div', { className: 'pi-flight-details' },
        train.duration_minutes != null ? h('span', null, formatFlightDuration(train.duration_minutes)) : null,
        train.running_days?.length ? h('span', null, `Runs: ${train.running_days.join(', ')}`) : null,
        train.distance_km != null ? h('span', null, `${train.distance_km} km`) : null,
        train.estimated_fare != null ? h('strong', null, `Provider fare estimate: ${train.fare_currency ? `${train.fare_currency} ` : ''}${train.estimated_fare}${train.fare_currency ? '' : ' (currency not supplied)'}`) : h('span', null, 'Fare not supplied'),
        train.classes?.length ? h('span', null, `Classes: ${train.classes.join(', ')}`) : h('span', null, 'Classes not supplied'),
        train.availability || h('span', null, 'Availability not supplied'),
      ),
      h('a', { className: 'pi-hotel-booking-link', href: 'https://www.irctc.co.in/nget/train-search', target: '_blank', rel: 'noreferrer' }, 'Open IRCTC booking site (external; Ravel does not book tickets)'),
    ))) : null,
  );
}

function formatDate(value) {
  const date = new Date(`${value}T00:00:00Z`);
  if (Number.isNaN(date.getTime())) return value;
  return new Intl.DateTimeFormat('en-IN', {
    day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC',
  }).format(date);
}

function dateForDay(startDate, dayNumber) {
  const date = new Date(`${startDate}T00:00:00Z`);
  if (Number.isNaN(date.getTime())) return null;
  date.setUTCDate(date.getUTCDate() + dayNumber - 1);
  return formatDate(date.toISOString().slice(0, 10));
}

function formatRupees(value) {
  return new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 0 }).format(value);
}

function formatFlightTime(value) {
  if (!value) return null;
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString('en-IN', { dateStyle: 'medium', timeStyle: 'short' });
}

function formatFlightDuration(minutes) {
  if (minutes == null || !Number.isFinite(minutes)) return null;
  const hours = Math.floor(minutes / 60);
  const remaining = minutes % 60;
  return hours ? `${hours}h ${remaining}m` : `${remaining}m`;
}

function formatTrainTime(value) {
  if (!value) return null;
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString('en-IN', { dateStyle: 'medium', timeStyle: 'short' });
}

function GeneratedItinerary({ trip, itinerary, submittedPlan, onModify, onPrint, flightResponse, flightSearchPending, flightSearchError, flightMappingUnavailable, googleFlightsUrl, trainResponse, trainSearchPending, trainSearchError, trainJourneyDate, onTrainSearch }) {
  const days = [...itinerary].sort((a, b) => a.day_number - b.day_number);
  const [reviewed, setReviewed] = useState(false);
  const [shareStatus, setShareStatus] = useState('');
  const [hotelState, setHotelState] = useState({ status: 'loading', results: [], error: '' });
  const budgetWeatherHost = useRef(null);

  useEffect(() => {
    let active = true;
    let root;
    import('react-dom/client').then(({ createRoot }) => import('./BudgetWeatherPanel.tsx').then(({ default: Panel }) => {
      if (!active || !budgetWeatherHost.current) return;
      root = createRoot(budgetWeatherHost.current);
      root.render(h(Panel, { trip, itinerary: days }));
    }));
    return () => { active = false; root?.unmount(); };
  }, [trip.id, trip.destination, trip.start_date, trip.end_date]);

  useEffect(() => {
    let active = true;
    setHotelState({ status: 'loading', results: [], error: '' });
    searchHotels({
      destination: trip.destination,
      check_in: trip.start_date,
      check_out: trip.end_date,
      adults: trip.travellers,
    }).then(response => {
      if (active) setHotelState({ status: 'success', results: response.results || [], error: '' });
    }).catch(error => {
      if (active) setHotelState({ status: 'error', results: [], error: errorMessage(error, 'Hotel search is unavailable right now.') });
    });
    return () => { active = false; };
  }, [trip.destination, trip.start_date, trip.end_date, trip.travellers]);

  const share = async () => {
    const summary = `RAVEL itinerary for ${trip.destination}, ${formatDate(trip.start_date)} – ${formatDate(trip.end_date)}`;
    try {
      if (navigator.clipboard && window.isSecureContext) {
        await navigator.clipboard.writeText(summary);
        setShareStatus('Itinerary summary copied.');
        return;
      }
    } catch {
      // Use the visible summary below when clipboard access is unavailable.
    }
    setShareStatus(summary);
  };

  return h('div', { className: 'pi-page pi-generated-page' },
    h('header', { className: 'pi-generated-header' },
      h('a', { href: '/', className: 'pi-brand-link' },
        h('span', { className: 'pi-brand-circle', 'aria-hidden': true }, '✦'),
        h('span', { className: 'pi-brand-wordmark' },
          h('strong', { className: 'pi-brand-title' }, 'RAVEL'),
          h('span', { className: 'pi-brand-sub' }, 'AI Travel Planner'),
        ),
      ),
      h('nav', { 'aria-label': 'Itinerary actions', className: 'pi-generated-actions' },
        h('button', { type: 'button', className: 'pi-utility-pill-btn', onClick: share }, 'Share Itinerary'),
        h('button', { type: 'button', className: 'pi-utility-pill-btn', onClick: onModify }, 'Modify Preferences'),
        h('button', { type: 'button', className: 'pi-utility-pill-btn', onClick: onPrint }, 'Print Itinerary'),
      ),
    ),
    h('main', { className: 'pi-generated-main' },
      shareStatus ? h('p', { className: 'pi-generated-provider-note', role: 'status' }, shareStatus) : null,
      h('div', { className: 'pi-draft-pill' }, 'AI generated itinerary'),
      h('h1', { className: 'pi-page-heading' }, `Your ${trip.destination} itinerary`),
      h('p', { className: 'pi-page-subhead' },
        `${formatDate(trip.start_date)} – ${formatDate(trip.end_date)} · ${trip.travellers} ${trip.travellers === 1 ? 'traveller' : 'travellers'} · From ${trip.starting_city || submittedPlan.origin}`,
      ),
      h('section', { className: 'pi-generated-summary', 'aria-label': 'Trip summary' },
        h('div', null, h('span', null, 'Destination'), h('strong', null, trip.destination)),
        h('div', null, h('span', null, 'Travel dates'), h('strong', null, `${formatDate(trip.start_date)} – ${formatDate(trip.end_date)}`)),
        h('div', null, h('span', null, 'Travellers'), h('strong', null, String(trip.travellers))),
        h('div', null, h('span', null, 'Trip budget'), h('strong', null, `${formatRupees(trip.budget)} total`)),
        h('div', null, h('span', null, 'Transport preference'), h('strong', null, submittedPlan.transport)),
      ),
      h('section', { className: 'pi-generated-summary pi-generated-provider-status', 'aria-label': 'Transport availability' },
        h('div', null, h('span', null, 'Transport availability'), h('strong', null, submittedPlan.transport === 'Flight' ? 'Live flight search' : submittedPlan.transport === 'Train' ? 'Train search' : 'Unavailable - provider integration pending')),
        submittedPlan.transport === 'Flight' ? h('div', { className: 'pi-flight-results', 'aria-live': 'polite' },
          flightMappingUnavailable
            ? h('p', { role: 'status' }, 'Live search is unavailable for this airport. Search Google Flights for options.')
            : flightSearchPending
              ? h('p', { role: 'status' }, 'Searching live flight options...')
              : flightSearchError
                ? h('p', { role: 'alert' }, `Flight search failed: ${flightSearchError}`)
                : flightResponse?.results?.length
                  ? h(React.Fragment, null,
                    h('p', { className: 'pi-generated-provider-note' }, `${flightResponse.source ? `Provider: ${flightResponse.source}` : ''}${flightResponse.retrieved_at ? ` | Retrieved ${formatFlightTime(flightResponse.retrieved_at)}` : ''}`),
                    ...flightResponse.results.map((flight, index) => h('article', { className: 'pi-flight-card', key: `${flight.airline ?? 'flight'}-${index}` },
                      h('div', { className: 'pi-flight-airline' }, flight.airline_logo ? h('img', { src: flight.airline_logo, alt: '', loading: 'lazy' }) : null, flight.airline ? h('strong', null, flight.airline) : null),
                      ...flight.segments.map((segment, segmentIndex) => h('div', { className: 'pi-flight-segment', key: `${flight.airline ?? 'flight'}-${segmentIndex}` },
                        segment.flight_number ? h('strong', null, segment.flight_number) : null,
                        h('span', null, `${segment.departure?.name ?? segment.departure?.code ?? 'Departure'}${formatFlightTime(segment.departure?.timestamp) ? ` - ${formatFlightTime(segment.departure.timestamp)}` : ''}`),
                        h('span', null, `-> ${segment.arrival?.name ?? segment.arrival?.code ?? 'Arrival'}${formatFlightTime(segment.arrival?.timestamp) ? ` - ${formatFlightTime(segment.arrival.timestamp)}` : ''}`),
                      )),
                      h('div', { className: 'pi-flight-details' },
                        formatFlightDuration(flight.total_duration_minutes) ? h('span', null, formatFlightDuration(flight.total_duration_minutes)) : null,
                        flight.stops != null ? h('span', null, flight.stops === 0 ? 'Nonstop' : `${flight.stops} stop${flight.stops === 1 ? '' : 's'}`) : null,
                        flight.price != null ? h('strong', null, `${flight.currency ?? ''} ${flight.price}`.trim()) : null,
                      ),
                    )),
                  )
                  : flightResponse
                    ? h('p', { role: 'status' }, 'No flight results were found for these dates.')
                    : h('p', { role: 'alert' }, 'Flight search could not start because airport or travel date details are missing.'),
          googleFlightsUrl && !flightSearchPending && (flightMappingUnavailable || flightSearchError || !flightResponse?.results?.length)
            ? h('a', { className: 'pi-hotel-booking-link', href: googleFlightsUrl, target: '_blank', rel: 'noreferrer' }, 'Open Google Flights') : null,
        ) : null,
      ),
      h('div', { ref: budgetWeatherHost, className: 'bw-panels', 'aria-label': 'Trip budget and destination weather' },
        h('p', { role: 'status' }, 'Loading trip budget and destination weather…'),
      ),
      submittedPlan.transport === 'Train' ? h('section', { className: 'pi-generated-trains', 'aria-labelledby': 'generated-trains-heading' },
        h('h2', { id: 'generated-trains-heading', className: 'pi-section-heading' }, 'Train search'),
        h(TrainSearchForm, { trip, trainJourneyDate, trainSearchPending, trainSearchError, trainResponse, onTrainSearch }),
      ) : null,
      h('section', { className: 'pi-generated-hotels', 'aria-labelledby': 'generated-hotels-heading' },
        h('div', { className: 'pi-hotels-heading' },
          h('div', null,
            h('h2', { id: 'generated-hotels-heading', className: 'pi-section-heading' }, 'Hotels'),
            h('p', { className: 'pi-generated-provider-note' }, 'Live Google Hotels search results. Availability and prices can change.'),
          ),
        ),
        hotelState.status === 'loading'
          ? h('p', { className: 'pi-generated-hotel-message', role: 'status' }, 'Searching live hotel results…')
          : null,
        hotelState.status === 'error'
          ? h('p', { className: 'pi-generated-hotel-message', role: 'alert' }, `Hotel search failed: ${hotelState.error}`)
          : null,
        hotelState.status === 'success' && hotelState.results.length === 0
          ? h('p', { className: 'pi-generated-hotel-message', role: 'status' }, 'No hotel results were found for these dates and destination.')
          : null,
        hotelState.status === 'success' && hotelState.results.length
          ? h('div', { className: 'pi-hotels-grid' }, ...hotelState.results.map((hotel, index) => h('article', {
            key: `${hotel.name}-${index}`, className: 'pi-hotel-card',
          },
          hotel.thumbnail ? h('img', { className: 'pi-hotel-image', src: hotel.thumbnail, alt: hotel.name, loading: 'lazy' }) : null,
          h('div', { className: 'pi-hotel-content' },
            h('h3', null, hotel.name),
            hotel.location ? h('p', { className: 'pi-hotel-location' }, hotel.location) : null,
            hotel.rating != null ? h('p', null, `Rating: ${hotel.rating}${hotel.review_count != null ? ` · ${hotel.review_count} reviews` : ''}`) : hotel.review_count != null ? h('p', null, `${hotel.review_count} reviews`) : null,
            hotel.price_per_night != null ? h('p', null, `Per night: ${formatRupees(hotel.price_per_night)}`) : null,
            hotel.total_price != null ? h('p', null, `Total: ${formatRupees(hotel.total_price)}`) : null,
            hotel.booking_link ? h('a', { className: 'pi-hotel-booking-link', href: hotel.booking_link, target: '_blank', rel: 'noreferrer' }, 'View booking options') : null,
          ),
          )))
          : null,
      ),
      h('section', { className: 'pi-generated-days', 'aria-labelledby': 'generated-days-heading' },
        h('h2', { id: 'generated-days-heading', className: 'pi-section-heading' }, 'Day-by-day itinerary'),
        ...days.map(day => {
          const activities = typeof day.activities === 'string'
            ? day.activities.split(/\r?\n/).map(item => item.trim()).filter(Boolean)
            : [];
          return h('article', { key: day.id, className: 'pi-generated-day' },
            h('div', { className: 'pi-generated-day-heading' },
              h('span', { className: 'pi-generated-day-number' }, `Day ${day.day_number}`),
              h('span', { className: 'pi-generated-day-date' }, dateForDay(trip.start_date, day.day_number) || 'Date unavailable'),
            ),
            h('h3', { className: 'pi-generated-day-title' }, day.title),
            day.description ? h('p', { className: 'pi-generated-day-description' }, day.description) : null,
            activities.length
              ? h('ul', { className: 'pi-generated-activities' }, ...activities.map((activity, index) => h('li', { key: `${day.id}-${index}` }, activity)))
              : h('p', { className: 'pi-generated-missing' }, 'Activity details were not included for this day.'),
          );
        }),
      ),
      h('p', { className: 'pi-generated-budget-note' },
        `The backend trip record contains a total budget of ${formatRupees(trip.budget)}. It does not return actual cost estimates or a budget breakdown.`,
      ),
      h('section', { className: 'pi-generated-review' },
        h('button', {
          type: 'button',
          className: 'pi-btn-approve',
          onClick: () => setReviewed(true),
        }, reviewed ? 'Itinerary reviewed in this session' : 'Approve My Itinerary'),
        h('p', null, 'Review confirmation is local to this session. It does not reserve hotels, transport, or activities.'),
      ),
      h('button', { type: 'button', className: 'pi-btn-modify', onClick: onModify }, 'Plan another trip'),
    ),
  );
}

export default GeneratedItinerary;
