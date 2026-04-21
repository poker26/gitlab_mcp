"""FastMCP server wiring: register every tool from `gitlab_mcp.tools`."""
from __future__ import annotations

import logging

from fastmcp import FastMCP

from .tools import ALL_TOOLS

logger = logging.getLogger(__name__)


def build_mcp() -> FastMCP:
    """Build a FastMCP instance and register all tool functions."""
    mcp = FastMCP(
        name="gitlab-mcp",
        instructions=(
            "GitLab MCP server. Tools wrap python-gitlab and expose projects, "
            "repository content, issues, merge requests, CI pipelines, search, "
            "and users. Most tools take `project_id` which can be a numeric ID "
            "or 'group/subgroup/project' path. Issue and MR ids are the "
            "project-scoped `iid` shown in the UI (e.g. !42, #100)."
        ),
    )
    for fn in ALL_TOOLS:
        # FastMCP uses the function's name, signature, and docstring.
        mcp.tool(fn)
    logger.info("Registered %d tools with FastMCP", len(ALL_TOOLS))
    return mcp


mcp = build_mcp()
