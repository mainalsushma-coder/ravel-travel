import { useEffect, useMemo, useRef, useState } from 'react';
import { createExpense, deleteExpense, getBudgetSummary, getDestinationWeather, updateExpense } from '../api/client';
import type { BudgetSummary, DestinationWeather, ExpenseCategory, Trip, ItineraryRow, TripExpense } from '../api/client';

const categories: ExpenseCategory[] = ['transport', 'accommodation', 'food', 'activities', 'shopping', 'miscellaneous'];
const labels: Record<ExpenseCategory, string> = { transport: 'Transport', accommodation: 'Accommodation', food: 'Food', activities: 'Activities & sightseeing', shopping: 'Shopping', miscellaneous: 'Miscellaneous' };
const inr = (value: number) => new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 2 }).format(value);

export default function BudgetWeatherPanel({ trip, itinerary }: { trip: Trip; itinerary: ItineraryRow[] }) {
  const [budget, setBudget] = useState<BudgetSummary | null>(null);
  const [weather, setWeather] = useState<DestinationWeather | null>(null);
  const [error, setError] = useState('');
  const [weatherError, setWeatherError] = useState('');
  const [busy, setBusy] = useState(false);
  const [editing, setEditing] = useState<TripExpense | null>(null);
  const createKey = useRef<string | null>(null);
  const requestVersion = useRef(0);
  const [form, setForm] = useState({ category: 'food' as ExpenseCategory, amount: '', description: '', expense_date: trip.start_date });

  useEffect(() => {
    let alive = true;
    const version = ++requestVersion.current;
    setBudget(null); setWeather(null); setError(''); setWeatherError('');
    getBudgetSummary(trip.id).then(value => { if (alive) setBudget(value); }).catch(e => { if (alive) setError(e instanceof Error ? e.message : 'Budget could not be loaded.'); });
    getDestinationWeather(trip.destination).then(value => { if (alive) setWeather(value); }).catch(e => { if (alive) setWeatherError(e instanceof Error ? e.message : 'Weather is unavailable right now.'); });
    return () => { alive = false; if (requestVersion.current === version) requestVersion.current += 1; };
  }, [trip.id, trip.destination]);

  const refreshBudget = async (version: number, tripId: string) => {
    try {
      const value = await getBudgetSummary(tripId);
      if (requestVersion.current === version) { setBudget(value); setError(''); }
    } catch (e) {
      if (requestVersion.current === version) setError(e instanceof Error ? e.message : 'Budget could not be refreshed.');
    }
  };

  const forecastByDate = useMemo(() => new Map((weather?.weather.forecast ?? []).map(day => [day.date, day])), [weather]);
  const tripDates = useMemo(() => {
    const dates: string[] = [];
    const cursor = new Date(`${trip.start_date}T00:00:00Z`);
    const end = new Date(`${trip.end_date}T00:00:00Z`);
    if (!/^\d{4}-\d{2}-\d{2}$/.test(trip.start_date) || !/^\d{4}-\d{2}-\d{2}$/.test(trip.end_date) || Number.isNaN(cursor.getTime()) || Number.isNaN(end.getTime()) || cursor.toISOString().slice(0, 10) !== trip.start_date || end.toISOString().slice(0, 10) !== trip.end_date || cursor > end) return dates;
    while (cursor <= end && dates.length < 60) { dates.push(cursor.toISOString().slice(0, 10)); cursor.setUTCDate(cursor.getUTCDate() + 1); }
    return dates;
  }, [trip.start_date, trip.end_date]);
  const suggestions = useMemo(() => {
    if (!weather) return [];
    const days = tripDates.map(date => forecastByDate.get(date)).filter(Boolean);
    const tips = new Set<string>();
    if (days.some(day => (day?.precipitation_probability ?? 0) >= 40 || /rain|drizzle|thunderstorm/i.test(day?.condition ?? ''))) tips.add('Pack a compact rain jacket or umbrella.');
    if (days.some(day => (day?.temperature_min ?? 99) < 12)) tips.add('Bring a warm layer for cooler mornings and evenings.');
    if (days.some(day => (day?.temperature_max ?? 0) >= 30)) tips.add('Pack breathable clothing and sun protection.');
    if (days.some(day => (day?.temperature_min ?? 99) >= 12 && (day?.temperature_max ?? 0) < 30)) tips.add('Comfortable walking layers should suit the available forecast.');
    return [...tips];
  }, [weather, tripDates, forecastByDate]);

  const resetForm = () => { setEditing(null); setForm({ category: 'food', amount: '', description: '', expense_date: trip.start_date }); };
  const submit = async (event: React.FormEvent) => {
    event.preventDefault(); setBusy(true); setError(''); const version = requestVersion.current; const tripId = trip.id;
    try {
      const input = { ...form, amount: Number(form.amount), description: form.description.trim() };
      if (editing) await updateExpense(tripId, editing.id, input);
      else {
        createKey.current ??= globalThis.crypto?.randomUUID?.() ?? `${Date.now()}-${Math.random().toString(36).slice(2)}`;
        await createExpense(tripId, input, createKey.current);
        createKey.current = null;
      }
      if (requestVersion.current === version) { resetForm(); await refreshBudget(version, tripId); }
    } catch (e) { if (requestVersion.current === version) setError(e instanceof Error ? e.message : 'Expense could not be saved.'); }
    finally { if (requestVersion.current === version) setBusy(false); }
  };
  const edit = (item: TripExpense) => { setEditing(item); setForm({ category: item.category, amount: String(item.amount), description: item.description, expense_date: item.expense_date }); };
  const remove = async (item: TripExpense) => { setBusy(true); setError(''); const version = requestVersion.current; const tripId = trip.id; try { await deleteExpense(tripId, item.id); if (requestVersion.current === version) await refreshBudget(version, tripId); } catch (e) { if (requestVersion.current === version) setError(e instanceof Error ? e.message : 'Expense could not be deleted.'); } finally { if (requestVersion.current === version) setBusy(false); } };

  return <div className="bw-panels">
    <section className="pi-side-card bw-card" id="budget-heading" aria-labelledby="bw-budget-title">
      <div><span className="pi-engine-eyebrow pi-engine-eyebrow--compact">TRIP FINANCES</span><h3 id="bw-budget-title" className="pi-side-heading">Budget &amp; expenses</h3><p className="pi-side-subhead">{trip.destination} · group budget in INR</p></div>
      {error && <p role="alert" className="bw-error">{error}</p>}
      {!budget ? <p role="status">Loading trip budget…</p> : <>
        <div className="bw-stats"><div><span>Total budget</span><strong>{inr(budget.budget)}</strong></div><div><span>Spent</span><strong>{inr(budget.spent)}</strong></div><div><span>Remaining</span><strong className={budget.remaining < 0 ? 'bw-over' : ''}>{inr(budget.remaining)}</strong></div></div>
        <div className="bw-progress-label"><span>Budget used</span><strong>{budget.percent_used.toFixed(1)}%</strong></div><progress className="bw-progress" max="100" value={Math.min(100, Math.max(0, budget.percent_used))} aria-label={`${budget.percent_used.toFixed(1)} percent of budget used`} />
        {budget.remaining < 0 && <p className="bw-warning" role="status">Over budget by {inr(Math.abs(budget.remaining))}.</p>}
        <h4 className="bw-subtitle">Spending by category</h4>
        {categories.map(category => <div className="bw-category" key={category}><span>{labels[category]}</span><strong>{inr(budget.category_totals[category] ?? 0)}</strong></div>)}
        <h4 className="bw-subtitle">{editing ? 'Edit expense' : 'Add expense'}</h4>
        <form className="bw-form" onSubmit={submit}>
          <label>Category<select value={form.category} onChange={e => setForm({ ...form, category: e.target.value as ExpenseCategory })}>{categories.map(category => <option key={category} value={category}>{labels[category]}</option>)}</select></label>
          <label>Amount (INR)<input required type="number" min="0.01" step="0.01" value={form.amount} onChange={e => setForm({ ...form, amount: e.target.value })} /></label>
          <label>Date<input required type="date" value={form.expense_date} onChange={e => setForm({ ...form, expense_date: e.target.value })} /></label>
          <label>Description<input required maxLength={1000} value={form.description} onChange={e => setForm({ ...form, description: e.target.value })} /></label>
          <div className="bw-actions"><button type="submit" disabled={busy}>{busy ? 'Saving…' : editing ? 'Save changes' : 'Add expense'}</button>{editing && <button type="button" onClick={resetForm}>Cancel</button>}</div>
        </form>
        <h4 className="bw-subtitle">Expense history</h4>
        {budget.expenses.length === 0 ? <p>No expenses recorded for this trip yet.</p> : <ul className="bw-history">{budget.expenses.map(item => <li key={item.id}><div><strong>{item.description}</strong><span>{labels[item.category]} · {item.expense_date}</span></div><strong>{inr(item.amount)}</strong><button type="button" disabled={busy} onClick={() => edit(item)} aria-label={`Edit ${item.description}`}>Edit</button><button type="button" disabled={busy} onClick={() => void remove(item)} aria-label={`Delete ${item.description}`}>Delete</button></li>)}</ul>}
        <p className="bw-note">Estimated pricing and traveller settlements are not provided by the current backend. Expense payer details are not stored.</p>
      </>}
    </section>
    <section className="pi-side-card bw-card" id="weather-heading" aria-labelledby="bw-weather-title">
      <div><span className="pi-engine-eyebrow pi-engine-eyebrow--compact">OPEN-METEO FORECAST</span><h3 id="bw-weather-title" className="pi-side-heading">Weather in {weather?.destination ?? trip.destination}</h3></div>
      {weatherError && <p role="alert" className="bw-error">{weatherError}</p>}
      {!weather && !weatherError && <p role="status">Loading destination weather…</p>}
      {weather && <><div className="bw-current"><strong>{weather.weather.temperature}°C</strong><span>{weather.weather.condition}</span><small>Feels like {weather.weather.feels_like}°C · Wind {weather.weather.wind_speed} km/h · Humidity {weather.weather.humidity}%</small></div>
        <h4 className="bw-subtitle">Forecast by itinerary day</h4>
        <ul className="bw-forecast">{itinerary.map(row => { const dayDate = new Date(`${trip.start_date}T00:00:00Z`); const validStart = /^\d{4}-\d{2}-\d{2}$/.test(trip.start_date) && !Number.isNaN(dayDate.getTime()) && dayDate.toISOString().slice(0, 10) === trip.start_date; if (validStart && Number.isInteger(row.day_number) && row.day_number > 0) dayDate.setUTCDate(dayDate.getUTCDate() + row.day_number - 1); const date = validStart && Number.isInteger(row.day_number) && row.day_number > 0 ? dayDate.toISOString().slice(0, 10) : undefined; const withinTrip = Boolean(date && tripDates.includes(date)); const day = date && withinTrip ? forecastByDate.get(date) : undefined; return <li key={row.id}><div><strong>Day {row.day_number} · {date ?? 'Date unavailable'}</strong><span>{row.title}</span></div>{day ? <span>{day.condition} · {day.temperature_min}°–{day.temperature_max}°C{day.precipitation_probability == null ? '' : ` · Rain ${day.precipitation_probability}%`}</span> : <span>{date && withinTrip ? 'Forecast unavailable for this date' : 'Outside the available trip-date forecast range'}</span>}</li>; })}</ul>
        <h4 className="bw-subtitle">Packing suggestions</h4>{suggestions.length ? <ul className="bw-tips">{suggestions.map(tip => <li key={tip}>{tip}</li>)}</ul> : <p>No trip-date forecast is available to make weather-based packing suggestions.</p>}
      </>}
    </section>
  </div>;
}
