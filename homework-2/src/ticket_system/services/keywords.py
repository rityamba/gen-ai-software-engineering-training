"""Keyword rules (§7.1). The only place to change them; the algorithm is in classifier.py.

Each group maps a key, which is also its first variant, to its other variants. The order of
groups and keys is the order in which found keywords are reported.
"""

from ticket_system.models import Category, Priority

Keys = dict[str, tuple[str, ...]]

# In the order that decides a tie. bug_report is technical_issue with reproduction signs.
CATEGORY_KEYWORDS: dict[Category, Keys] = {
    Category.ACCOUNT_ACCESS: {
        "login": ("log in", "logging in", "sign in"),
        "password": ("passwords",),
        "2fa": ("two-factor", "two factor"),
        "locked out": ("account locked",),
        "account access": ("access my account",),
    },
    Category.BILLING_QUESTION: {
        "payment": ("payments", "paid"),
        "invoice": ("invoices",),
        "refund": ("refunds", "refunded"),
        "charge": ("charges", "charged"),
        "billing": ("bill", "billed"),
        "subscription": ("subscriptions",),
    },
    Category.TECHNICAL_ISSUE: {
        "error": ("errors",),
        "crash": ("crashes", "crashed", "crashing"),
        "bug": ("bugs",),
        "defect": ("defects",),
        "not working": ("doesn't work", "does not work", "stopped working"),
        "broken": (),
        "timeout": ("timeouts", "timed out"),
        "freeze": ("freezes", "frozen"),
    },
    Category.FEATURE_REQUEST: {
        "feature request": ("new feature",),
        "enhancement": ("enhancements",),
        "suggestion": ("suggestions", "suggest"),
        "please add": ("add support for",),
        "would be nice": ("would be great",),
    },
}

REPRODUCTION_SIGNS: Keys = {
    "steps to reproduce": ("reproduction steps", "how to reproduce"),
    "expected result": ("expected behavior", "expected behaviour"),
    "actual result": ("actual behavior", "actual behaviour"),
    "reproducible": ("can be reproduced",),
}

# From the highest priority to the lowest; the first one with a key wins.
PRIORITY_KEYWORDS: dict[Priority, Keys] = {
    Priority.URGENT: {
        "can't access": ("cannot access", "can not access"),
        "critical": (),
        "production down": (),
        "security": (),
    },
    Priority.HIGH: {"important": (), "blocking": (), "asap": ()},
    Priority.LOW: {"minor": (), "cosmetic": (), "suggestion": ("suggestions",)},
}
