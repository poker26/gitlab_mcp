"""Merge request tools: list, get, diff, create, approve, merge, comment."""
from __future__ import annotations

from typing import Optional

from ..client import get_gitlab_client, safe_call


def _mr_summary(m) -> dict:
    return {
        "iid": m.iid,
        "project_id": m.project_id,
        "title": m.title,
        "state": m.state,
        "merge_status": getattr(m, "merge_status", None),
        "source_branch": m.source_branch,
        "target_branch": m.target_branch,
        "author": (m.author or {}).get("username"),
        "assignees": [a.get("username") for a in (getattr(m, "assignees", []) or [])],
        "reviewers": [r.get("username") for r in (getattr(m, "reviewers", []) or [])],
        "labels": list(getattr(m, "labels", []) or []),
        "draft": getattr(m, "draft", getattr(m, "work_in_progress", False)),
        "created_at": m.created_at,
        "updated_at": m.updated_at,
        "web_url": m.web_url,
    }


def list_merge_requests(
    project_id: str,
    state: str = "opened",
    target_branch: Optional[str] = None,
    source_branch: Optional[str] = None,
    author_username: Optional[str] = None,
    assignee_username: Optional[str] = None,
    labels: Optional[str] = None,
    search: Optional[str] = None,
    limit: int = 20,
) -> list[dict]:
    """List merge requests in a project.

    Args:
        state: 'opened', 'closed', 'merged', or 'all'.
    """
    gl = get_gitlab_client()
    project = safe_call(gl.projects.get, project_id, lazy=True)
    kwargs: dict = {"state": state, "per_page": min(limit, 100), "get_all": False}
    for name, val in [
        ("target_branch", target_branch),
        ("source_branch", source_branch),
        ("author_username", author_username),
        ("assignee_username", assignee_username),
        ("labels", labels),
        ("search", search),
    ]:
        if val:
            kwargs[name] = val
    mrs = safe_call(project.mergerequests.list, **kwargs)
    return [_mr_summary(m) for m in mrs[:limit]]


def get_merge_request(project_id: str, mr_iid: int) -> dict:
    """Get full details for a merge request by its IID."""
    gl = get_gitlab_client()
    project = safe_call(gl.projects.get, project_id, lazy=True)
    m = safe_call(project.mergerequests.get, mr_iid)
    d = _mr_summary(m)
    d["description"] = m.description
    d["has_conflicts"] = getattr(m, "has_conflicts", None)
    d["diff_refs"] = getattr(m, "diff_refs", None)
    d["changes_count"] = getattr(m, "changes_count", None)
    d["user_notes_count"] = getattr(m, "user_notes_count", None)
    d["milestone"] = (m.milestone or {}).get("title") if m.milestone else None
    d["sha"] = getattr(m, "sha", None)
    return d


def get_mr_changes(project_id: str, mr_iid: int) -> dict:
    """Return the list of file diffs for a merge request."""
    gl = get_gitlab_client()
    project = safe_call(gl.projects.get, project_id, lazy=True)
    m = safe_call(project.mergerequests.get, mr_iid)
    changes = safe_call(m.changes)
    return {
        "iid": m.iid,
        "title": m.title,
        "sha": changes.get("sha"),
        "diff_refs": changes.get("diff_refs"),
        "changes_count": changes.get("changes_count"),
        "changes": changes.get("changes", []),
    }


def create_merge_request(
    project_id: str,
    source_branch: str,
    target_branch: str,
    title: str,
    description: str = "",
    remove_source_branch: bool = False,
    squash: bool = False,
    labels: Optional[list[str]] = None,
    assignee_ids: Optional[list[int]] = None,
    reviewer_ids: Optional[list[int]] = None,
) -> dict:
    """Create a new merge request from source_branch into target_branch."""
    gl = get_gitlab_client()
    project = safe_call(gl.projects.get, project_id, lazy=True)
    payload: dict = {
        "source_branch": source_branch,
        "target_branch": target_branch,
        "title": title,
        "description": description,
        "remove_source_branch": remove_source_branch,
        "squash": squash,
    }
    if labels:
        payload["labels"] = ",".join(labels)
    if assignee_ids:
        payload["assignee_ids"] = assignee_ids
    if reviewer_ids:
        payload["reviewer_ids"] = reviewer_ids
    m = safe_call(project.mergerequests.create, payload)
    return _mr_summary(m)


