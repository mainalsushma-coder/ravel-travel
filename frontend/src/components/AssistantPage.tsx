import { useEffect, useRef, useState } from 'react';
import { chatWithAssistant, confirmAssistantProposal, discardAssistantProposal, errorMessage, getItineraries, getTrips } from '../api/client';
import type { AssistantChatResponse, AssistantResearchResult, Trip } from '../api/client';
import { ProposalActionRunner, sendAssistantTurn } from '../api/assistantWorkflow.js';
import './AssistantPage.css';

type ProposalState = 'pending' | 'confirming' | 'confirmed' | 'discarding' | 'discarded' | 'error';
interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  response?: AssistantChatResponse;
  proposalState?: ProposalState;
  proposalError?: string;
}

const PROMPTS = ['Plan a trip for me', 'Recommend destinations', 'Find transport options', 'Improve my existing itinerary', 'Help me explore a destination'];

function safeUrl(value: unknown): string | null {
  if (typeof value !== 'string') return null;
  try { const url = new URL(value); return url.protocol === 'https:' || url.protocol === 'http:' ? url.href : null; }
  catch { return null; }
}

function researchEntries(research: AssistantChatResponse['research']): { results: AssistantResearchResult[]; limitations: string[]; provider: boolean } {
  if (Array.isArray(research)) return { results: research, limitations: [], provider: false };
  if (!research || typeof research !== 'object') return { results: [], limitations: [], provider: false };
  const results = Array.isArray(research.results) ? research.results : [];
  return {
    results,
    limitations: Array.isArray(research.limitations) ? research.limitations.map(String) : [],
    provider: results.length > 0 && results.every(result => typeof result.source === 'object' && result.source?.kind === 'provider'),
  };
}

function proposalDays(proposal: unknown): Array<Record<string, unknown>> {
  if (Array.isArray(proposal)) return proposal.filter((day): day is Record<string, unknown> => Boolean(day && typeof day === 'object'));
  if (proposal && typeof proposal === 'object') {
    const record = proposal as Record<string, unknown>;
    const days = record.days ?? record.itinerary ?? record.proposed_itinerary;
    if (Array.isArray(days)) return days.filter((day): day is Record<string, unknown> => Boolean(day && typeof day === 'object'));
    return [record];
  }
  return [];
}

function printable(value: unknown): string {
  if (value == null) return '';
  if (Array.isArray(value)) return value.map(item => typeof item === 'object' ? JSON.stringify(item) : String(item)).join(' · ');
  if (typeof value === 'object') return Object.entries(value as Record<string, unknown>).map(([key, item]) => `${key}: ${String(item ?? '')}`).join(' · ');
  return String(value);
}

function ResearchPanel({ research }: { research: AssistantChatResponse['research'] }) {
  const { results, limitations, provider } = researchEntries(research);
  if (!results.length && !limitations.length) return null;
  return <section className="assistant-research" aria-label="Research results">
    <div className="assistant-research-heading"><span>{provider ? 'Provider-backed results' : 'Web research'}</span>{!provider && results.length > 0 && <span className="assistant-unverified">Unverified search results</span>}</div>
    {results.map((result, index) => {
      const source = result.source && typeof result.source === 'object' ? result.source as Record<string, unknown> : null;
      const url = safeUrl(result.url ?? result.source_url ?? source?.url);
      const verifiedKind = result.details?.verification === 'unverified_web_search_result' ? 'web' : source?.kind === 'provider' ? 'provider' : null;
      return <article className="assistant-source" key={`${url ?? 'source'}-${index}`}>
        {url ? <a href={url} target="_blank" rel="noopener noreferrer">{result.title || 'Open source'} <span aria-hidden="true">↗</span></a> : <strong>{result.title || 'Research result'}</strong>}
        {(result.description || result.snippet) && <p>{result.description || result.snippet}</p>}
        {url && <span className="assistant-source-url">{url}</span>}
        {(verifiedKind === 'web' || (!verifiedKind && !provider)) && <small>Unverified web search result. Verify details with the source.</small>}
        {(verifiedKind === 'provider' || (provider && !verifiedKind)) && <small>Provider-backed information.</small>}
      </article>;
    })}
    {limitations.map((item, index) => <p className="assistant-limitation" key={`${index}-${item}`}>Research limitation: {item}</p>)}
  </section>;
}

