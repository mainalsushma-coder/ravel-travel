"""Environment-backed configuration for AI integrations."""

import os

from dotenv import load_dotenv

load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")


def get_gemini_config() -> tuple[str, str]:
    """Return the configured Gemini API key and model or raise a clear error."""
    api_key = os.getenv("GEMINI_API_KEY") or GEMINI_API_KEY
    model = os.getenv("GEMINI_MODEL") or GEMINI_MODEL
    if not api_key:
        raise ValueError(
            "GEMINI_API_KEY is not configured. Set it in the environment or .env file."
        )
    return api_key, model
