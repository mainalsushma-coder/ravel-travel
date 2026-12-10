import React, { createElement as h, useEffect, useState } from 'react';
import { errorMessage, searchHotels } from '../api/client.ts';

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

function GeneratedItinerary({ trip, itinerary, submittedPlan, onModify, onPrint, flightResponse, flightSearchPending, flightSearchError, flightMappingUnavailable, googleFlightsUrl }) {
  const days = [...itinerary].sort((a, b) => a.day_number - b.day_number);
  const [reviewed, setReviewed] = useState(false);
  const [shareStatus, setShareStatus] = useState('');
  const [hotelState, setHotelState] = useState({ status: 'loading', results: [], error: '' });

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
        h('div', null, h('span', null, 'Transport availability'), h('strong', null, submittedPlan.transport === 'Flight' ? 'Live flight search' : 'Unavailable - provider integration pending')),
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
