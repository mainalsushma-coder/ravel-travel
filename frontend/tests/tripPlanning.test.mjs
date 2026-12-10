import assert from 'node:assert/strict';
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
