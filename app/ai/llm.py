"""Gemini chat model factory using LangChain's official Google integration."""

from langchain_google_genai import ChatGoogleGenerativeAI

from app.ai.config import get_gemini_config


def create_gemini_model(**kwargs: object) -> ChatGoogleGenerativeAI:
    """Create a Gemini chat model from environment configuration."""
    api_key, model = get_gemini_config()
    return ChatGoogleGenerativeAI(
        model=model,
        google_api_key=api_key,
        **kwargs,
    )
