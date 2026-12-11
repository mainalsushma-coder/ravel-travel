from typing import Literal

from pydantic import BaseModel, Field


ResearchCategory = Literal["destination", "weather", "transport", "accommodation"]


class ResearchRequest(BaseModel):
    question: str = Field(min_length=3, max_length=1000)
    origin: str | None = Field(default=None, max_length=100)
    destination: str | None = Field(default=None, max_length=100)
    categories: list[ResearchCategory] | None = Field(default=None, max_length=4)


class ResearchSource(BaseModel):
    name: str
    url: str
    kind: Literal["provider", "official", "data"]


class ResearchItem(BaseModel):
    category: ResearchCategory
    title: str
    details: dict = Field(default_factory=dict)
    source: ResearchSource | None = None


class ResearchResponse(BaseModel):
    query: str
    destination: str | None = None
    origin: str | None = None
    results: list[ResearchItem]
    limitations: list[str]


class ConversationMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=4000)


class AssistantRequest(BaseModel):
    message: str = Field(min_length=2, max_length=1000)
    history: list[ConversationMessage] = Field(default_factory=list, max_length=20)
    trip_id: str | None = Field(default=None, max_length=100)
    conversation_id: str | None = Field(default=None, min_length=8, max_length=100)


class AssistantResponse(BaseModel):
    answer: str
    research: ResearchResponse
    follow_up_question: str | None = None
    conversation_id: str | None = None
    intent: str = "conversation"
    itinerary_proposal: dict | None = None
    proposal_id: str | None = None
    requires_confirmation: bool = False
