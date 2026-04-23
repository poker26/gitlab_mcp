"""Merge request tools: list, get, diff, create, approve, merge, comment.

Iteration 6 additions:
- Date filters (updated_after/before, created_after/before) in list_merge_requests.
- order_by / sort parameters in list_merge_requests.
- Group-level list_group_merge_requests.
- include_jira_keys flag in get_merge_request.
- get_mr_approvals.
"""
from __future__ import annotations

from typing import Optional

from ..client import extract_jira_keys, get_gitlab_client, safe_call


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


def _apply_mr_list_kwargs(
    kwargs: dict,
    *,
    state: str,
    target_branch: Optional[str],
    source_branch: Optional[str],
    author_username: Optional[str],
    assignee_username: Optional[str],
    labels: Optional[str],
    search: Optional[str],
    updated_after: Optional[str],
    updated_before: Optional[str],
    created_after: Optional[str],
    created_before: Optional[str],
    order_by: Optional[str],
    sort: Optional[str],
) -> None:
    """Populate python-gitlab list kwargs with optional filters.

    GitLab REST accepts these exact parameter names — we pass them through.
    """
    kwargs["state"] = state
    for name, val in [
        ("target_branch", target_branch),
        ("source_branch", source_branch),
        ("author_username", author_username),
        ("assignee_username", assignee_username),
        ("labels", labels),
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


def list_merge_requests(
    project_id: str,
    state: str = "opened",
    target_branch: Optional[str] = None,
    source_branch: Optional[str] = None,
    author_username: Optional[str] = None,
    assignee_username: Optional[str] = None,
    labels: Optional[str] = None,
    search: Optional[str] = None,
    updated_after: Optional[str] = None,
    updated_before: Optional[str] = None,
    created_after: Optional[str] = None,
    created_before: Optional[str] = None,
    order_by: Optional[str] = None,
    sort: Optional[str] = None,
    limit: int = 20,
) -> list[dict]:
    """List merge requests in a project.

    Args:
        state: 'opened', 'closed', 'merged', or 'all'.
        updated_after, updated_before: ISO-8601 timestamps to bound
            the `updated_at` window (inclusive-ish, server side).
        created_after, created_before: same for `created_at`.
        order_by: 'created_at' or 'updated_at' (GitLab default = 'created_at').
        sort: 'asc' or 'desc' (GitLab default = 'desc').
        limit: hard cap on results, also controls per_page.
    """
    gl = get_gitlab_client()
    project = safe_call(gl.projects.get, project_id, lazy=True)
    kwargs: dict = {"per_page": min(limit, 100), "get_all": False}
    _apply_mr_list_kwargs(
        kwargs,
        state=state,
        target_branch=target_branch,
        source_branch=source_branch,
        author_username=author_username,
        assignee_username=assignee_username,
        labels=labels,
        search=search,
        updated_after=updated_after,
        updated_before=updated_before,
        created_after=created_after,
        created_before=created_before,
        order_by=order_by,
        sort=sort,
    )
    mrs = safe_call(project.mergerequests.list, **kwargs)
    return [_mr_summary(m) for m in mrs[:limit]]


def list_group_merge_requests(
    group_id: str,
    state: str = "opened",
    target_branch: Optional[str] = None,
    source_branch: Optional[str] = None,
    author_username: Optional[str] = None,
    assignee_username: Optional[str] = None,
    labels: Optional[str] = None,
    search: Optional[str] = None,
    updated_after: Optional[str] = None,
    updated_before: Optional[str] = None,
    created_after: Optional[str] = None,
    created_before: Optional[str] = None,
    order_by: Optional[str] = None,
    sort: Optional[str] = None,
    limit: int = 20,
) -> list[dict]:
    """List merge requests across an entire group (including subgroups).

    This wraps GitLab's `/groups/:id/merge_requests` — it's the preferred way
    to build cross-project digests instead of iterating projects one by one.

    Args:
        group_id: numeric ID or 'group/subgroup' path.
        All other args mirror `list_merge_requests`.

    Token must have at least Reporter access to the group to see MRs across
    all its projects.
    """
    gl = get_gitlab_client()
    group = safe_call(gl.groups.get, group_id, lazy=True)
    kwargs: dict = {"per_page": min(limit, 100), "get_all": False}
    _apply_mr_list_kwargs(
        kwargs,
        state=state,
        target_branch=target_branch,
        source_branch=source_branch,
        author_username=author_username,
        assignee_username=assignee_username,
        labels=labels,
        search=search,
        updated_after=updated_after,
        updated_before=updated_before,
        created_after=created_after,
        created_before=created_before,
        order_by=order_by,
        sort=sort,
    )
    mrs = safe_call(group.mergerequests.list, **kwargs)
    return [_mr_summary(m) for m in mrs[:limit]]


def get_merge_request(
    project_id: str,
    mr_iid: int,
    include_jira_keys: bool = True,
) -> dict:
    """Get full details for a merge request by its IID.

    Args:
        include_jira_keys: if True (default), scan title/description/source_branch
            for Jira-style issue keys (e.g. 'PP-240') and return them as
            `linked_jira_keys`. Set to False to skip this extraction.
    """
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
    if include_jira_keys:
        d["linked_jira_keys"] = extract_jira_keys(
            m.title,
            m.description,
            getattr(m, "source_branch", None),
        )
    return d


def get_mr_approvals(project_id: str, mr_iid: int) -> dict:
    """Return approval state for a merge request.

    Tells you who has approved, how many approvals are still required,
    and whether the MR is currently considered approved.
    """
    gl = get_gitlab_client()
    project = safe_call(gl.projects.get, project_id, lazy=True)
    m = safe_call(project.mergerequests.get, mr_iid, lazy=True)
    data = safe_call(m.approvals.get)
    # python-gitlab returns a ProjectMergeRequestApproval object; get attrs dict.
    attrs = getattr(data, "attributes", None) or getattr(data, "_attrs", {}) or {}
    if not attrs and isinstance(data, dict):
        attrs = data
    approved_by = [
        (a.get("user") or {}).get("username")
        for a in (attrs.get("approved_by") or [])
    ]
    return {
        "iid": mr_iid,
        "approved": bool(attrs.get("approved")),
        "approvals_required": attrs.get("approvals_required"),
        "approvals_left": attrs.get("approvals_left"),
        "approved_by": [u for u in approved_by if u],
        "suggested_approvers": [
            (u or {}).get("username")
            for u in (attrs.get("suggested_approvers") or [])
        ],
    }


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
    state_event: Optional[str] = None,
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
    list_group_merge_requests,
    get_merge_request,
    get_mr_changes,
    get_mr_approvals,
    create_merge_request,
    update_merge_request,
    approve_merge_request,
    merge_merge_request,
    add_mr_comment,
    list_mr_comments,
]
