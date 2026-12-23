from pathlib import Path

import httpx2
from fastapi import FastAPI
from fastapi.routing import iter_route_contexts
from fastmcp import FastMCP
from fastmcp.server.dependencies import get_http_headers
from fastmcp.server.providers.openapi import MCPType, OpenAPITool
from fastmcp.utilities.lifespan import combine_lifespans
from fastmcp.utilities.openapi import HTTPRoute
from mcp_types import ToolAnnotations
from starlette.routing import Route

from kayman.core.config import settings
from kayman.core.mcp.tool import HINTS_ATTRIBUTE
from kayman.core.oauth import KaymanOAuthProvider

# Logging rules every MCP client loads into its system prompt.
INSTRUCTIONS = (Path(__file__).parent / "instructions.md").read_text(encoding="utf-8")


async def _forward_authorization(request: httpx2.Request) -> None:
    authorization = get_http_headers(include={"authorization"}).get("authorization")
    if authorization:
        request.headers["authorization"] = authorization


def _read_tool_hints(app: FastAPI) -> dict[tuple[str, str | None], ToolAnnotations]:
    """Map the method and path of each endpoint marked with mcp_tool to its hints."""
    return {
        (method, route.path): hints
        for route in iter_route_contexts(app.routes)
        if (hints := getattr(route.endpoint, HINTS_ATTRIBUTE, None))
        for method in route.methods or ()
    }


def mount_mcp(app: FastAPI) -> FastMCP:
    """Expose the API as MCP tools at /mcp behind an OAuth server issuing API tokens."""
    provider = KaymanOAuthProvider(base_url=settings.BASE_URL)
    app.state.oauth = provider
    tool_hints = _read_tool_hints(app)

    def select_marked(route: HTTPRoute, _: MCPType) -> MCPType:
        marked = (route.method, route.path) in tool_hints
        return MCPType.TOOL if marked else MCPType.EXCLUDE

    def annotate(route: HTTPRoute, component: object) -> None:
        if isinstance(component, OpenAPITool):
            component.annotations = tool_hints[route.method, route.path].model_copy(
                update={"title": route.summary}
            )

    mcp = FastMCP.from_fastapi(
        app=app,
        route_map_fn=select_marked,
        mcp_component_fn=annotate,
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
