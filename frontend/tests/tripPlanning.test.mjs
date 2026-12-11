import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import test from 'node:test';
import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import GeneratedItinerary from '../src/components/GeneratedItinerary.js';
import {
  budgetTierToTripBudget,
  createAndGenerateItinerary,
  createSingleFlight,
  loadTripItinerary,
} from '../src/api/tripPlanning.js';

const plan = {
  destination: 'Gulbarga',
  origin: 'Bangalore',
  startDate: '2027-01-10',
  endDate: '2027-01-11',
  travellers: 2,
  groupType: 'Friends',
  transport: 'Train',
  budget: '₹10,000–₹20,000',
  preferences: ['Culture & Heritage', 'Food & Cuisine'],
  pace: 'Balanced',
};

const trip = {
  id: 'trip-1',
  starting_city: 'Bangalore',
  destination: 'Gulbarga',
  start_date: '2027-01-10',
  end_date: '2027-01-11',
  budget: 40000,
  travellers: 2,
};

const rows = [
  { id: 'day-2', trip_id: 'trip-1', day_number: 2, title: 'Fort and old town', description: 'Explore the historic centre.', activities: 'Visit Gulbarga Fort\nWalk the old town' },
  { id: 'day-1', trip_id: 'trip-1', day_number: 1, title: 'Arrival in Gulbarga', description: null, activities: 'Arrive and settle in' },
];

test('trip creation sends the submitted destination, backend fields, and PLAN generation request', async () => {
  const calls = [];
  let createdTrip;
  const result = await createAndGenerateItinerary({
    plan,
    onTripCreated: value => { createdTrip = value; },
    api: {
      updatePreferences: async value => calls.push(['preferences', value]),
      getTrips: async () => [],
      createTrip: async value => { calls.push(['create', value]); return trip; },
      generateItinerary: async (id, value) => { calls.push(['generate', id, value]); return rows; },
    },
  });

  assert.equal(createdTrip.id, 'trip-1');
  assert.deepEqual(calls.map(([name]) => name), ['preferences', 'create', 'generate']);
  assert.equal(calls[1][1].destination, 'Gulbarga');
  assert.equal(calls[1][1].starting_city, 'Bangalore');
  assert.equal(calls[1][1].budget, 40000);
  assert.equal(calls[1][1].travellers, 2);
  assert.deepEqual(calls[0][1], {
    interests: plan.preferences,
    transport_preference: 'Train',
    travel_pace: 'Balanced',
  });
  assert.equal(calls[2][1], 'trip-1');
  assert.equal(calls[2][2].intent, 'PLAN');
  assert.match(calls[2][2].user_request, /Friends/);
  assert.deepEqual(result.itinerary.map(row => row.day_number), [1, 2]);
});

test('every displayed budget tier maps to the correct per-person tier total', () => {
  assert.equal(budgetTierToTripBudget('Below ₹5,000', 1), 4999);
  assert.equal(budgetTierToTripBudget('₹5,000 to <₹10,000', 2), 20000);
  assert.equal(budgetTierToTripBudget('₹10,000–₹20,000', 2), 40000);
  assert.equal(budgetTierToTripBudget('Above ₹20,000', 3), 75000);
  assert.equal(budgetTierToTripBudget('₹5,000 to <₹10,000', 1), 10000);
  assert.equal(budgetTierToTripBudget('₹10,000–₹20,000', 1), 20000);
});

test('a failed generation can retry the saved trip without creating it twice', async () => {
  let createCount = 0;
  let firstError;
  const api = {
    updatePreferences: async () => undefined,
    getTrips: async () => [],
    createTrip: async () => { createCount += 1; return trip; },
    generateItinerary: async () => { throw new Error('AI service unavailable'); },
  };
  try {
    await createAndGenerateItinerary({ plan, onTripCreated: () => {}, api });
  } catch (error) {
    firstError = error;
  }
  assert.equal(firstError.message, 'AI service unavailable');

  api.generateItinerary = async () => rows;
  const retry = await createAndGenerateItinerary({ plan, existingTrip: trip, onTripCreated: () => {}, api });
  assert.equal(retry.trip.id, 'trip-1');
  assert.equal(createCount, 1);
});

