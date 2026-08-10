import os

from crewai import LLM


def get_llm() -> LLM:
    """Build the LLM from environment variables. No keys are hardcoded."""

    openai_key = os.getenv("OPENAI_API_KEY")
    groq_key = os.getenv("GROQ_API_KEY")

    if groq_key and not openai_key:
        # Groq (free tier): its API is OpenAI-compatible, so CrewAI talks to
        # it through the native OpenAI provider with a custom base URL.
        return LLM(
            model=os.getenv("LLM_MODEL", "llama-3.3-70b-versatile"),
            api_key=groq_key,
            base_url="https://api.groq.com/openai/v1",
        )

    return LLM(
        model=os.getenv("LLM_MODEL", "gpt-4o-mini"),
        api_key=openai_key,
        base_url=os.getenv("OPENAI_BASE_URL") or None,
    )