import enum
from datetime import datetime
from typing import TYPE_CHECKING

import sqlmodel
from pydantic_extra_types.timezone_name import TimeZoneName
from sqlmodel import Column, DateTime, Field, Relationship, SQLModel

from kayman.schemas._custom_types import SATimezone
from kayman.schemas.event_entry import EventEntryRead

if TYPE_CHECKING:
    from kayman.schemas.event_entry import EventEntry
    from kayman.schemas.transaction import Transaction, TransactionRead
    from kayman.schemas.transaction_event_link import (
        TransactionEventLink,
        TransactionEventLinkRead,
    )

TIMESTAMP_DESCRIPTION = (
    "The moment of intent to spend, e.g. when a booking was made. "
    "To clear the event, it must not be later than any of its transactions."
)
TIMEZONE_DESCRIPTION = "IANA zone of where the event took place"


class EventType(enum.Enum):
    EXPENSE = "EXPENSE"
    INCOME = "INCOME"
    TRANSFER = "TRANSFER"
    EXCHANGE = "EXCHANGE"


class EventClearErrorType(enum.Enum):
    ALREADY_CLEARED = "ALREADY_CLEARED"
    NO_ENTRIES = "NO_ENTRIES"
    NO_TRANSACTIONS = "NO_TRANSACTIONS"
    TRANSACTIONS_NOT_CLEARED = "TRANSACTIONS_NOT_CLEARED"
    TOTALS_MISMATCH = "TOTALS_MISMATCH"
    EMPTY_ENTRIES_DESCRIPTION = "EMPTY_ENTRIES_DESCRIPTION"
    INCONSISTENT_TIMESTAMPS = "INCONSISTENT_TIMESTAMPS"


class EventBase(SQLModel):
    type: EventType
    timestamp: datetime = Field(description=TIMESTAMP_DESCRIPTION)
    timezone: TimeZoneName = Field(description=TIMEZONE_DESCRIPTION)
    description: str | None = None
    cleared_at: datetime | None = None


class Event(EventBase, table=True):
    id: int | None = Field(primary_key=True, default=None)
    type: EventType = Field(sa_column=Column(sqlmodel.Enum(EventType), nullable=False))
    timestamp: datetime = Field(
        sa_column=Column(DateTime(timezone=True), nullable=False)
    )
    timezone: TimeZoneName = Field(sa_column=Column(SATimezone(), nullable=False))
    cleared_at: datetime | None = Field(
        default=None, sa_column=Column(DateTime(timezone=True), nullable=True)
    )
    # Auto calculated for Expense or Income
    # Manually logged for Transfer or Exchange
    transactions: list[Transaction] = Relationship(
        sa_relationship_kwargs={
            "secondary": "transaction_event_link",
            "order_by": "TransactionEventLink.index",
            "viewonly": True,
        },
    )
    entries: list[EventEntry] = Relationship(
        back_populates="event",
        cascade_delete=True,
        sa_relationship_kwargs={"order_by": "EventEntry.index"},
    )
    transaction_links: list[TransactionEventLink] = Relationship(
        back_populates="event",
        cascade_delete=True,
        sa_relationship_kwargs={"order_by": "TransactionEventLink.index"},
    )


class EventCreate(EventBase):
    pass


class EventRead(EventBase):
    id: int


class EventReadDetailed(EventRead):
    """Includes transactions, transaction links, and entries."""

    transactions: list[TransactionRead]
    transaction_links: list[TransactionEventLinkRead]
    entries: list[EventEntryRead]


class EventClear(SQLModel):
    cleared_at: datetime


class EventClearError(SQLModel):
    type: EventClearErrorType
    msg: str


class EventClearable(SQLModel):
    """Whether an event can be cleared, and every reason it cannot."""

    clearable: bool
    errors: list[EventClearError]


class EventClearConflict(SQLModel):
    """The 409 body. FastAPI's HTTPException always wraps its detail."""

    detail: list[EventClearError]


class EventUpdate(SQLModel):
    type: EventType | None = None
    timestamp: datetime | None = Field(default=None, description=TIMESTAMP_DESCRIPTION)
    timezone: TimeZoneName | None = Field(
        default=None, description=TIMEZONE_DESCRIPTION
    )
    description: str | None = None