test('duplicate concurrent submits share one in-flight request', async () => {
  const singleFlight = createSingleFlight();
  let calls = 0;
  let finish;
  const work = () => {
    calls += 1;
    return new Promise(resolve => { finish = resolve; });
  };
  const first = singleFlight(work);
  const second = singleFlight(work);
  assert.equal(calls, 0);
  await Promise.resolve();
  assert.equal(calls, 1);
  finish('done');
  assert.deepEqual(await Promise.all([first, second]), ['done', 'done']);
});

test('generated view renders backend activities and dates without a Munnar fallback', () => {
  const html = renderToStaticMarkup(React.createElement(GeneratedItinerary, {
    trip,
    itinerary: rows,
    submittedPlan: plan,
    onModify: () => {},
    onPrint: () => {},
  }));
  assert.match(html, /Your Gulbarga itinerary/);
  assert.match(html, /Fort and old town/);
  assert.match(html, /Visit Gulbarga Fort/);
  assert.match(html, /11 January 2027/);
  assert.match(html, /₹40,000 total/);
  assert.match(html, /Live Google Hotels search results/);
  assert.match(html, /Searching live hotel results/);
  assert.doesNotMatch(html, /Hotels.*provider integration pending/);
  assert.doesNotMatch(html, /Munnar/);
});

test('generated view displays flight results only for Flight selection', () => {
  const flightResponse = {
    status: 'results', source: 'Google Flights', retrieved_at: '2027-01-01T10:00:00Z',
    results: [{
      airline: 'Ravel Air', airline_logo: 'https://example.test/logo.png',
      segments: [{ flight_number: 'RA 123', departure: { name: 'Kempegowda International Airport', code: 'BLR', timestamp: '2027-01-10T05:00:00Z' }, arrival: { name: 'Indira Gandhi International Airport', code: 'DEL', timestamp: '2027-01-10T08:00:00Z' } }],
      total_duration_minutes: 180, stops: 0, price: 6200, currency: 'INR', travel_class: 'Economy', booking_token: 'opaque-token',
    }],
  };
  const flightHtml = renderToStaticMarkup(React.createElement(GeneratedItinerary, {
    trip, itinerary: rows, submittedPlan: { ...plan, transport: 'Flight' }, flightResponse,
    onModify: () => {}, onPrint: () => {},
  }));
  assert.match(flightHtml, /Ravel Air/);
  assert.match(flightHtml, /RA 123/);
  assert.match(flightHtml, /Nonstop/);
  assert.match(flightHtml, /INR 6200/);
  assert.match(flightHtml, /Google Flights/);
  assert.doesNotMatch(flightHtml, /provider integration pending/);

  for (const transport of ['Train', 'Bus']) {
    const html = renderToStaticMarkup(React.createElement(GeneratedItinerary, {
      trip, itinerary: rows, submittedPlan: { ...plan, transport }, flightResponse,
      trainResponse: transport === 'Train' ? null : null,
      onModify: () => {}, onPrint: () => {},
    }));
    if (transport === 'Train') {
      assert.match(html, /Train search/);
      assert.match(html, /Type a city or station name/);
      assert.match(html, /role="combobox"/);
      assert.doesNotMatch(html, /Origin station code/);
    } else {
      assert.match(html, /provider integration pending/);
    }
    assert.doesNotMatch(html, /Ravel Air/);
  }
});

test('generated flight view handles loading, errors, and safe fallback links', () => {
  const render = props => renderToStaticMarkup(React.createElement(GeneratedItinerary, {
    trip, itinerary: rows, submittedPlan: { ...plan, transport: 'Flight' },
    onModify: () => {}, onPrint: () => {}, ...props,
  }));
  assert.match(render({ flightSearchPending: true }), /Searching live flight options/);
  const errorHtml = render({ flightSearchError: 'Provider timed out', googleFlightsUrl: 'https://www.google.com/travel/flights?q=Flights%20from%20Bangalore' });
  assert.match(errorHtml, /Flight search failed: Provider timed out/);
  assert.match(errorHtml, /href="https:\/\/www.google.com\/travel\/flights\?q=Flights%20from%20Bangalore"/);
  assert.doesNotMatch(errorHtml, /opaque-token/);
  assert.doesNotMatch(render({ flightSearchError: 'Provider timed out' }), /<a[^>]+Open Google Flights/);
});

