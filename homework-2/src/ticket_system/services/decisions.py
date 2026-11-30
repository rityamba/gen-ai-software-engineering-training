"""Log of classification decisions (FR-7.10)."""

import json

from ticket_system.logs import decision_logger
from ticket_system.models import Ticket


def log_decision(ticket: Ticket) -> None:
    """Nothing the customer wrote is logged: keywords come from the rules, not from the text."""
    suggestion = ticket.classification
    if suggestion is None:
        return
    decision_logger.info(
        "ticket=%s source=%s category=%s priority=%s "
        "suggested_category=%s suggested_priority=%s confidence=%.2f keywords=%s",
        ticket.id,
        suggestion.source,
        ticket.category,
        ticket.priority,
        suggestion.category or "none",
        suggestion.priority or "none",
        suggestion.confidence,
        json.dumps(suggestion.keywords_found),
    )
