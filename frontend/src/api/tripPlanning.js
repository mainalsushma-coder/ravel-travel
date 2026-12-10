const budgetBands = [
  { label: 'below', amountPerTraveller: 4999 },
  { lower: 5000, upper: 10000, amountPerTraveller: 10000 },
  { lower: 10000, upper: 20000, amountPerTraveller: 20000 },
  { label: 'above', amountPerTraveller: 25000 },
];

export function budgetTierToTripBudget(label, travellers) {
  if (!Number.isInteger(travellers) || travellers < 1) {
    throw new Error('Traveller count must be a positive whole number.');
  }

  const normalized = label.toLowerCase();
  let amountPerTraveller;
  if (normalized.includes('below')) {
    amountPerTraveller = budgetBands[0].amountPerTraveller;
  } else if (normalized.includes('above')) {
    amountPerTraveller = budgetBands[3].amountPerTraveller;
  } else {
    const values = [...label.matchAll(/[\d,]+/g)].map(([value]) => Number(value.replaceAll(',', '')));
    const band = budgetBands.find(item => 'lower' in item && item.lower === values[0] && item.upper === values[1]);
    amountPerTraveller = band?.amountPerTraveller;
  }

  if (!amountPerTraveller) throw new Error('Choose a supported budget range before generating an itinerary.');
  return amountPerTraveller * travellers;
}

export function validateItineraryRows(value) {
  if (!Array.isArray(value) || value.length === 0) {
    throw new Error('The AI service returned no itinerary days. Please try again.');
  }

  const valid = value.every(row =>
    row && typeof row === 'object' &&
    typeof row.id === 'string' && row.id.length > 0 &&
    typeof row.trip_id === 'string' && row.trip_id.length > 0 &&
    Number.isInteger(row.day_number) && row.day_number > 0 &&
    typeof row.title === 'string' && row.title.trim().length > 0 &&
    (row.description === null || typeof row.description === 'string') &&
    (row.activities === null || typeof row.activities === 'string')
  );

  if (!valid) throw new Error('The AI service returned an itinerary in an unexpected format. Please try again.');
  return [...value].sort((a, b) => a.day_number - b.day_number);
}

export function makeItineraryRequest(plan) {
  const details = [
    `Selected budget tier: ${plan.budget} per traveller.`,
    `Transport preference: ${plan.transport}.`,
    plan.groupType ? `Travel group: ${plan.groupType}.` : '',
    plan.preferences.length ? `Interests: ${plan.preferences.join(', ')}.` : '',
    plan.pace ? `Travel pace: ${plan.pace}.` : '',
  ].filter(Boolean);

  return { intent: 'PLAN', user_request: details.join(' ') };
}