test('generated train view handles loading, errors, no results, and provider supplied results', () => {
  const render = props => renderToStaticMarkup(React.createElement(GeneratedItinerary, {
    trip, itinerary: rows, submittedPlan: { ...plan, transport: 'Train' },
    onModify: () => {}, onPrint: () => {}, ...props,
  }));
  assert.match(render({ trainSearchPending: true }), /Searching the configured train provider/);
  assert.match(render({ trainSearchError: 'Train provider is not configured' }), /role="alert"/);
  assert.match(render({ trainResponse: { status: 'no_results', source: 'Provider', results: [], limitations: [] } }), /provider returned no trains/);
  const resultHtml = render({ trainResponse: { status: 'results', source: 'Provider', limitations: [], results: [{ train_name: 'Intercity Express', train_number: '12627', departure_station: 'Bengaluru', departure_time: '06:00', arrival_station: 'Chennai', arrival_time: '11:00', duration_minutes: 300, running_days: ['Mon'], distance_km: 350, estimated_fare: 290, fare_currency: null, classes: null, availability: null }] } });
  assert.match(resultHtml, /Intercity Express/);
  assert.match(resultHtml, /12627/);
  assert.match(resultHtml, /Provider fare estimate: 290 \(currency not supplied\)/);
  assert.match(resultHtml, /Runs: Mon/);
  assert.match(resultHtml, /Availability not supplied/);
  assert.match(resultHtml, /Classes not supplied/);
  assert.match(resultHtml, /Ravel does not book tickets/);
});

test('train search uses provider station autocomplete and requires selected codes', async () => {
  const component = await readFile(new URL('../src/components/GeneratedItinerary.js', import.meta.url), 'utf8');
  const client = await readFile(new URL('../src/api/client.ts', import.meta.url), 'utf8');
  const render = renderToStaticMarkup(React.createElement(GeneratedItinerary, {
    trip, itinerary: rows, submittedPlan: { ...plan, transport: 'Train' },
    onModify: () => {}, onPrint: () => {},
  }));
  assert.match(render, /Type a city or station name/);
  assert.match(render, /role="combobox"/);
  assert.doesNotMatch(render, /Origin station code|Destination station code/);
  assert.match(component, /searchTrainStations\(text\)/);
  assert.match(component, /onChange\(station\)/);
  assert.match(component, /origin: origin\.code, destination: destination\.code/);
  assert.match(component, /Select a matching origin and destination station/);
  assert.match(component, /No matching stations found/);
  assert.match(client, /\/api\/transport\/trains\/stations\?q=/);
});

test('My Account handles initial loading, first-time preferences, errors, profile PUT, and empty owner trips', async () => {
  const account = await readFile(new URL('../src/components/MyAccountPage.tsx', import.meta.url), 'utf8');
  const client = await readFile(new URL('../src/api/client.ts', import.meta.url), 'utf8');
  assert.match(account, /role="status" className="account-message">Loading your account/);
  assert.match(account, /role="alert" className="account-alert"/);
  assert.match(account, /reason\.status === 404\) return \{\}/);
  assert.match(account, /You have no saved trips yet/);
  assert.match(account, /updateProfile\(\{ name: name\.trim\(\), email: email\.trim\(\) \}\)/);
  assert.match(account, /updatePreferences\(payload\)/);
  assert.match(account, /getCurrentUser\(\), getTrips\(\), preferencesRequest/);
  assert.match(account, /navigate\('\/itinerary', \{ state: \{ generatedTrip: trip \} \}\)/);
  assert.match(client, /'\/api\/auth\/me', \{ method: 'PUT', body: input \}/);
  assert.match(client, /'\/api\/auth\/me\/preferences', \{ method: 'PUT', body: input \}/);
  assert.match(client, /return request\('\/api\/trips'\)/);
});

