from pathlib import Path

import httpx2
from fastapi import FastAPI
from fastmcp import FastMCP
from fastmcp.server.dependencies import get_http_headers
from fastmcp.server.providers.openapi import MCPType, RouteMap
from fastmcp.utilities.lifespan import combine_lifespans
from starlette.routing import Route

from kayman.core.config import settings
from kayman.core.oauth import KaymanOAuthProvider

# Logging rules every MCP client loads into its system prompt.
INSTRUCTIONS = (Path(__file__).parent / "mcp_instructions.md").read_text(
    encoding="utf-8"
)

# Plumbing, admin setup, and deletes stay with the UI and CLI.
EXCLUDED_ROUTES = [
    RouteMap(tags={"Root"}, mcp_type=MCPType.EXCLUDE),
    RouteMap(tags={"Authorization"}, mcp_type=MCPType.EXCLUDE),
    RouteMap(tags={"Taiwan E-Invoice"}, mcp_type=MCPType.EXCLUDE),
    RouteMap(methods=["DELETE"], mcp_type=MCPType.EXCLUDE),
    RouteMap(
        methods=["POST", "PATCH"],
        pattern=r"^/api/(accounts|currencies|categories)$",
        mcp_type=MCPType.EXCLUDE,
    ),
]


async def _forward_authorization(request: httpx2.Request) -> None:
    authorization = get_http_headers(include={"authorization"}).get("authorization")
    if authorization:
        request.headers["authorization"] = authorization


def mount_mcp(app: FastAPI) -> FastMCP:
    """Expose the API as MCP tools at /mcp behind an OAuth server issuing API tokens."""
    provider = KaymanOAuthProvider(base_url=settings.BASE_URL)
    app.state.oauth = provider
    mcp = FastMCP.from_fastapi(
        app=app,
        route_maps=EXCLUDED_ROUTES,
        httpx_client_kwargs={"event_hooks": {"request": [_forward_authorization]}},
        auth=provider,
        instructions=INSTRUCTIONS,
    )
    mcp_app = mcp.http_app(path="/mcp")
    app.router.lifespan_context = combine_lifespans(
        app.router.lifespan_context, mcp_app.lifespan
    )
    # Routes, not a Mount, so /mcp and the OAuth endpoints answer at the origin root.
    for route in mcp_app.routes:
        if isinstance(route, Route):
            app.router.routes.append(Route(route.path, mcp_app, methods=route.methods))
    return mcp
