from app.llm.base import TriageProvider, TriageSuggestion
from app.models.enums import Category, Priority

CATEGORY_KEYWORDS = {
    Category.BILLING: ["invoice", "charge", "charged", "payment", "refund", "bill"],
    Category.TECHNICAL: ["error", "crash", "bug", "broken", "not working", "slow"],
    Category.ACCOUNT: ["password", "login", "log in", "account", "username", "sign in"],
}

URGENT_KEYWORDS = ["urgent", "asap", "down", "immediately", "critical"]


class KeywordProvider(TriageProvider):
    """Rule-based triage strategy: no AI, always available; used as the fallback."""

    def suggest(self, title: str, description: str) -> TriageSuggestion:
        text = f"{title} {description}".lower()

        category = Category.OTHER
        matched = None
        for cat, words in CATEGORY_KEYWORDS.items():
            for word in words:
                if word in text:
                    category, matched = cat, word
                    break
            if matched:
                break

        urgent = any(word in text for word in URGENT_KEYWORDS)
        priority = Priority.URGENT if urgent else Priority.MEDIUM

        reason = f"Matched keyword: '{matched}'" if matched else "No category keyword found"
        return TriageSuggestion(category=category, priority=priority, reason=reason)