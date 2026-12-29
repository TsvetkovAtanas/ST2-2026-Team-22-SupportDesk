from app.config import setting
from app.llm.base import TriageProvider
from app.llm.keyword_provider import KeywordProvider
from app.llm.ollama_provider import OllamaProvider


def create_triage_provider(name: str) -> TriageProvider:
    """Factory pattern: builds the triage provider named in config.

    Callers ask for a provider by name and get a TriageProvider back;
    they never construct a concrete class or know its settings.
    """
    if name == "ollama":
        return OllamaProvider(setting.ollama_url, setting.ollama_model)
    if name == "keyword":
        return KeywordProvider()
    raise ValueError(f"Unknown LLM_PROVIDER: {name!r}")