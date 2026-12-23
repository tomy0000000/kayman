from collections.abc import Sequence
from datetime import datetime
from typing import Annotated, Literal, cast

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlmodel import Session

from kayman.auth import get_client
from kayman.core.db import get_session
from kayman.core.mcp import tool as mcp_tool
from kayman.crud.event import (
    create_events,
    read_events,
    update_events,
)
from kayman.logics.event import (
    delete_events_by_ids,
    event_has_transactions,
    validate_event_clearable,
    validate_events_editable,
)
from kayman.schemas.event import (
    EventBase,
    EventClear,
    EventClearable,
    EventClearConflict,
    EventCreate,
    EventRead,
    EventReadDetailed,
    EventUpdate,
)

TAG_NAME = "Event"
tag = {
    "name": TAG_NAME,
    "description": "Create and edit event records",
}

event_router = APIRouter(
    prefix="/events",
    tags=[TAG_NAME],
    dependencies=[Depends(get_client)],
    responses={404: {"description": "Not found"}},
)


@mcp_tool.destructive
@event_router.post("", name="Create Event", response_model=EventRead)
def create(*, session: Session = Depends(get_session), event: EventCreate) -> EventBase:
    """Create an event with no entries or transactions yet.

    Add its items with Create_Event_Entries, then attach each charge with
    Create_Transaction_Event_Links.
    """
    return create_events(session, [event])[0]


@mcp_tool.read_only
@event_router.get(
    "/clearable",
    name="Read Events Clearable",
    response_model=dict[int, EventClearable],
)
def clearable(
    *,
    session: Session = Depends(get_session),
    ids: Annotated[list[int], Query()],
) -> dict[int, EventClearable]:
    """Preview every error Clear_Event would report for each event. Changes nothing."""
    events = read_events(session, event_ids=ids)

    result: dict[int, EventClearable] = {}
    for event in events:
        errors = validate_event_clearable(event)
        result[cast(int, event.id)] = EventClearable(
            clearable=not errors, errors=errors
        )
    return result


@mcp_tool.read_only
@event_router.get("", name="Read Events", response_model=list[EventReadDetailed])
def reads(
    *,
    session: Session = Depends(get_session),
    event_ids: Annotated[list[int] | None, Query()] = None,
    category_id: int | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
    cleared_at: Literal["empty"] | None = None,
) -> Sequence[EventBase]:
    return read_events(
        session,
        event_ids=event_ids,
        category_id=category_id,
        start=start,
        end=end,
        cleared_at=cleared_at,
    )


@mcp_tool.destructive
@event_router.patch(
    "/{event_id}",
    name="Update Event",
    response_model=EventRead,
    responses={409: {"description": "Event is cleared"}},
)
def update(
    *, session: Session = Depends(get_session), event_id: int, event: EventUpdate
) -> EventBase:
    try:
        validate_events_editable(session, [event_id])
    except ValueError as err:
        raise HTTPException(status_code=409, detail=err.args[0]) from err
    try:
        return update_events(session, [event_id], [event])[0]
    except ValueError as err:
        raise HTTPException(status_code=404, detail=err.args[0]) from err


@mcp_tool.destructive
@event_router.patch(
    "/{event_id}/cleared",
    name="Clear Event",
    response_model=EventRead,
    responses={
        409: {"model": EventClearConflict, "description": "Event is not clearable"}
    },
)
def clear(
    *, session: Session = Depends(get_session), event_id: int, data: EventClear
) -> EventBase:
    """Mark an event as reconciled, which locks it and its entries against edits.

    Fails with every unmet condition: EXPENSE and INCOME events have entries,
    TRANSFER and EXCHANGE events have transactions, required entry descriptions
    are filled, entry totals match the link amounts, no transaction is earlier
    than the event, and every transaction is cleared. Totals compare with the
    link sign flipped for EXPENSE (a -6.10 charge matches entries totaling
    6.10), and are skipped when the event spans more than one currency.
    """
    # Lock the row here rather than letting update_events do it, so validation
    # and the write see the same state.
    events = read_events(session, event_ids=[event_id], for_update=True)
    if not events:
        raise HTTPException(status_code=404, detail="Event not found")

    errors = validate_event_clearable(events[0])
    if errors:
        raise HTTPException(
            status_code=409,
            detail=[error.model_dump(mode="json") for error in errors],
        )

    return update_events(session, [event_id], [data])[0]


@event_router.delete(
    "/{id}",
    name="Delete Event",
    responses={409: {"description": "Event has transactions"}},
)
def delete(*, session: Session = Depends(get_session), id: int) -> None:
    # Event must not have transactions attached in between, so they cannot be orphaned.
    if event_has_transactions(session, id, for_update=True):
        raise HTTPException(status_code=409, detail="Event has transactions")

    try:
        delete_events_by_ids(session, [id])
    except ValueError as err:
        raise HTTPException(status_code=404, detail=err.args[0]) from err
