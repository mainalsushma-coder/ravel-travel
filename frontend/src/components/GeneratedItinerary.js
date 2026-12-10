import React, { createElement as h, useState } from 'react';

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

function GeneratedItinerary({ trip, itinerary, submittedPlan, onModify, onPrint }) {
  const days = [...itinerary].sort((a, b) => a.day_number - b.day_number);
  const [reviewed, setReviewed] = useState(false);
  const [shareStatus, setShareStatus] = useState('');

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
      h('p', { className: 'pi-generated-provider-note' },
        'Hotel bookings, transport availability, activity timings, locations, and live prices are not provided by the itinerary service. Provider integrations are pending; no booking or availability is implied.',
      ),
      h('section', { className: 'pi-generated-summary pi-generated-provider-status', 'aria-label': 'Provider integration status' },
        h('div', null, h('span', null, 'Hotels'), h('strong', null, 'Unavailable · provider integration pending')),
        h('div', null, h('span', null, 'Transport availability'), h('strong', null, 'Unavailable · provider integration pending')),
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
