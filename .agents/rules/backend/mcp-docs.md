---
paths:
  - "backend/kayman/logics/**/*.py"
  - "backend/kayman/routers/**/*.py"
  - "backend/kayman/schemas/**/*.py"
  - "backend/kayman/core/mcp/instructions.md"
---

# MCP-facing docs

- Route docstrings and `Field(description=...)` are the MCP tool and argument descriptions AI clients read. `core/mcp/instructions.md` is the cross-tool guidance.
- When a change alters what an endpoint accepts, rejects, or does (a validator, a precondition, a sign or unit, a state transition), update the matching docstring, field description, and instructions line in the same change.
- Each rule lives in one place: field meaning in the field description, a tool's preconditions and effects in its docstring, rules spanning several tools in `core/mcp/instructions.md`.
- Endpoints are hidden from MCP unless marked with `@mcp_tool.read_only` or `@mcp_tool.destructive`. Decide which applies when adding one.

Why: a stale description is worse than none, because clients trust it over trial and error.
