"""Ticket models and validation rules (FR-1, FR-5)."""

from datetime import datetime
from enum import StrEnum
from typing import Annotated, Any
from uuid import UUID

from email_validator import EmailNotValidError, validate_email
from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    model_validator,
)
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


# Every rejected tag or field is reported, so their number has to be limited (D35).
MAX_TAGS = 50
MAX_FIELDS = 100
TOO_MANY_TAGS = f"Must have at most {MAX_TAGS} tags"
TOO_MANY_FIELDS = f"Must have at most {MAX_FIELDS} fields"


def check_tag_count(value: Any) -> Any:
    """Runs before the tags are checked; max_length alone would report every invalid tag first."""
    if isinstance(value, list | tuple) and len(value) > MAX_TAGS:
        raise PydanticCustomError("too_many_tags", TOO_MANY_TAGS)
    return value


# Lengths are counted after Model's str_strip_whitespace has removed surrounding whitespace (D17).
Text = Annotated[str, Field(min_length=1)]
Subject = Annotated[str, Field(min_length=1, max_length=200)]
Description = Annotated[str, Field(min_length=10, max_length=2000)]
Email = Annotated[str, AfterValidator(check_email)]
Tags = Annotated[tuple[Text, ...], Field(max_length=MAX_TAGS), BeforeValidator(check_tag_count)]


class Model(BaseModel):
    """Unknown fields are rejected, text is trimmed, instances are immutable.

    Trimming also makes Pydantic reject text that is not valid Unicode (D25).
    """

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, frozen=True)


class InputModel(Model):
    """Supplied by a client."""

    @model_validator(mode="before")
    @classmethod
    def check_field_count(cls, data: Any) -> Any:
        if isinstance(data, dict) and len(data) > MAX_FIELDS:
            raise PydanticCustomError("too_many_fields", TOO_MANY_FIELDS)
        return data


class Metadata(InputModel):
    source: Source = Source.API
    browser: Text | None = None
    device_type: DeviceType | None = None


class TicketFields(InputModel):
    """Editable fields with the same rules on creation and update."""

    customer_id: Text
    customer_email: Email
    customer_name: Text
    subject: Subject
    description: Description
    assigned_to: Text | None = None
    tags: Tags = ()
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


class Suggestion(Model):
    """What the rules suggest for a text (§5.2)."""

    category: Category
    priority: Priority
    confidence: Annotated[float, Field(ge=0, le=1)]
    reasoning: str
    keywords_found: tuple[str, ...]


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


class CreationOptions(Model):
    """Query parameters of creation and import (FR-1.6, FR-6.7)."""

    auto_classify: bool = False
