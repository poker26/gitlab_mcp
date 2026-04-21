"""User and group tools."""
from __future__ import annotations

from typing import Optional

from ..client import get_gitlab_client, safe_call


def current_user() -> dict:
    """Return the authenticated user associated with the GitLab token."""
    gl = get_gitlab_client()
    u = gl.user
    if u is None:
        raise RuntimeError("GitLab client not authenticated")
    return {
        "id": u.id,
        "username": u.username,
        "name": u.name,
        "email": getattr(u, "email", None),
        "state": u.state,
        "web_url": u.web_url,
        "is_admin": getattr(u, "is_admin", False),
    }


def search_users(query: str, limit: int = 20) -> list[dict]:
    """Search GitLab users by username/name/email."""
    gl = get_gitlab_client()
    users = safe_call(gl.users.list, search=query, per_page=min(limit, 100), get_all=False)
    return [
        {
            "id": u.id,
            "username": u.username,
            "name": u.name,
            "state": u.state,
            "web_url": u.web_url,
        }
        for u in users[:limit]
    ]


def list_groups(search: Optional[str] = None, limit: int = 20) -> list[dict]:
    """List GitLab groups visible to the user."""
    gl = get_gitlab_client()
    kwargs: dict = {"per_page": min(limit, 100), "get_all": False}
    if search:
        kwargs["search"] = search
    groups = safe_call(gl.groups.list, **kwargs)
    return [
        {
            "id": g.id,
            "full_path": g.full_path,
            "name": g.name,
            "description": g.description,
            "web_url": g.web_url,
            "visibility": getattr(g, "visibility", None),
        }
        for g in groups[:limit]
    ]


TOOLS = [current_user, search_users, list_groups]