def update_merge_request(
    project_id: str,
    mr_iid: int,
    title: Optional[str] = None,
    description: Optional[str] = None,
    labels: Optional[list[str]] = None,
    assignee_ids: Optional[list[int]] = None,
    reviewer_ids: Optional[list[int]] = None,
    state_event: Optional[str] = None,  # 'close' or 'reopen'
) -> dict:
    """Update an existing merge request."""
    gl = get_gitlab_client()
    project = safe_call(gl.projects.get, project_id, lazy=True)
    m = safe_call(project.mergerequests.get, mr_iid)
    if title is not None:
        m.title = title
    if description is not None:
        m.description = description
    if labels is not None:
        m.labels = labels
    if assignee_ids is not None:
        m.assignee_ids = assignee_ids
    if reviewer_ids is not None:
        m.reviewer_ids = reviewer_ids
    if state_event:
        m.state_event = state_event
    safe_call(m.save)
    return _mr_summary(m)


def approve_merge_request(project_id: str, mr_iid: int) -> dict:
    """Approve a merge request as the authenticated user."""
    gl = get_gitlab_client()
    project = safe_call(gl.projects.get, project_id, lazy=True)
    m = safe_call(project.mergerequests.get, mr_iid)
    result = safe_call(m.approve)
    return {
        "iid": m.iid,
        "approved_by": [a.get("user", {}).get("username") for a in result.get("approved_by", [])],
        "approvals_required": result.get("approvals_required"),
        "approvals_left": result.get("approvals_left"),
    }


def merge_merge_request(
    project_id: str,
    mr_iid: int,
    merge_commit_message: Optional[str] = None,
    squash: Optional[bool] = None,
    squash_commit_message: Optional[str] = None,
    should_remove_source_branch: Optional[bool] = None,
) -> dict:
    """Merge an approved MR."""
    gl = get_gitlab_client()
    project = safe_call(gl.projects.get, project_id, lazy=True)
    m = safe_call(project.mergerequests.get, mr_iid)
    kwargs: dict = {}
    if merge_commit_message is not None:
        kwargs["merge_commit_message"] = merge_commit_message
    if squash is not None:
        kwargs["squash"] = squash
    if squash_commit_message is not None:
        kwargs["squash_commit_message"] = squash_commit_message
    if should_remove_source_branch is not None:
        kwargs["should_remove_source_branch"] = should_remove_source_branch
    safe_call(m.merge, **kwargs)
    # Refresh
    m = safe_call(project.mergerequests.get, mr_iid)
    return _mr_summary(m)


def add_mr_comment(project_id: str, mr_iid: int, body: str) -> dict:
    """Post a comment (note) on a merge request."""
    gl = get_gitlab_client()
    project = safe_call(gl.projects.get, project_id, lazy=True)
    m = safe_call(project.mergerequests.get, mr_iid)
    note = safe_call(m.notes.create, {"body": body})
    return {
        "id": note.id,
        "body": note.body,
        "author": (note.author or {}).get("username"),
        "created_at": note.created_at,
    }


def list_mr_comments(project_id: str, mr_iid: int, limit: int = 50) -> list[dict]:
    """List comments on a merge request, oldest first."""
    gl = get_gitlab_client()
    project = safe_call(gl.projects.get, project_id, lazy=True)
    m = safe_call(project.mergerequests.get, mr_iid)
    notes = safe_call(m.notes.list, per_page=min(limit, 100), get_all=False, sort="asc")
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


TOOLS = [
    list_merge_requests,
    get_merge_request,
    get_mr_changes,
    create_merge_request,
    update_merge_request,
    approve_merge_request,
    merge_merge_request,
    add_mr_comment,
    list_mr_comments,
]