function ProposalCard({ message, onConfirm, onDiscard }: { message: ChatMessage; onConfirm: (id: string) => void; onDiscard: (id: string) => void }) {
  const response = message.response;
  const proposalId = response?.proposal_id;
  const days = proposalDays(response?.itinerary_proposal);
  if (!response?.requires_confirmation || !response.itinerary_proposal) return null;
  const state = message.proposalState ?? 'pending';
  return <section className="assistant-proposal" aria-label="Proposed itinerary changes">
    <div className="assistant-proposal-top"><span className="assistant-proposal-kicker">Itinerary proposal</span><span className={`assistant-proposal-state is-${state}`}>{state === 'pending' || state === 'error' ? 'Awaiting your review' : state}</span></div>
    <h3>Review these proposed changes</h3>
    {days.length ? <div className="assistant-days">{days.map((day, index) => {
      const title = String(day.title ?? day.name ?? day.day_title ?? `Day ${day.day_number ?? index + 1}`);
      const body = ['date', 'description', 'activities', 'changes', 'location', 'notes'].map(key => [key, day[key]] as const).filter(([, value]) => value != null && value !== '').map(([key, value]) => <p key={key}><strong>{key === 'date' ? 'Date' : key[0].toUpperCase() + key.slice(1)}:</strong> {printable(value)}</p>);
      return <article className="assistant-day" key={`${title}-${index}`}><h4>{title}</h4>{body.length ? body : <p>{printable(day)}</p>}</article>;
    })}</div> : <pre className="assistant-proposal-raw">{JSON.stringify(response.itinerary_proposal, null, 2)}</pre>}
    {message.proposalError && <p className="assistant-proposal-error" role="alert">{message.proposalError}</p>}
    {state === 'pending' || state === 'error' ? <div className="assistant-proposal-actions">
      <button type="button" className="assistant-confirm" disabled={!proposalId} onClick={() => proposalId && onConfirm(proposalId)}>Confirm Changes</button>
      <button type="button" className="assistant-discard" disabled={!proposalId} onClick={() => proposalId && onDiscard(proposalId)}>Discard Proposal</button>
    </div> : <p className="assistant-proposal-result" role="status">{state === 'confirming' ? 'Confirming…' : state === 'discarding' ? 'Discarding…' : state === 'confirmed' ? 'Changes confirmed.' : state === 'discarded' ? 'Proposal discarded.' : 'Proposal status updated.'}</p>}
  </section>;
}

function AssistantMessage({ message, onConfirm, onDiscard }: { message: ChatMessage; onConfirm: (id: string) => void; onDiscard: (id: string) => void }) {
  return <article className={`assistant-message assistant-message-${message.role}`}>
    <div className="assistant-message-avatar" aria-hidden="true">{message.role === 'assistant' ? 'R' : 'Y'}</div>
    <div className="assistant-message-content"><span className="assistant-message-author">{message.role === 'assistant' ? 'RAVEL Assistant' : 'You'}</span>
      <p className="assistant-message-text">{message.content}</p>
      {message.response?.follow_up_question && <p className="assistant-follow-up">{message.response.follow_up_question}</p>}
      {message.response?.research && <ResearchPanel research={message.response.research} />}
      <ProposalCard message={message} onConfirm={onConfirm} onDiscard={onDiscard} />
    </div>
  </article>;
}

