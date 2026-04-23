"""Activity feed tools (GitLab /events endpoints).

One tool, three scopes: the authenticated user, a project, a group.
This is the highest-leverage endpoint for building "what happened
in this window" digests — it unifies pushes, MR open/merge, comments,
approvals, issue activity.
"""
from __future__ import annotations

from typing import Optional

from ..client import ToolError, get_gitlab_client, safe_call


def _event_summary(e) -> dict:
    """Normalize a GitLab event payload.

    GitLab returns heterogeneous event objects depending on target_type.
    We surface the fields that are consistent and useful for digests.
    """
    # python-gitlab's Event objects expose raw dict via .attributes; REST dicts work too.
    attrs = e if isinstance(e, dict) else (getattr(e, "attributes", None) or getattr(e, "_attrs", {}))
    author = attrs.get("author") or {}
    push_data = attrs.get("push_data") or {}
    note = attrs.get("note") or {}
    return {
        "id": attrs.get("id"),
        "project_id": attrs.get("project_id"),
        "created_at": attrs.get("created_at"),
        "action_name": attrs.get("action_name"),
        "target_type": attrs.get("target_type"),
        "target_iid": attrs.get("target_iid"),
        "target_title": attrs.get("target_title"),
        "author": author.get("username"),
        "push": {
            "ref": push_data.get("ref"),
            "commit_count": push_data.get("commit_count"),
            "commit_title": push_data.get("commit_title"),
            "action": push_data.get("action"),
        } if push_data else None,
        "note_body": note.get("body") if note else None,
    }


def list_events(
    scope: str = "user",
    scope_id: Optional[str] = None,
    action: Optional[str] = None,
    target_type: Optional[str] = None,
    after: Optional[str] = None,
    before: Optional[str] = None,
    sort: str = "desc",
    limit: int = 50,
) -> list[dict]:
    """List GitLab events — pushes, MR open/merge, issue activity, comments, approvals.

    Args:
        scope: 'user' (events for authenticated user), 'project', or 'group'.
        scope_id: project_id (numeric or 'group/project') when scope='project',
                  or group_id (numeric or 'group/subgroup') when scope='group'.
                  Ignored when scope='user'.
        action: filter by `action_name`. Common values: 'pushed', 'created',
                'updated', 'closed', 'reopened', 'commented', 'merged',
                'approved', 'accepted'.
        target_type: filter by kind: 'issue', 'milestone', 'merge_request',
                     'note', 'project', 'snippet', 'user'.
        after: ISO-8601 date (YYYY-MM-DD) — GitLab treats this as inclusive.
        before: ISO-8601 date (YYYY-MM-DD).
        sort: 'asc' or 'desc' by created_at. Default 'desc'.
        limit: cap on results (per_page, max 100).

    Returns list of normalized event dicts.

    Note: GitLab returns events visible to the authenticated user. For
    group/project scope the token must have at least Guest access.
    """
    if scope not in ("user", "project", "group"):
        raise ToolError("scope must be 'user', 'project', or 'group'")
    if scope in ("project", "group") and not scope_id:
        raise ToolError(f"scope='{scope}' requires scope_id")

    gl = get_gitlab_client()
    kwargs: dict = {
        "per_page": min(limit, 100),
        "get_all": False,
        "sort": sort,
    }
    if action:
        kwargs["action"] = action
    if target_type:
        kwargs["target_type"] = target_type
    if after:
        kwargs["after"] = after
    if before:
        kwargs["before"] = before

    if scope == "user":
        events = safe_call(gl.events.list, **kwargs)
    elif scope == "project":
        project = safe_call(gl.projects.get, scope_id, lazy=True)
        events = safe_call(project.events.list, **kwargs)
    else:  # group
        group = safe_call(gl.groups.get, scope_id, lazy=True)
        # python-gitlab exposes Group events via `events`, matching /groups/:id/events
        # Not all python-gitlab versions have it as a manager — fall back to raw HTTP.
        events_manager = getattr(group, "events", None)
        if events_manager is not None and hasattr(events_manager, "list"):
            events = safe_call(events_manager.list, **kwargs)
        else:
            # raw HTTP fallback
            path = f"/groups/{group.get_id()}/events"
            events = safe_call(gl.http_list, path, **kwargs)

    return [_event_summary(e) for e in events[:limit]]


TOOLS = [list_events]
