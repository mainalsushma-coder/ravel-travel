export function buildAssistantChatPayload(messages, message, tripId, conversationId) {
  return {
    message,
    history: messages.slice(0, -1).slice(-20).map(({ role, content }) => ({ role, content })),
    trip_id: tripId || null,
    conversation_id: conversationId || null,
  };
}

export async function sendAssistantTurn(api, messages, message, tripId, conversationId) {
  const payload = buildAssistantChatPayload(messages, message, tripId, conversationId);
  return { payload, response: await api(payload) };
}

export class ProposalActionRunner {
  #pending = new Set();

  async run(proposalId, action, api) {
    if (this.#pending.has(proposalId)) return false;
    this.#pending.add(proposalId);
    try {
      const result = await api(proposalId, action);
      const expected = action === 'confirm' ? 'confirmed' : 'discarded';
      if (result?.status !== expected) throw new Error(`The server did not confirm that this proposal was ${action === 'confirm' ? 'applied' : 'discarded'}.`);
      return result;
    } finally {
      this.#pending.delete(proposalId);
    }
  }
}
