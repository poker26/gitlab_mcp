"""Repository-level tools: tree, file contents, branches, commits, diffs."""
from __future__ import annotations

import base64
from typing import Optional

from ..client import get_gitlab_client, safe_call


def list_repository_tree(
    project_id: str,
    path: str = "",
    ref: Optional[str] = None,
    recursive: bool = False,
    limit: int = 100,
) -> list[dict]:
    """List files and directories in a project repository.

    Args:
        project_id: Numeric ID or 'group/project' path.
        path: Subdirectory inside the repo (empty = root).
        ref: Branch, tag, or commit SHA. Defaults to the project's default branch.
        recursive: If true, return the full tree below `path`.
        limit: Max entries to return.
    """
    gl = get_gitlab_client()
    project = safe_call(gl.projects.get, project_id, lazy=True)
    entries = safe_call(
        project.repository_tree,
        path=path,
        ref=ref,
        recursive=recursive,
        per_page=min(limit, 100),
        get_all=recursive,
    )
    return [
        {"id": e.get("id"), "name": e.get("name"), "path": e.get("path"), "type": e.get("type")}
        for e in entries[:limit]
    ]


def get_file_content(
    project_id: str,
    file_path: str,
    ref: Optional[str] = None,
    max_bytes: int = 200_000,
) -> dict:
    """Return the decoded content of a file from the repository.

    Args:
        project_id: Numeric ID or 'group/project' path.
        file_path: Path to the file inside the repo, e.g. 'src/main.py'.
        ref: Branch, tag, or SHA. Defaults to the project's default branch.
        max_bytes: Truncate content above this size to keep responses small.
    """
    gl = get_gitlab_client()
    project = safe_call(gl.projects.get, project_id, lazy=True)
    ref = ref or safe_call(gl.projects.get, project_id).default_branch
    f = safe_call(project.files.get, file_path=file_path, ref=ref)
    raw = base64.b64decode(f.content)
    truncated = len(raw) > max_bytes
    text = raw[:max_bytes].decode("utf-8", errors="replace")
    return {
        "file_path": f.file_path,
        "ref": ref,
        "size": f.size,
        "encoding": "utf-8",
        "truncated": truncated,
        "content": text,
        "blob_id": f.blob_id,
        "last_commit_id": getattr(f, "last_commit_id", None),
    }


def list_branches(project_id: str, search: Optional[str] = None, limit: int = 50) -> list[dict]:
    """List branches in a project. `search` filters by branch name substring."""
    gl = get_gitlab_client()
    project = safe_call(gl.projects.get, project_id, lazy=True)
    kwargs: dict = {"per_page": min(limit, 100), "get_all": False}
    if search:
        kwargs["search"] = search
    branches = safe_call(project.branches.list, **kwargs)
    return [
        {
            "name": b.name,
            "default": getattr(b, "default", False),
            "merged": getattr(b, "merged", None),
            "protected": getattr(b, "protected", None),
            "commit_sha": b.commit.get("id"),
            "web_url": getattr(b, "web_url", None),
        }
        for b in branches[:limit]
    ]


def list_commits(
    project_id: str,
    ref_name: Optional[str] = None,
    since: Optional[str] = None,
    until: Optional[str] = None,
    path: Optional[str] = None,
    author: Optional[str] = None,
    all_branches: bool = False,
    with_stats: bool = False,
    limit: int = 20,
) -> list[dict]:
    """List commits on a branch, optionally filtered by date range / path / author.

    Args:
        ref_name: Branch/tag/SHA. Defaults to the project default branch.
        since, until: ISO-8601 timestamps, e.g. '2026-01-01T00:00:00Z'.
        path: Only commits that touched this file/dir.
        author: filter by author name/email fragment.
        all_branches: if True, include commits from all branches (GitLab `all=true`).
            Useful for spotting commits that went directly to feature branches
            without passing through an MR.
        with_stats: include additions/deletions/total per commit (slower).
    """
    gl = get_gitlab_client()
    project = safe_call(gl.projects.get, project_id, lazy=True)
    kwargs: dict = {"per_page": min(limit, 100), "get_all": False}
    if ref_name:
        kwargs["ref_name"] = ref_name
    if since:
        kwargs["since"] = since
    if until:
        kwargs["until"] = until
    if path:
        kwargs["path"] = path
    if author:
        kwargs["author"] = author
    if all_branches:
        kwargs["all"] = True
    if with_stats:
        kwargs["with_stats"] = True
    commits = safe_call(project.commits.list, **kwargs)
    return [
        {
            "id": c.id,
            "short_id": c.short_id,
            "title": c.title,
            "author_name": c.author_name,
            "author_email": c.author_email,
            "created_at": c.created_at,
            "stats": getattr(c, "stats", None),
            "web_url": getattr(c, "web_url", None),
        }
        for c in commits[:limit]
    ]


def get_commit(project_id: str, sha: str) -> dict:
    """Get full details for a commit including stats and parent SHAs."""
    gl = get_gitlab_client()
    project = safe_call(gl.projects.get, project_id, lazy=True)
    c = safe_call(project.commits.get, sha)
    return {
        "id": c.id,
        "short_id": c.short_id,
        "title": c.title,
        "message": c.message,
        "author_name": c.author_name,
        "author_email": c.author_email,
        "committed_date": c.committed_date,
        "parent_ids": c.parent_ids,
        "stats": getattr(c, "stats", None),
        "web_url": getattr(c, "web_url", None),
    }


def get_commit_diff(project_id: str, sha: str) -> list[dict]:
    """Return the per-file diff for a single commit."""
    gl = get_gitlab_client()
    project = safe_call(gl.projects.get, project_id, lazy=True)
    c = safe_call(project.commits.get, sha)
    return safe_call(c.diff, get_all=True)


def compare_refs(project_id: str, from_ref: str, to_ref: str) -> dict:
    """Compare two refs (branches/tags/SHAs) and return commits and file diffs."""
    gl = get_gitlab_client()
    project = safe_call(gl.projects.get, project_id, lazy=True)
    result = safe_call(project.repository_compare, from_=from_ref, to=to_ref)
    return {
        "commits": [
            {"id": c["id"], "short_id": c["short_id"], "title": c["title"]}
            for c in result.get("commits", [])
        ],
        "diffs": result.get("diffs", []),
        "compare_timeout": result.get("compare_timeout"),
        "compare_same_ref": result.get("compare_same_ref"),
    }


TOOLS = [
    list_repository_tree,
    get_file_content,
    list_branches,
    list_commits,
    get_commit,
    get_commit_diff,
    compare_refs,
]
