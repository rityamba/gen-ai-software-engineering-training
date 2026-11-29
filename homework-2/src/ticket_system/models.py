"""Ticket models and validation rules (FR-1, FR-5)."""

from datetime import datetime
from enum import StrEnum
from typing import Annotated
from uuid import UUID

from email_validator import EmailNotValidError, validate_email
from pydantic import AfterValidator, BaseModel, ConfigDict, Field
from pydantic_core import PydanticCustomError


class Category(StrEnum):
    ACCOUNT_ACCESS = "account_access"
    TECHNICAL_ISSUE = "technical_issue"
    BILLING_QUESTION = "billing_question"
    FEATURE_REQUEST = "feature_request"
    BUG_REPORT = "bug_report"
    OTHER = "other"


class Priority(StrEnum):
    URGENT = "urgent"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class Status(StrEnum):
    NEW = "new"
    IN_PROGRESS = "in_progress"
    WAITING_CUSTOMER = "waiting_customer"
    RESOLVED = "resolved"
    CLOSED = "closed"


class Source(StrEnum):
    WEB_FORM = "web_form"
    EMAIL = "email"
    API = "api"
    CHAT = "chat"
    PHONE = "phone"


class DeviceType(StrEnum):
    DESKTOP = "desktop"
    MOBILE = "mobile"
    TABLET = "tablet"


class ClassificationSource(StrEnum):
    AUTO = "auto"
    MANUAL = "manual"


def check_email(value: str) -> str:
    """Return the address as sent. Pydantic's EmailStr would accept and drop a display name,
    and change the case of the domain (D30)."""
    try:
        validate_email(value, check_deliverability=False)
    except EmailNotValidError:
        # The library's message names characters of the input.
        raise PydanticCustomError("email", "Must be a valid email address") from None
    return value


# Lengths are counted after Model's str_strip_whitespace has removed surrounding whitespace (D17).
Text = Annotated[str, Field(min_length=1)]
Subject = Annotated[str, Field(min_length=1, max_length=200)]
Description = Annotated[str, Field(min_length=10, max_length=2000)]
Email = Annotated[str, AfterValidator(check_email)]


class Model(BaseModel):
    """Unknown fields are rejected, text is trimmed, instances are immutable.

    Trimming also makes Pydantic reject text that is not valid Unicode (D25).
    """

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, frozen=True)


class Metadata(Model):
    source: Source = Source.API
    browser: Text | None = None
    device_type: DeviceType | None = None


class TicketFields(Model):
    """Editable fields with the same rules on creation and update."""

    customer_id: Text
    customer_email: Email
    customer_name: Text
    subject: Subject
    description: Description
    assigned_to: Text | None = None
    tags: tuple[Text, ...] = ()
    metadata: Metadata = Metadata()


class TicketCreate(TicketFields):
    category: Category = Category.OTHER
    priority: Priority = Priority.MEDIUM
    status: Status = Status.NEW


class TicketUpdate(TicketFields):
    """Category, priority and status have no defaults: an omitted status must not reopen a
    resolved ticket (D15)."""

    category: Category
    priority: Priority
    status: Status


class Classification(Model):
    """The latest suggestion. The ticket's own category and priority are in force (D26)."""

    category: Category | None
    priority: Priority | None
    confidence: Annotated[float, Field(ge=0, le=1)]
    reasoning: str
    keywords_found: tuple[str, ...]
    source: ClassificationSource
    classified_at: datetime | None
    overridden_at: datetime | None


class Ticket(TicketUpdate):
    """A stored ticket: the editable fields and the server-owned ones (FR-1.2)."""

    id: UUID
    created_at: datetime
    updated_at: datetime
    resolved_at: datetime | None
    classification: Classification | None = None


class TicketFilters(Model):
    """Exact-match filters, combined with AND (FR-2.2). None means no filter."""

    category: Category | None = None
    priority: Priority | None = None
    status: Status | None = None
    assigned_to: Text | None = None
    customer_id: Text | None = None
