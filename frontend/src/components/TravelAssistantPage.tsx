import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { ApiError, chatWithAssistant, errorMessage, getAccessToken, getTrips, type AssistantMessage, type ResearchResponse, type Trip } from '../api/client';
import './TravelAssistantPage.css';

interface ChatTurn { user: string; answer: string; research: ResearchResponse }

export default function TravelAssistantPage() {
  const navigate = useNavigate();
  const [trips, setTrips] = useState<Trip[]>([]);
  const [tripId, setTripId] = useState('');
  const [turns, setTurns] = useState<ChatTurn[]>([]);
  const [message, setMessage] = useState('');
  const [loading, setLoading] = useState(false);
  const [pendingQuestion, setPendingQuestion] = useState('');
  const [error, setError] = useState('');

  useEffect(() => {
    if (!getAccessToken()) { navigate('/login', { state: { returnTo: '/assistant' } }); return; }
    getTrips().then(setTrips).catch((cause: unknown) => {
      if (cause instanceof ApiError && cause.status === 401) navigate('/login', { state: { returnTo: '/assistant' } });
      else setError(errorMessage(cause, 'Could not load your trips.'));
    });
  }, [navigate]);

  const send = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const question = message.trim();
    if (!question || loading) return;
    setMessage(''); setLoading(true); setPendingQuestion(question); setError('');
    const history: AssistantMessage[] = turns.flatMap(turn => [
      { role: 'user' as const, content: turn.user }, { role: 'assistant' as const, content: turn.answer },
    ]).slice(-20);
    try {
      const reply = await chatWithAssistant({ message: question, history, ...(tripId ? { trip_id: tripId } : {}) });
      setTurns(previous => [...previous, { user: question, answer: reply.answer, research: reply.research }]);
    } catch (cause) {
      setMessage(question);
      if (cause instanceof ApiError && cause.status === 401) navigate('/login', { state: { returnTo: '/assistant' } });
      else setError(errorMessage(cause, 'The assistant could not answer. Please try again.'));
    } finally { setLoading(false); setPendingQuestion(''); }
  };

  return <main className="assistant-page">
    <header className="assistant-header">
      <div><p className="assistant-eyebrow">Ravel travel research</p><h1>Ask about your trip</h1>
        <p>Destination ideas, weather, transport and stays in one conversation.</p></div>
      <div className="assistant-header-actions"><label htmlFor="assistant-trip">Trip context</label>
        <select id="assistant-trip" value={tripId} onChange={event => setTripId(event.target.value)}>
          <option value="">No saved trip</option>{trips.map(trip => <option key={trip.id} value={trip.id}>{trip.destination} · {trip.start_date}</option>)}
        </select><button type="button" className="assistant-secondary" onClick={() => navigate('/my-trips')}>My trips</button></div>
    </header>
    <section className="assistant-chat" aria-label="Travel assistant conversation" aria-live="polite">
      {!turns.length && <div className="assistant-welcome"><h2>What would you like to research?</h2>
        <p>Try “How can I travel from Bengaluru to Goa?” or “Find stays and check the weather in Goa.”</p></div>}
      {turns.map((turn, index) => <article className="assistant-turn" key={`${index}-${turn.user}`}>
        <div className="assistant-bubble user-bubble"><span>You</span><p>{turn.user}</p></div>
        <div className="assistant-bubble"><span>Ravel</span><p className="assistant-answer">{turn.answer}</p>
          {!!turn.research.results.length && <div className="research-results"><h3>Research and sources</h3>
            {(['destination', 'weather', 'transport', 'accommodation'] as const).map(category => {
              const items = turn.research.results.filter(item => item.category === category);
              if (!items.length) return null;
              return <section className="research-section" key={category}><h4>{category === 'destination' ? 'Places' : category[0].toUpperCase() + category.slice(1)}</h4>
                {items.map((item, itemIndex) => <article className="research-item" key={`${item.source.name}-${itemIndex}`}>
                  <div><strong>{item.title}</strong>
                    {typeof item.details.condition === 'string' && <p>{item.details.condition}{item.details.temperature != null ? ` · ${item.details.temperature}°` : ''}</p>}
                    {typeof item.details.attribution === 'string' && <p>{item.details.attribution} (<a href={String(item.details.attribution_url)} target="_blank" rel="noreferrer">license</a>)</p>}
                    {typeof item.details.route === 'string' && <p>{item.details.route} · No live schedule or fare data</p>}
                    {typeof item.details.availability === 'string' && <p>{item.details.availability}</p>}
                    {typeof item.details.address === 'string' && <p>{item.details.address}</p>}
                  </div><a href={item.source.url} target="_blank" rel="noreferrer">{item.source.name} ↗</a>
                </article>)}
              </section>;
            })}
          </div>}
          {turn.research.limitations.map((limitation, limitationIndex) => <p className="assistant-limitation" key={limitationIndex}>{limitation}</p>)}
        </div>
      </article>)}
      {loading && <div className="assistant-bubble user-bubble"><span>You</span><p>{pendingQuestion}</p></div>}
      {loading && <p className="assistant-loading" role="status">Researching your question…</p>}
      {error && <p className="assistant-error" role="alert">{error}</p>}
    </section>
    <form className="assistant-composer" onSubmit={send}>
      <label htmlFor="assistant-message">Your travel question</label>
      <textarea id="assistant-message" value={message} onChange={event => setMessage(event.target.value)} maxLength={1000}
        placeholder="Ask about destinations, weather, transport or stays…" rows={3} disabled={loading} />
      <button type="submit" disabled={loading || message.trim().length < 2}>{loading ? 'Researching…' : 'Send question'}</button>
    </form>
  </main>;
}
