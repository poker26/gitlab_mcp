"""Project-level tools: listing, lookup, search."""
from __future__ import annotations

from typing import Optional

import gitlab as _gl
from ..client import get_gitlab_client, safe_call


def _project_summary(p) -> dict:
    return {
        "id": p.id,
        "path": getattr(p, "path_with_namespace", None),
        "name": p.name,
        "description": p.description,
        "web_url": p.web_url,
        "default_branch": getattr(p, "default_branch", None),
        "visibility": getattr(p, "visibility", None),
        "last_activity_at": getattr(p, "last_activity_at", None),
    }


def _project_full(p) -> dict:
    d = _project_summary(p)
    ns = getattr(p, "namespace", None) or {}
    d.update(
        {
            "created_at": getattr(p, "created_at", None),
            "ssh_url": getattr(p, "ssh_url_to_repo", None),
            "http_url": getattr(p, "http_url_to_repo", None),
            "namespace": ns.get("full_path") if isinstance(ns, dict) else None,
            "star_count": getattr(p, "star_count", None),
            "forks_count": getattr(p, "forks_count", None),
            "open_issues_count": getattr(p, "open_issues_count", None),
            "topics": getattr(p, "topics", None),
        }
    )
    return d


def list_projects(
    search: Optional[str] = None,
    owned: bool = False,
    membership: bool = True,
    limit: int = 20,
) -> list[dict]:
    """List GitLab projects accessible to the authenticated user.

    Args:
        search: Optional substring to filter by name.
        owned: If true, only projects owned by the user.
        membership: If true, only projects the user is a member of (default).
        limit: Max number of results (hard-capped at 100).
    """
    gl = get_gitlab_client()
    limit = max(1, min(limit, 100))
    projects = safe_call(
        gl.projects.list,
        search=search,
        owned=owned,
        membership=membership,
        per_page=limit,
        get_all=False,
    )
    return [_project_summary(p) for p in projects[:limit]]


def get_project(project_id: str) -> dict:
    """Get full details for a project by numeric ID or path ('group/subgroup/project')."""
    gl = get_gitlab_client()
    p = safe_call(gl.projects.get, project_id)
    return _project_full(p)


def search_projects(query: str, limit: int = 20) -> list[dict]:
    """Search projects across the whole GitLab instance by name/description."""
    gl = get_gitlab_client()
    limit = max(1, min(limit, 100))
    raw = safe_call(gl.search, _gl.const.SearchScope.PROJECTS, query)
    out = []
    for item in raw:
        out.append(
            {
                "id": item.get("id"),
                "path": item.get("path_with_namespace"),
                "name": item.get("name"),
                "description": item.get("description"),
                "web_url": item.get("web_url"),
            }
        )
        if len(out) >= limit:
            break
    return out


TOOLS = [list_projects, get_project, search_projects]
