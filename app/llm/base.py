from abc import ABC, abstractmethod
from pydantic import BaseModel

from app.models.enums import Category, Priority


class TriageUnavailableError(Exception):
    """Raised when a provider cannot produce a valid suggestion."""

class TriageSuggestion(BaseModel):
    """What every provider must return: validated, never free text."""
    category: Category
    priority: Priority
    reason: str


class TriageProvider(ABC):
    """Strategy pattern: one interface, interchangeable triage providers.

    OllamaProvider uses a local LLM; KeywordProvider uses simple rules
    and is the fallback. The provider is chosen in .env, so callers
    never change when it is swapped.
    """

    @abstractmethod
    def suggest(self, title: str, description: str) -> TriageSuggestion:
        """Return a suggested category and priority for a ticket."""

