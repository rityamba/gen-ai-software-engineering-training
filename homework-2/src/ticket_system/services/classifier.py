"""Rule-based classification (§7.2). Pure: depends only on the text and the keyword rules."""

import re

from ticket_system.models import Category, Priority, Suggestion
from ticket_system.services.keywords import (
    CATEGORY_KEYWORDS,
    PRIORITY_KEYWORDS,
    REPRODUCTION_SIGNS,
    Keys,
)

MAX_CONFIDENCE = 0.95
BASE_CONFIDENCE = 0.5
CONFIDENCE_STEP = 0.15

# Left and right quotation marks, and the modifier letter used as an apostrophe.
APOSTROPHES = dict.fromkeys((0x2018, 0x2019, 0x02BC), "'")

Patterns = dict[str, re.Pattern[str]]


def compile_keys(keys: Keys) -> Patterns:
    """Whole words: no letter, digit or underscore next to a variant; a hyphen may be (D38)."""
    return {
        key: re.compile(rf"(?<!\w)(?:{'|'.join(map(re.escape, (key, *variants)))})(?!\w)")
        for key, variants in keys.items()
    }


CATEGORY_PATTERNS = {name: compile_keys(keys) for name, keys in CATEGORY_KEYWORDS.items()}
PRIORITY_PATTERNS = {name: compile_keys(keys) for name, keys in PRIORITY_KEYWORDS.items()}
REPRODUCTION_PATTERNS = compile_keys(REPRODUCTION_SIGNS)


def classify(subject: str, description: str) -> Suggestion:
    # Examined separately, so that a phrase never spans both fields (FR-7.4).
    texts = (normalise(subject), normalise(description))
    categories = {name: find(keys, texts) for name, keys in CATEGORY_PATTERNS.items()}
    signs = find(REPRODUCTION_PATTERNS, texts)
    priorities = {name: find(keys, texts) for name, keys in PRIORITY_PATTERNS.items()}

    competing = with_bug_report(categories, signs)
    # max returns the first of equals, so the order of the rules decides a tie.
    category = max(competing, key=lambda name: len(competing[name]))
    evidence = competing[category]
    if not evidence:
        category = Category.OTHER
    priority = next((name for name, keys in priorities.items() if keys), Priority.MEDIUM)
    found = [*categories.values(), signs, *priorities.values()]

    return Suggestion(
        category=category,
        priority=priority,
        confidence=confidence(len(evidence), sum(map(len, competing.values()))),
        reasoning=f"{reason('Category', category, evidence)} "
        f"{reason('Priority', priority, priorities.get(priority, []))}",
        # A key can be in two groups ("suggestion"); dict keeps the order and the first of them.
        keywords_found=tuple(dict.fromkeys(key for keys in found for key in keys)),
    )


def normalise(text: str) -> str:
    return " ".join(text.lower().translate(APOSTROPHES).split())


def find(patterns: Patterns, texts: tuple[str, ...]) -> list[str]:
    """Each key counts once, however many variants and fields it appears in."""
    return [key for key, pattern in patterns.items() if any(map(pattern.search, texts))]


def with_bug_report(
    categories: dict[Category, list[str]], signs: list[str]
) -> dict[Category, list[str]]:
    """A defect with reproduction steps is a bug_report, which then takes the place of
    technical_issue and counts the evidence of both (FR-7.2)."""
    defects = categories[Category.TECHNICAL_ISSUE]
    if not defects or not signs:
        return categories
    return {
        (Category.BUG_REPORT if name is Category.TECHNICAL_ISSUE else name): (
            defects + signs if name is Category.TECHNICAL_ISSUE else keys
        )
        for name, keys in categories.items()
    }


def confidence(winner: int, total: int) -> float:
    """Grows with the evidence, falls when other categories also match (FR-7.5)."""
    if not winner:
        return 0.0
    strength = min(MAX_CONFIDENCE, BASE_CONFIDENCE + CONFIDENCE_STEP * (winner - 1))
    return round(strength * winner / total, 2)


def reason(subject: str, value: str, keys: list[str]) -> str:
    matched = ", ".join(f'"{key}"' for key in keys)
    return f"{subject} {value}: {f'matched {matched}' if keys else 'no keywords found'}."
