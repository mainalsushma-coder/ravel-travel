import { useEffect, useState, type FormEvent } from 'react';
import { useNavigate } from 'react-router-dom';
import { ApiError, getAccessToken, getCurrentUser, getPreferences, getTrips, logoutUser, updatePreferences, updateProfile } from '../api/client';
import type { PreferenceUpdate, Trip, UserPreferences, UserProfile } from '../api/client';
import './MyAccountPage.css';

const preferenceFields: Array<[keyof PreferenceUpdate, string, 'text' | 'list']> = [
  ['travel_style', 'Travel style', 'text'], ['interests', 'Interests', 'list'],
  ['food_preference', 'Food preferences', 'text'], ['accommodation_preference', 'Accommodation', 'text'],
  ['transport_preference', 'Transport', 'text'], ['travel_pace', 'Travel pace', 'text'],
];

export function MyAccountPage() {
  const navigate = useNavigate();
  const [profile, setProfile] = useState<UserProfile | null>(null);
  const [trips, setTrips] = useState<Trip[]>([]);
  const [preferences, setPreferences] = useState<UserPreferences>({});
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (!getAccessToken()) { navigate('/login', { replace: true, state: { from: '/account' } }); return; }
    let active = true;
    const preferencesRequest = getPreferences().catch(reason => {
      if (reason instanceof ApiError && reason.status === 404) return {};
      throw reason;
    });
    void Promise.all([getCurrentUser(), getTrips(), preferencesRequest]).then(([user, savedTrips, prefs]) => {
      if (!active) return;
      setProfile(user); setName(user.name); setEmail(user.email); setTrips(savedTrips); setPreferences(prefs);
    }).catch(reason => {
      if (!active) return;
      if (reason instanceof ApiError && reason.status === 401) { navigate('/login', { replace: true, state: { from: '/account' } }); return; }
      setError(reason instanceof Error ? reason.message : 'Unable to load your account.');
    }).finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [navigate]);

  const saveProfile = async (event: FormEvent) => {
    event.preventDefault(); setSaving(true); setNotice(''); setError('');
    try { const updated = await updateProfile({ name: name.trim(), email: email.trim() }); setProfile(updated); setName(updated.name); setEmail(updated.email); setNotice('Profile saved.'); }
    catch (reason) { setError(reason instanceof Error ? reason.message : 'Unable to save profile.'); }
    finally { setSaving(false); }
  };
  const savePreferences = async (event: FormEvent) => {
    event.preventDefault(); setSaving(true); setNotice(''); setError('');
    const payload: PreferenceUpdate = { ...preferences };
    try { const updated = await updatePreferences(payload); setPreferences(updated); setNotice('Preferences saved.'); }
    catch (reason) { setError(reason instanceof Error ? reason.message : 'Unable to save preferences.'); }
    finally { setSaving(false); }
  };
  const signOut = () => { logoutUser(); navigate('/login', { replace: true }); };

  return <main className="account-page">
    <header className="account-header"><button type="button" className="account-brand" onClick={() => navigate('/')}>✦ RAVEL</button><nav aria-label="Account navigation"><button type="button" onClick={() => navigate('/plan')}>Plan a trip</button><button type="button" onClick={() => navigate('/my-trips')}>My trips</button><button type="button" className="account-signout" onClick={signOut}>Log out</button></nav></header>
    <div className="account-content"><p className="account-eyebrow">YOUR RAVEL</p><h1>My account</h1><p className="account-lead">Manage your profile, travel preferences, and saved journeys.</p>
      {loading ? <p role="status" className="account-message">Loading your account…</p> : <>
        {error && <p role="alert" className="account-alert">{error}</p>}{notice && <p role="status" className="account-success">{notice}</p>}
        {profile && <section className="account-card"><h2>Profile</h2><form onSubmit={saveProfile}><label>Name<input value={name} onChange={event => setName(event.target.value)} required minLength={2} maxLength={100} autoComplete="name" /></label><label>Email<input type="email" value={email} onChange={event => setEmail(event.target.value)} required maxLength={255} autoComplete="email" /></label><button disabled={saving || !name.trim() || !email.trim()} type="submit">Save profile</button></form></section>}
        <section className="account-card"><h2>Travel preferences</h2><form onSubmit={savePreferences} className="account-preferences">{preferenceFields.map(([key, label, type]) => <label key={key}>{label}<input value={type === 'list' ? (preferences.interests ?? []).join(', ') : String(preferences[key] ?? '')} onChange={event => setPreferences(current => ({ ...current, [key]: type === 'list' ? event.target.value.split(',').map(item => item.trim()).filter(Boolean) : event.target.value }))} placeholder={type === 'list' ? 'Separate interests with commas' : 'Not set'} /></label>)}<button disabled={saving} type="submit">Save preferences</button></form></section>
        <section className="account-card" id="saved-trips"><h2>Saved trips</h2>{trips.length === 0 ? <p className="account-message">You have no saved trips yet. Start planning to see your trips here.</p> : <ul className="account-trips">{trips.map(trip => <li key={trip.id}><button type="button" onClick={() => navigate('/itinerary', { state: { generatedTrip: trip } })}><strong>{trip.destination}</strong><span>{trip.start_date} – {trip.end_date}</span><span>From {trip.starting_city || 'Origin not set'}</span></button></li>)}</ul>}</section>
      </>}
    </div>
  </main>;
}
