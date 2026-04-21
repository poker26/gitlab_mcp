"""Search tools: global and project-scoped search across GitLab."""
from __future__ import annotations

from typing import Literal

from ..client import get_gitlab_client, safe_call

GlobalScope = Literal[
    "projects",
    "issues",
    "merge_requests",
    "milestones",
    "snippet_titles",
    "users",
]
ProjectScope = Literal[
    "blobs",
    "commits",
    "issues",
    "merge_requests",
    "milestones",
    "notes",
    "wiki_blobs",
    "users",
]


def search_global(scope: GlobalScope, query: str, limit: int = 20) -> list[dict]:
    """Search across the whole GitLab instance.

    Args:
        scope: What to search in (projects, issues, merge_requests, ...).
        query: Free-text search.
        limit: Max results.
    """
    gl = get_gitlab_client()
    results = safe_call(gl.search, scope, query)
    out: list[dict] = []
    for item in results:
        out.append(dict(item) if isinstance(item, dict) else item)
        if len(out) >= limit:
            break
    return out


def search_in_project(
    project_id: str, scope: ProjectScope, query: str, ref: str | None = None, limit: int = 20
) -> list[dict]:
    """Search inside a project. Use scope='blobs' to grep code.

    Args:
        project_id: Numeric ID or 'group/project' path.
        scope: What to search in (blobs, commits, issues, ...).
        query: Free-text search.
        ref: Branch/tag/SHA (applies to blobs/wiki_blobs).
        limit: Max results.
    """
    gl = get_gitlab_client()
    project = safe_call(gl.projects.get, project_id, lazy=True)
    kwargs: dict = {}
    if ref and scope in {"blobs", "wiki_blobs"}:
        kwargs["ref"] = ref
    results = safe_call(project.search, scope, query, **kwargs)
    out: list[dict] = []
    for item in results:
        out.append(dict(item) if isinstance(item, dict) else item)
        if len(out) >= limit:
            break
    return out


TOOLS = [search_global, search_in_project]
