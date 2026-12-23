"""Decorators that opt an endpoint into MCP. Unmarked endpoints are not exposed.

Place one above the route decorator:

    @mcp_tool.read_only
    @account_router.get("", name="Read Accounts")
    def reads(...): ...
"""

from collections.abc import Callable
from typing import Any

from mcp_types import ToolAnnotations

HINTS_ATTRIBUTE = "__mcp_hints__"


def read_only[F: Callable[..., Any]](endpoint: F) -> F:
    """Expose an endpoint that only reads data."""
    hints = ToolAnnotations(read_only_hint=True, destructive_hint=False)
    setattr(endpoint, HINTS_ATTRIBUTE, hints)
    return endpoint


def destructive[F: Callable[..., Any]](endpoint: F) -> F:
    """Expose an endpoint that creates, changes, or deletes data."""
    hints = ToolAnnotations(read_only_hint=False, destructive_hint=True)
    setattr(endpoint, HINTS_ATTRIBUTE, hints)
    return endpoint
