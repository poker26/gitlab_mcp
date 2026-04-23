"""Issue tools: list, get, create, update, close, comment."""
from __future__ import annotations

from typing import Optional

from ..client import get_gitlab_client, safe_call


def _issue_summary(i) -> dict:
    return {
        "iid": i.iid,
        "project_id": i.project_id,
        "title": i.title,
        "state": i.state,
        "author": (i.author or {}).get("username"),
        "assignees": [a.get("username") for a in (getattr(i, "assignees", []) or [])],
        "labels": list(getattr(i, "labels", []) or []),
        "created_at": i.created_at,
        "updated_at": i.updated_at,
        "web_url": i.web_url,
    }


def list_issues(
    project_id: str,
    state: str = "opened",
    labels: Optional[str] = None,
    author_username: Optional[str] = None,
    assignee_username: Optional[str] = None,
    search: Optional[str] = None,
    limit: int = 20,
) -> list[dict]:
    """List issues in a project.

    Args:
        state: 'opened', 'closed', or 'all'.
        labels: Comma-separated labels, e.g. 'bug,priority::high'.
        author_username, assignee_username: Filter by user.
        search: Full-text search in title/description.
        limit: Max results.
    """
    gl = get_gitlab_client()
    project = safe_call(gl.projects.get, project_id, lazy=True)
    kwargs: dict = {"state": state, "per_page": min(limit, 100), "get_all": False}
    if labels:
        kwargs["labels"] = labels
    if author_username:
        kwargs["author_username"] = author_username
    if assignee_username:
        kwargs["assignee_username"] = assignee_username
    if search:
        kwargs["search"] = search
    issues = safe_call(project.issues.list, **kwargs)
    return [_issue_summary(i) for i in issues[:limit]]


def get_issue(project_id: str, issue_iid: int) -> dict:
    """Get full details for a single issue by its IID (project-scoped id shown in UI)."""
    gl = get_gitlab_client()
    project = safe_call(gl.projects.get, project_id, lazy=True)
    i = safe_call(project.issues.get, issue_iid)
    d = _issue_summary(i)
    d["description"] = i.description
    d["milestone"] = (i.milestone or {}).get("title") if i.milestone else None
    d["closed_at"] = getattr(i, "closed_at", None)
    return d


def create_issue(
    project_id: str,
    title: str,
    description: str = "",
    labels: Optional[list[str]] = None,
    assignee_ids: Optional[list[int]] = None,
    due_date: Optional[str] = None,
) -> dict:
    """Create a new issue. `due_date` is YYYY-MM-DD."""
    gl = get_gitlab_client()
    project = safe_call(gl.projects.get, project_id, lazy=True)
    payload: dict = {"title": title, "description": description}
    if labels:
        payload["labels"] = ",".join(labels)
    if assignee_ids:
        payload["assignee_ids"] = assignee_ids
    if due_date:
        payload["due_date"] = due_date
    i = safe_call(project.issues.create, payload)
    return _issue_summary(i)


def update_issue(
    project_id: str,
    issue_iid: int,
    title: Optional[str] = None,
    description: Optional[str] = None,
    labels: Optional[list[str]] = None,
    assignee_ids: Optional[list[int]] = None,
    state_event: Optional[str] = None,  # 'close' or 'reopen'
) -> dict:
    """Update an existing issue. Pass only fields you want to change."""
    gl = get_gitlab_client()
    project = safe_call(gl.projects.get, project_id, lazy=True)
    i = safe_call(project.issues.get, issue_iid)
    if title is not None:
        i.title = title
    if description is not None:
        i.description = description
    if labels is not None:
        i.labels = labels
    if assignee_ids is not None:
        i.assignee_ids = assignee_ids
    if state_event:
        i.state_event = state_event
    safe_call(i.save)
    return _issue_summary(i)


def close_issue(project_id: str, issue_iid: int) -> dict:
    """Close an issue (shortcut for update_issue with state_event='close')."""
    return update_issue(project_id, issue_iid, state_event="close")


def add_issue_comment(project_id: str, issue_iid: int, body: str) -> dict:
    """Post a comment (note) on an issue."""
    gl = get_gitlab_client()
    project = safe_call(gl.projects.get, project_id, lazy=True)
    i = safe_call(project.issues.get, issue_iid)
    note = safe_call(i.notes.create, {"body": body})
    return {
        "id": note.id,
        "body": note.body,
        "author": (note.author or {}).get("username"),
        "created_at": note.created_at,
    }


def list_issue_comments(project_id: str, issue_iid: int, limit: int = 50) -> list[dict]:
    """List comments on an issue, oldest first."""
    gl = get_gitlab_client()
    project = safe_call(gl.projects.get, project_id, lazy=True)
    i = safe_call(project.issues.get, issue_iid)
    notes = safe_call(i.notes.list, per_page=min(limit, 100), get_all=False, sort="asc")
    return [
        {
            "id": n.id,
            "body": n.body,
            "author": (n.author or {}).get("username"),
            "created_at": n.created_at,
            "system": getattr(n, "system", False),
        }
        for n in notes[:limit]
    ]



def list_group_issues(
    group_id: str,
    state: str = "opened",
    labels: Optional[str] = None,
    author_username: Optional[str] = None,
    assignee_username: Optional[str] = None,
    search: Optional[str] = None,
    updated_after: Optional[str] = None,
    updated_before: Optional[str] = None,
    created_after: Optional[str] = None,
    created_before: Optional[str] = None,
    order_by: Optional[str] = None,
    sort: Optional[str] = None,
    limit: int = 20,
) -> list[dict]:
    """List issues across an entire group (including subgroups).

    Wraps GitLab's /groups/:id/issues. Useful for digests that care about
    "open issues in our domain" without iterating projects.
    """
    gl = get_gitlab_client()
    group = safe_call(gl.groups.get, group_id, lazy=True)
    kwargs: dict = {"state": state, "per_page": min(limit, 100), "get_all": False}
    for name, val in [
        ("labels", labels),
        ("author_username", author_username),
        ("assignee_username", assignee_username),
        ("search", search),
        ("updated_after", updated_after),
        ("updated_before", updated_before),
        ("created_after", created_after),
        ("created_before", created_before),
        ("order_by", order_by),
        ("sort", sort),
    ]:
        if val:
            kwargs[name] = val
    issues = safe_call(group.issues.list, **kwargs)
    return [_issue_summary(i) for i in issues[:limit]]


TOOLS = [
    list_issues,
    list_group_issues,
    get_issue,
    create_issue,
    update_issue,
    close_issue,
    add_issue_comment,
    list_issue_comments,
]
