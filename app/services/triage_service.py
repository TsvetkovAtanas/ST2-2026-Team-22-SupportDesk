from app.config import setting
from app.llm.base import TriageProvider, TriageSuggestion, TriageUnavailableError
from app.llm.factory import create_triage_provider
from app.llm.keyword_provider import KeywordProvider
from app.models import Ticket


class TriageService:
    """Runs the configured provider; falls back to keyword rules if it fails."""

    def __init__(self, primary: TriageProvider, fallback: TriageProvider):
        self.primary = primary
        self.fallback = fallback

    def suggest(self, ticket: Ticket) -> tuple[TriageSuggestion, bool]:
        """Return the suggestion and whether the fallback was used."""
        try:
            return self.primary.suggest(ticket.title, ticket.description), False
        except TriageUnavailableError:
            return self.fallback.suggest(ticket.title, ticket.description), True


def get_triage_service() -> TriageService:
    return TriageService(
        primary=create_triage_provider(setting.llm_provider),
        fallback=KeywordProvider(),
    )