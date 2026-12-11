import type { AssistantChatRequest, AssistantChatResponse, AssistantProposalResult } from './client';
export function buildAssistantChatPayload(messages: Array<{role:'user'|'assistant';content:string}>, message:string, tripId:string, conversationId:string|null): AssistantChatRequest;
export function sendAssistantTurn(api:(payload:AssistantChatRequest)=>Promise<AssistantChatResponse>, messages:Array<{role:'user'|'assistant';content:string}>, message:string, tripId:string, conversationId:string|null):Promise<{payload:AssistantChatRequest;response:AssistantChatResponse}>;
export class ProposalActionRunner {
  run(proposalId:string, action:'confirm'|'discard', api:(proposalId:string,action:'confirm'|'discard')=>Promise<AssistantProposalResult>):Promise<AssistantProposalResult|false>;
}