test('parent uses the same recovered plan for flight search and generated view', async () => {
  const source = await readFile(new URL('../src/components/PersonalizedItineraryPage.tsx', import.meta.url), 'utf8');
  assert.match(source, /const effectivePlan = \{/);
  assert.match(source, /submittedPlan=\{effectivePlan\}/);
  assert.match(source, /searchFlights\(\{[\s\S]*?outbound_date: effectivePlan\.startDate[\s\S]*?return_date: effectivePlan\.endDate[\s\S]*?adults: Math\.min\(9, Math\.max\(1, effectivePlan\.travellers \|\| 1\)\)/);
  assert.match(source, /effectivePlan\?\.transport\?\.toLowerCase\(\) !== 'flight'/);
  assert.match(source, /setFlightResponse\(null\)/);
  assert.match(source, /transport: routerState\?\.transport \?\? recoveredPlan\?\.transport \?\? 'Not specified'/);
});

test('recovered transport synchronizes the selected transit option without unrelated resets', async () => {
  const source = await readFile(new URL('../src/components/PersonalizedItineraryPage.tsx', import.meta.url), 'utf8');
  assert.match(source, /useEffect\(\(\) => \{\s*setSelectedTransitId\(mapInitialTransitFilter\(effectivePlan\.transport\)\);\s*\}, \[effectivePlan\.transport\]\);/);
  assert.match(source, /if \(lower\.includes\('bus'\)\) return 'sleeper-bus';/);
  assert.match(source, /if \(lower\.includes\('flight'\)\) return 'flight-cab';/);
  assert.match(source, /return 'rail-cab';/);
});

test('recovered Flight transport controls flight option visibility', async () => {
  const source = await readFile(new URL('../src/components/PersonalizedItineraryPage.tsx', import.meta.url), 'utf8');
  assert.match(source, /const visibleTransitOptions = filteredTransitOptions\.filter\(opt =>\s*!\(effectivePlan\.transport\.toLowerCase\(\) === 'flight' && opt\.id === 'flight-cab'\)\);/);
  assert.doesNotMatch(source, /visibleTransitOptions = filteredTransitOptions\.filter\(opt =>\s*!\(routerState\?\.transport/);
});

test('missing itinerary days are rejected instead of falling back to sample content', async () => {
  await assert.rejects(
    createAndGenerateItinerary({
      plan,
      onTripCreated: () => {},
      api: {
        updatePreferences: async () => undefined,
        getTrips: async () => [],
        createTrip: async () => trip,
        generateItinerary: async () => [],
      },
    }),
    /returned no itinerary days/,
  );
});

test('incomplete trip responses are rejected before itinerary generation', async () => {
  let generateCalled = false;
  await assert.rejects(
    createAndGenerateItinerary({
      plan,
      onTripCreated: () => {},
      api: {
        updatePreferences: async () => undefined,
        getTrips: async () => [],
        createTrip: async () => ({ id: 'trip-1' }),
        generateItinerary: async () => { generateCalled = true; return rows; },
      },
    }),
    /incomplete trip details/,
  );
  assert.equal(generateCalled, false);
});

test('a failed create with one matching new trip is not auto-associated without idempotency', async () => {
  let createCalls = 0;
  let error;
  try {
    await createAndGenerateItinerary({
      plan,
      onTripCreated: () => {},
      api: {
        updatePreferences: async () => {},
        getTrips: async () => createCalls ? [trip] : [],
        createTrip: async () => { createCalls += 1; throw new Error('connection lost after commit'); },
        generateItinerary: async () => rows,
      },
    });
  } catch (value) { error = value; }
  assert.equal(error.creationUncertain, true);
  assert.match(error.message, /cannot safely confirm/);
  assert.equal(createCalls, 1);
});

test('uncertain create with no uniquely new match is marked and never retried automatically', async () => {
  let createCalls = 0;
  const api = {
    updatePreferences: async () => {},
    getTrips: async () => [trip],
    createTrip: async () => { createCalls += 1; throw new Error('connection lost'); },
    generateItinerary: async () => rows,
  };
  let error;
  try {
    await createAndGenerateItinerary({ plan, onTripCreated: () => {}, api });
  } catch (value) { error = value; }
  assert.equal(error.creationUncertain, true);
  assert.match(error.message, /idempotency support/);
  assert.equal(createCalls, 1);
});

test('refresh recovery loads trip and itinerary by trip ID and rejects empty saved itineraries', async () => {
  const recovered = await loadTripItinerary('trip-1', {
    getTrip: async id => ({ ...trip, id }),
    getItineraries: async () => rows,
  });
  assert.equal(recovered.trip.id, 'trip-1');
  assert.deepEqual(recovered.itinerary.map(row => row.day_number), [1, 2]);
  await assert.rejects(loadTripItinerary('trip-1', {
    getTrip: async id => ({ ...trip, id }),
    getItineraries: async () => [],
  }), /no itinerary days/);
});