export function AssistantPage() {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState('');
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [trips, setTrips] = useState<Trip[]>([]);
  const [tripId, setTripId] = useState('');
  const [sending, setSending] = useState(false);
  const [error, setError] = useState('');
  const endRef = useRef<HTMLDivElement>(null);
  const requestLock = useRef(false);
  const proposalRunner = useRef(new ProposalActionRunner());
  const active = messages.length > 0;

  useEffect(() => { getTrips().then(setTrips).catch(() => setTrips([])); }, []);
  useEffect(() => { endRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' }); }, [messages, sending]);

  async function sendMessage(raw: string, retry = false) {
    const text = raw.trim();
    if (!text || requestLock.current) return;
    requestLock.current = true;
    setSending(true); setError('');
    let previous: ChatMessage[];
    if (retry) previous = messages;
    else {
      const userMessage: ChatMessage = { id: crypto.randomUUID(), role: 'user', content: text };
      previous = [...messages, userMessage]; setMessages(previous); setInput('');
    }
    try {
      const { response } = await sendAssistantTurn(chatWithAssistant, previous, text, tripId, conversationId);
      if (response.conversation_id) setConversationId(response.conversation_id);
      setMessages(current => [...current, {
        id: crypto.randomUUID(), role: 'assistant',
        content: response.answer?.trim() || 'I could not produce a response this time. Please try again.',
        response,
        proposalState: response.requires_confirmation && response.proposal_id ? 'pending' : undefined,
      }]);
    } catch (cause) {
      setError(errorMessage(cause, 'Your message could not be sent. Please try again.'));
    } finally { requestLock.current = false; setSending(false); }
  }

  async function updateProposal(proposalId: string, action: 'confirm' | 'discard') {
    const message = messages.find(item => item.response?.proposal_id === proposalId);
    if (!message || (message.proposalState && !['pending', 'error'].includes(message.proposalState))) return;
    setMessages(current => current.map(item => item.id === message.id ? { ...item, proposalState: action === 'confirm' ? 'confirming' : 'discarding', proposalError: undefined } : item));
    try {
      const result = await proposalRunner.current.run(proposalId, action, (id, nextAction) => nextAction === 'confirm' ? confirmAssistantProposal(id) : discardAssistantProposal(id));
      if (!result) return;
      if (action === 'confirm' && tripId) {
        await Promise.all([getTrips().then(setTrips).catch(() => undefined), getItineraries(tripId).catch(() => undefined)]);
      }
      setMessages(current => current.map(item => item.id === message.id ? { ...item, proposalState: action === 'confirm' ? 'confirmed' : 'discarded' } : item));
    } catch (cause) {
      setMessages(current => current.map(item => item.id === message.id ? { ...item, proposalState: 'error', proposalError: errorMessage(cause, `Could not ${action} this proposal. Please retry.`) } : item));
    }
  }

  function startNewConversation() { if (sending) return; setMessages([]); setConversationId(null); setError(''); setInput(''); }
  function submit(event: React.FormEvent) { event.preventDefault(); void sendMessage(input); }

  return <div className="assistant-page">
    <header className="assistant-header"><a href="/" className="assistant-brand"><span className="assistant-brand-mark">✦</span><span><strong>RAVEL</strong><small>AI Travel Planner</small></span></a>
      <nav className="assistant-nav" aria-label="Primary navigation"><a href="/plan">Plan a Trip</a><a href="/my-trips">My Trips</a><a href="/#destinations">Explore</a><a className="active" href="/assistant" aria-current="page">AI Assistant</a><a href="/account">My Account</a></nav>
      <a className="assistant-account-link" href="/account" aria-label="My Account">Account</a>
    </header>
    <main className="assistant-shell">
      <div className="assistant-page-heading"><div><span className="assistant-eyebrow"><i /> YOUR TRAVEL COMPANION</span><h1>Where would you like to go?</h1><p>Plan a journey, discover a place, or shape an itinerary together.</p></div>
        <button type="button" className="assistant-new-chat" onClick={startNewConversation} disabled={!active || sending}>＋ <span>New conversation</span></button></div>
      <section className="assistant-chat-panel" aria-label="Conversation with RAVEL Assistant">
        <div className="assistant-chat-toolbar"><div><span className="assistant-live-dot"/><strong>RAVEL Assistant</strong><span className="assistant-online">Ready to plan with you</span></div>
          <label className="assistant-trip-select">Trip context <select aria-label="Trip context" value={tripId} onChange={e => setTripId(e.target.value)}><option value="">No saved trip</option>{trips.map(trip => <option value={trip.id} key={trip.id}>{trip.destination} · {trip.start_date}</option>)}</select></label>
        </div>
        <div className={`assistant-thread${!active ? ' is-empty' : ''}`} aria-live="polite">
          {!active ? <div className="assistant-welcome"><div className="assistant-welcome-icon" aria-hidden="true">✦</div><span className="assistant-welcome-kicker">A little inspiration goes a long way</span><h2>Let’s make this trip yours.</h2><p>Tell me what you’re dreaming of. I can help you explore options, plan a route, and refine your itinerary.</p><div className="assistant-prompts">{PROMPTS.map((prompt, index) => <button type="button" key={prompt} disabled={sending} onClick={() => void sendMessage(prompt)}><span aria-hidden="true">{['✧', '⌖', '↗', '▤', '◌'][index]}</span>{prompt}<b aria-hidden="true">→</b></button>)}</div></div>
            : <div className="assistant-message-list">{messages.map(message => <div key={message.id}><AssistantMessage message={message} onConfirm={id => void updateProposal(id, 'confirm')} onDiscard={id => void updateProposal(id, 'discard')} />{message.role === 'user' && error && messages[messages.length - 1]?.id === message.id && <div className="assistant-send-error" role="alert"><span>{error}</span><button type="button" onClick={() => void sendMessage(message.content, true)} disabled={sending}>Retry</button></div>}</div>)}
              {sending && <div className="assistant-typing" role="status"><span className="assistant-message-avatar">R</span><span>RAVEL is thinking <i/><i/><i/></span></div>}
            </div>}
          <div ref={endRef}/>
        </div>
        <form className="assistant-composer" onSubmit={submit}><label className="sr-only" htmlFor="assistant-input">Message the RAVEL Assistant</label><textarea id="assistant-input" value={input} onChange={event => setInput(event.target.value)} onKeyDown={event => { if (event.key === 'Enter' && !event.shiftKey) { event.preventDefault(); void sendMessage(input); } }} placeholder="Tell me about the trip you have in mind…" rows={2} disabled={sending} />
          <div className="assistant-composer-bottom"><span>Enter to send <i>·</i> Shift + Enter for a new line</span><button className="assistant-send" type="submit" disabled={sending || !input.trim()} aria-label="Send message">{sending ? 'Sending…' : 'Send'} <span aria-hidden="true">↗</span></button></div></form>
      </section>
      <p className="assistant-footnote">Research links are starting points. Prices, schedules, and availability must be verified with providers.</p>
    </main>
  </div>;
}

export default AssistantPage;
