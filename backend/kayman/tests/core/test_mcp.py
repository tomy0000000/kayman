import asyncio
import json
from typing import Any

import httpx2
import pytest
from fastapi.testclient import TestClient
from fastmcp import Client
from fastmcp.client.transports import StreamableHttpTransport
from sqlmodel import Session

import kayman.util
from kayman.auth import create_access_token, get_client
from kayman.core.db import get_session
from kayman.core.mcp.server import INSTRUCTIONS
from kayman.main import app, mcp
from kayman.schemas import Currency
from kayman.schemas.clients import Client as ApiClient


def test_serves_logging_rules_as_instructions() -> None:
    async def instructions() -> str | None:
        async with Client(mcp) as client:
            return client.instructions

    assert asyncio.run(instructions()) == INSTRUCTIONS


def test_tool_input_schema_carries_field_descriptions() -> None:
    async def input_schema() -> str:
        async with Client(mcp) as client:
            tools = {tool.name: tool for tool in await client.list_tools()}
            return json.dumps(tools["Create_Event_Entries"].input_schema)

    assert "Per-unit price" in asyncio.run(input_schema())


def test_tool_description_comes_from_route_docstring() -> None:
    async def description() -> str | None:
        async with Client(mcp) as client:
            tools = {tool.name: tool for tool in await client.list_tools()}
            return tools["Clear_Transactions"].description

    assert "Mark transactions as reconciled" in (asyncio.run(description()) or "")


def test_exposes_only_marked_endpoints_with_their_hints() -> None:
    async def hints() -> dict[str, tuple[bool | None, bool | None]]:
        async with Client(mcp) as client:
            return {
                tool.name: (
                    tool.annotations.read_only_hint,
                    tool.annotations.destructive_hint,
                )
                for tool in await client.list_tools()
            }

    read_only = {
        "Read_Account_Transactions_With_Running_Balance",
        "Read_Accounts",
        "Read_Categories",
        "Read_Category",
        "Read_Category_Tree",
        "Read_Currencies",
        "Read_Events",
        "Read_Events_Clearable",
        "Read_Statements",
        "Read_Transaction_Tags",
        "Read_Transactions",
        "Read_Transactions_Clearable",
    }
    destructive = {
        "Bill_Transactions",
        "Clear_Event",
        "Clear_Transactions",
        "Create_Event",
        "Create_Event_Entries",
        "Create_Statement",
        "Create_Transaction",
        "Create_Transaction_Event_Links",
        "Create_Transaction_Tag",
        "Post_Transactions",
        "Update_Event",
        "Update_Event_Entries",
        "Update_Transaction_Event_Links",
        "Update_Transaction_Tag",
        "Update_Transactions",
    }
    assert asyncio.run(hints()) == {
        **dict.fromkeys(read_only, (True, False)),
        **dict.fromkeys(destructive, (False, True)),
    }


def test_tool_title_comes_from_route_name() -> None:
    async def title() -> str | None:
        async with Client(mcp) as client:
            tools = {tool.name: tool for tool in await client.list_tools()}
            return tools["Read_Accounts"].annotations.title

    assert asyncio.run(title()) == "Read Accounts"


def test_endpoint_rejects_requests_without_a_token() -> None:
    response = TestClient(app).post("/mcp", json={"jsonrpc": "2.0", "id": 1})

    assert response.status_code == 401
    assert response.headers["www-authenticate"].startswith("Bearer")


def test_accepts_api_tokens() -> None:
    token = create_access_token({"sub": "mcp"})

    assert asyncio.run(mcp.auth.verify_token(token)) is not None
    assert asyncio.run(mcp.auth.verify_token(token + "x")) is None


def test_tool_call_reaches_the_api(session: Session, currency: Currency) -> None:
    app.dependency_overrides[get_session] = lambda: session
    app.dependency_overrides[get_client] = lambda: ApiClient(name="test", password="")

    async def call() -> list[dict[str, str]]:
        async with Client(mcp) as client:
            result = await client.call_tool("Read_Currencies", {})
            return result.structured_content["result"]

    try:
        rows = asyncio.run(call())
    finally:
        app.dependency_overrides.clear()

    assert [row["code"] for row in rows] == [currency.code]


def test_http_session_forwards_the_bearer_to_the_api(
    monkeypatch: pytest.MonkeyPatch, session: Session, currency: Currency
) -> None:
    monkeypatch.setattr(kayman.util, "alembic_upgrade", lambda: None)
    app.dependency_overrides[get_session] = lambda: session

    def asgi_client(**kwargs: Any) -> httpx2.AsyncClient:
        return httpx2.AsyncClient(
            transport=httpx2.ASGITransport(app=app), base_url="http://test", **kwargs
        )

    async def call() -> list[dict[str, str]]:
        async with app.router.lifespan_context(app):
            app.state.clients = {"mcp": ApiClient(name="mcp", password="")}
            token = create_access_token({"sub": "mcp"})
            transport = StreamableHttpTransport(
                "http://test/mcp",
                headers={"Authorization": f"Bearer {token}"},
                httpx_client_factory=asgi_client,
            )
            async with Client(transport) as client:
                result = await client.call_tool("Read_Currencies", {})
                return result.structured_content["result"]

    try:
        rows = asyncio.run(call())
    finally:
        app.dependency_overrides.clear()
        del app.state.clients

    assert [row["code"] for row in rows] == [currency.code]
