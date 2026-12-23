from collections.abc import Sequence

from fastapi import APIRouter, Body, Depends
from fastapi.openapi.models import Example
from sqlmodel import Session

from kayman.auth import get_client
from kayman.core.db import get_session
from kayman.core.mcp import tool as mcp_tool
from kayman.crud.currency import create_currencies, read_currencies
from kayman.mock_data import load_records
from kayman.schemas.currency import (
    Currency,
    CurrencyBase,
    CurrencyCreate,
    CurrencyRead,
)

TAG_NAME = "Currency"
tag = {
    "name": TAG_NAME,
    "description": "Create and manage currencies",
}

currency_router = APIRouter(
    prefix="/currencies",
    tags=[TAG_NAME],
    dependencies=[Depends(get_client)],
    responses={404: {"description": "Not found"}},
)

EXAMPLES = {
    "create": {
        currency.name: Example(
            {"summary": currency.name, "value": currency.model_dump(mode="json")}
        )
        for currency in load_records("currencies", Currency)
    }
}


@currency_router.post("", name="Create Currency", response_model=CurrencyRead)
def create(
    *,
    session: Session = Depends(get_session),
    currency: CurrencyCreate = Body(openapi_examples=EXAMPLES["create"]),
) -> CurrencyBase:
    return create_currencies(session, [currency])[0]


@mcp_tool.read_only
@currency_router.get("", name="Read Currencies", response_model=list[CurrencyRead])
def reads(*, session: Session = Depends(get_session)) -> Sequence[CurrencyBase]:
    return read_currencies(session)
