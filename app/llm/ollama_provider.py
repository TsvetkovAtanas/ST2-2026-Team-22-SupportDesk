import httpx
from pydantic import ValidationError

from app.llm.base import TriageProvider, TriageSuggestion, TriageUnavailableError

SYSTEM_PROMPT = """You are a helpdesk triage assistant.
Classify the support ticket.
category: one of Billing, Technical, Account, Other.
priority: one of Low, Medium, High, Urgent.
reason: one short sentence explaining your choice.
Answer only with JSON."""


class OllamaProvider(TriageProvider):
    """LLM triage strategy: asks a local Ollama model for a suggestion."""

    def __init__(self, base_url: str, model: str, timeout: float = 30.0):
        self.base_url = base_url
        self.model = model
        self.timeout = timeout

    def suggest(self, title: str, description: str) -> TriageSuggestion:
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": f"Title: {title}\nDescription: {description}"},
            ],
            "format": TriageSuggestion.model_json_schema(),
            "stream": False,
            "options": {"temperature": 0},
        }
        try:
            response = httpx.post(f"{self.base_url}/api/chat", json=payload, timeout=self.timeout)
            response.raise_for_status()
            content = response.json()["message"]["content"]
            return TriageSuggestion.model_validate_json(content)
        except (httpx.HTTPError, KeyError, ValidationError) as e:
            raise TriageUnavailableError(f"Ollama triage failed: {e}") from e