export async function createAndGenerateItinerary({ plan, existingTrip, onTripCreated, onStep, api }) {
  let trip = existingTrip;
  if (!trip) {
    onStep?.('Saving your travel preferences…');
    await api.updatePreferences({
      interests: plan.preferences,
      transport_preference: plan.transport,
      travel_pace: plan.pace,
    });

    onStep?.('Creating your trip…');
    const createInput = {
      starting_city: plan.origin.trim(),
      destination: plan.destination.trim(),
      start_date: plan.startDate,
      end_date: plan.endDate,
      budget: budgetTierToTripBudget(plan.budget, plan.travellers),
      travellers: plan.travellers,
    };
    let previousTripIds;
    try {
      if (!api.getTrips) throw new Error('Trip list recovery is unavailable.');
      const previousTrips = await api.getTrips();
      previousTripIds = new Set(Array.isArray(previousTrips) ? previousTrips.map(item => item?.id) : []);
    } catch {
      throw new Error('Could not check your existing trips before creation. Please try again when My Trips is available.');
    }
    try {
      trip = await api.createTrip(createInput);
    } catch (createError) {
      // A network or server error can happen after the backend committed the trip.
      // Reconcile against the authenticated trip list and never blindly POST again.
      let matches = [];
      try {
        matches = await api.getTrips();
      } catch {
        // Keep the creation outcome marked uncertain below.
      }
      const matchingTrips = Array.isArray(matches) ? matches.filter(candidate =>
        !previousTripIds.has(candidate?.id) &&
        candidate && candidate.destination === createInput.destination &&
        candidate.starting_city === createInput.starting_city &&
        candidate.start_date === createInput.start_date &&
        candidate.end_date === createInput.end_date &&
        candidate.budget === createInput.budget &&
        candidate.travellers === createInput.travellers &&
        typeof candidate.id === 'string' && candidate.id.trim()
      ) : [];
      if (Number.isInteger(createError?.status) && createError.status >= 400 && createError.status < 500) {
        throw createError;
      }
      const recoveryError = new Error(
        matchingTrips.length === 1
          ? 'A matching new trip appeared in My Trips, but Ravel cannot safely confirm it belongs to this request. Check My Trips and do not resubmit. Safe automatic recovery requires backend idempotency support.'
          : 'Trip creation could not be confirmed. Check My Trips before trying again. Safe automatic retry requires backend idempotency support.'
      );
      recoveryError.creationUncertain = true;
      recoveryError.cause = createError;
      throw recoveryError;
    }

    // The response (or a unique reconciled match) confirms the trip now exists.
    // Retain it before validation/generation so a later failure cannot recreate it.
    if (trip && typeof trip.id === 'string' && trip.id.trim()) onTripCreated(trip);

    if (!trip || typeof trip.id !== 'string' || !trip.id.trim() ||
        trip.destination !== plan.destination.trim() ||
        trip.start_date !== plan.startDate || trip.end_date !== plan.endDate ||
        trip.travellers !== plan.travellers ||
        typeof trip.budget !== 'number' || !Number.isFinite(trip.budget) || trip.budget <= 0 ||
        (trip.starting_city !== null && typeof trip.starting_city !== 'string')) {
      throw new Error('The server returned incomplete trip details. Please try again.');
    }
  }

  onStep?.('Generating your AI itinerary…');
  const itinerary = validateItineraryRows(
    await api.generateItinerary(trip.id, makeItineraryRequest(plan)),
  );
  const firstDate = Date.parse(`${trip.start_date}T00:00:00Z`);
  const lastDate = Date.parse(`${trip.end_date}T00:00:00Z`);
  const expectedDays = Math.floor((lastDate - firstDate) / 86400000) + 1;
  if (!Number.isFinite(firstDate) || !Number.isFinite(lastDate) || expectedDays < 1 ||
      itinerary.length !== expectedDays ||
      itinerary.some((row, index) => row.trip_id !== trip.id || row.day_number !== index + 1)) {
    throw new Error('The AI service returned incomplete itinerary days for this trip. Please try again.');
  }
  return { trip, itinerary };
}

export async function loadTripItinerary(tripId, api) {
  const trip = await api.getTrip(tripId);
  if (!trip || trip.id !== tripId || typeof trip.start_date !== 'string' || typeof trip.end_date !== 'string') {
    throw new Error('The saved trip could not be loaded.');
  }
  const itinerary = validateItineraryRows(await api.getItineraries(tripId));
  const firstDate = Date.parse(`${trip.start_date}T00:00:00Z`);
  const lastDate = Date.parse(`${trip.end_date}T00:00:00Z`);
  const expectedDays = Math.floor((lastDate - firstDate) / 86400000) + 1;
  if (!Number.isFinite(firstDate) || !Number.isFinite(lastDate) || expectedDays < 1 ||
      itinerary.length !== expectedDays ||
      itinerary.some((row, index) => row.trip_id !== trip.id || row.day_number !== index + 1)) {
    throw new Error('No complete generated itinerary is available for this trip yet.');
  }
  return { trip, itinerary };
}

export function createSingleFlight() {
  let inFlight = null;
  return action => {
    if (inFlight) return inFlight;
    inFlight = Promise.resolve().then(action).finally(() => {
      inFlight = null;
    });
    return inFlight;
  };
}
