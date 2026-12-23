from decimal import Decimal
from typing import TYPE_CHECKING

from sqlmodel import Field, Relationship, SQLModel, UniqueConstraint

from kayman.schemas.event import EventRead

if TYPE_CHECKING:
    from kayman.schemas.event import Event
    from kayman.schemas.transaction import Transaction

AMOUNT_DESCRIPTION = (
    "The share of the transaction's amount that this event claims, "
    "with the transaction's sign"
)


class TransactionEventLinkBase(SQLModel):
    transaction_id: int = Field(foreign_key="transaction.id", ondelete="CASCADE")
    event_id: int = Field(foreign_key="event.id", ondelete="CASCADE")
    amount: Decimal = Field(description=AMOUNT_DESCRIPTION)
    # Negatives are reserved for park_moving_indexes in crud/util.py
    index: int = Field(ge=0, description="Position among the legs of the same event")


class TransactionEventLink(TransactionEventLinkBase, table=True):
    __tablename__ = "transaction_event_link"
    __table_args__ = (
        UniqueConstraint(
            "transaction_id",
            "event_id",
            name="transaction_event_link_transaction_id_event_id_key",
        ),
        UniqueConstraint(
            "event_id", "index", name="transaction_event_link_event_id_index_key"
        ),
    )
    id: int | None = Field(primary_key=True, default=None)
    transaction: Transaction = Relationship(back_populates="event_links")
    event: Event = Relationship(back_populates="transaction_links")


class TransactionEventLinkCreate(TransactionEventLinkBase):
    pass


class TransactionEventLinkRead(TransactionEventLinkBase):
    id: int


class TransactionEventLinkEventRead(TransactionEventLinkRead):
    """A link as its transaction sees it, with the event it points to."""

    event: EventRead


# A link never moves between transactions or events: delete and recreate it
class TransactionEventLinkUpdate(SQLModel):
    id: int
    amount: Decimal | None = Field(default=None, description=AMOUNT_DESCRIPTION)
    index: int | None = Field(default=None, ge=0)
