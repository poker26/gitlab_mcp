"""FastAPI REST API that mirrors selected MCP tools.

Purpose: gives you a Swagger UI, lets n8n call the same operations with plain HTTP,
and works as a health check surface. Every route requires the X-API-Key header.

This deliberately does NOT re-export all tools — it's a curated subset that's
most useful from automation. MCP clients use the full tool set via /mcp.
"""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from . import __version__
from .auth import require_api_key
from .client import ToolError, get_gitlab_client
from .tools import (
    events,
    issues,
    merge_requests,
    pipelines,
    projects,
    repository,
    search,
    users,
)

router = APIRouter(dependencies=[Depends(require_api_key)])


# ---------- Health / info (no auth) ----------
public_router = APIRouter()


class HealthResponse(BaseModel):
    status: str
    version: str
    gitlab_url: str
    gitlab_user: Optional[str] = None


@public_router.get("/health", response_model=HealthResponse, tags=["system"])
async def health() -> HealthResponse:
    from .config import settings

    status = "ok"
    user: Optional[str] = None
    try:
        gl = get_gitlab_client()
        user = gl.user.username if gl.user else None
    except Exception as exc:  # noqa: BLE001
        status = f"degraded: {exc}"
    return HealthResponse(
        status=status, version=__version__, gitlab_url=settings.gitlab_url, gitlab_user=user
    )


# ---------- Projects ----------
@router.get("/projects", tags=["projects"])
async def rest_list_projects(
    search: Optional[str] = None,
    owned: bool = False,
    membership: bool = True,
    limit: int = Query(20, ge=1, le=100),
):
    return projects.list_projects(search=search, owned=owned, membership=membership, limit=limit)


@router.get("/projects/{project_id:path}", tags=["projects"])
async def rest_get_project(project_id: str):
    return projects.get_project(project_id)


# ---------- Repository ----------
@router.get("/projects/{project_id:path}/tree", tags=["repository"])
async def rest_tree(
    project_id: str,
    path: str = "",
    ref: Optional[str] = None,
    recursive: bool = False,
    limit: int = Query(100, ge=1, le=500),
):
    return repository.list_repository_tree(project_id, path, ref, recursive, limit)


@router.get("/projects/{project_id:path}/file", tags=["repository"])
async def rest_file(
    project_id: str,
    file_path: str,
    ref: Optional[str] = None,
    max_bytes: int = Query(200_000, ge=1, le=5_000_000),
):
    return repository.get_file_content(project_id, file_path, ref, max_bytes)


@router.get("/projects/{project_id:path}/commits", tags=["repository"])
async def rest_commits(
    project_id: str,
    ref_name: Optional[str] = None,
    since: Optional[str] = None,
    until: Optional[str] = None,
    path: Optional[str] = None,
    author: Optional[str] = None,
    all_branches: bool = False,
    with_stats: bool = False,
    limit: int = Query(20, ge=1, le=100),
):
    return repository.list_commits(
        project_id,
        ref_name=ref_name,
        since=since,
        until=until,
        path=path,
        author=author,
        all_branches=all_branches,
        with_stats=with_stats,
        limit=limit,
    )


# ---------- Issues ----------
class CreateIssueBody(BaseModel):
    title: str
    description: str = ""
    labels: Optional[list[str]] = None
    assignee_ids: Optional[list[int]] = None
    due_date: Optional[str] = Field(None, description="YYYY-MM-DD")


@router.get("/projects/{project_id:path}/issues", tags=["issues"])
async def rest_list_issues(
    project_id: str,
    state: str = "opened",
    labels: Optional[str] = None,
    search: Optional[str] = None,
    limit: int = Query(20, ge=1, le=100),
):
    return issues.list_issues(project_id, state=state, labels=labels, search=search, limit=limit)


@router.get("/projects/{project_id:path}/issues/{issue_iid}", tags=["issues"])
async def rest_get_issue(project_id: str, issue_iid: int):
    return issues.get_issue(project_id, issue_iid)


@router.post("/projects/{project_id:path}/issues", tags=["issues"])
async def rest_create_issue(project_id: str, body: CreateIssueBody):
    return issues.create_issue(project_id, **body.model_dump(exclude_none=True))


class CommentBody(BaseModel):
    body: str


@router.post("/projects/{project_id:path}/issues/{issue_iid}/notes", tags=["issues"])
async def rest_comment_issue(project_id: str, issue_iid: int, body: CommentBody):
    return issues.add_issue_comment(project_id, issue_iid, body.body)


# ---------- Merge requests ----------
@router.get("/projects/{project_id:path}/merge_requests", tags=["merge_requests"])
async def rest_list_mrs(
    project_id: str,
    state: str = "opened",
    target_branch: Optional[str] = None,
    author_username: Optional[str] = None,
    assignee_username: Optional[str] = None,
    labels: Optional[str] = None,
    updated_after: Optional[str] = None,
    updated_before: Optional[str] = None,
    created_after: Optional[str] = None,
    created_before: Optional[str] = None,
    order_by: Optional[str] = Query(None, description="created_at|updated_at"),
    sort: Optional[str] = Query(None, pattern="^(asc|desc)$"),
    limit: int = Query(20, ge=1, le=100),
):
    return merge_requests.list_merge_requests(
        project_id,
        state=state,
        target_branch=target_branch,
        author_username=author_username,
        assignee_username=assignee_username,
        labels=labels,
        updated_after=updated_after,
        updated_before=updated_before,
        created_after=created_after,
        created_before=created_before,
        order_by=order_by,
        sort=sort,
        limit=limit,
    )


@router.get("/groups/{group_id:path}/merge_requests", tags=["merge_requests"])
async def rest_list_group_mrs(
    group_id: str,
    state: str = "opened",
    target_branch: Optional[str] = None,
    author_username: Optional[str] = None,
    assignee_username: Optional[str] = None,
    labels: Optional[str] = None,
    updated_after: Optional[str] = None,
    updated_before: Optional[str] = None,
    created_after: Optional[str] = None,
    created_before: Optional[str] = None,
    order_by: Optional[str] = Query(None, description="created_at|updated_at"),
    sort: Optional[str] = Query(None, pattern="^(asc|desc)$"),
    limit: int = Query(20, ge=1, le=100),
):
    return merge_requests.list_group_merge_requests(
        group_id,
        state=state,
        target_branch=target_branch,
        author_username=author_username,
        assignee_username=assignee_username,
        labels=labels,
        updated_after=updated_after,
        updated_before=updated_before,
        created_after=created_after,
        created_before=created_before,
        order_by=order_by,
        sort=sort,
        limit=limit,
    )


@router.get("/projects/{project_id:path}/merge_requests/{mr_iid}/approvals", tags=["merge_requests"])
async def rest_mr_approvals(project_id: str, mr_iid: int):
    return merge_requests.get_mr_approvals(project_id, mr_iid)


@router.get("/projects/{project_id:path}/merge_requests/{mr_iid}", tags=["merge_requests"])
async def rest_get_mr(project_id: str, mr_iid: int):
    return merge_requests.get_merge_request(project_id, mr_iid)


@router.get("/projects/{project_id:path}/merge_requests/{mr_iid}/changes", tags=["merge_requests"])
async def rest_mr_changes(project_id: str, mr_iid: int):
    return merge_requests.get_mr_changes(project_id, mr_iid)


# ---------- Pipelines ----------
@router.get("/projects/{project_id:path}/pipelines", tags=["pipelines"])
async def rest_list_pipelines(
    project_id: str,
    ref: Optional[str] = None,
    status: Optional[str] = None,
    updated_after: Optional[str] = None,
    updated_before: Optional[str] = None,
    username: Optional[str] = None,
    source: Optional[str] = None,
    order_by: str = Query("id", description="id|updated_at|user_id|status"),
    sort: str = Query("desc", pattern="^(asc|desc)$"),
    limit: int = Query(20, ge=1, le=100),
):
    return pipelines.list_pipelines(
        project_id,
        ref=ref,
        status=status,
        updated_after=updated_after,
        updated_before=updated_before,
        username=username,
        source=source,
        order_by=order_by,
        sort=sort,
        limit=limit,
    )


@router.get("/projects/{project_id:path}/pipelines/{pipeline_id}", tags=["pipelines"])
async def rest_get_pipeline(project_id: str, pipeline_id: int):
    return pipelines.get_pipeline(project_id, pipeline_id)


@router.get("/projects/{project_id:path}/pipelines/{pipeline_id}/jobs", tags=["pipelines"])
async def rest_pipeline_jobs(project_id: str, pipeline_id: int, scope: Optional[str] = None):
    return pipelines.get_pipeline_jobs(project_id, pipeline_id, scope)


@router.get("/projects/{project_id:path}/jobs/{job_id}/log", tags=["pipelines"])
async def rest_job_log(project_id: str, job_id: int, max_bytes: int = Query(100_000, ge=1)):
    return pipelines.get_job_log(project_id, job_id, max_bytes)


# ---------- Search ----------
@router.get("/search", tags=["search"])
async def rest_search_global(
    scope: str = Query(..., description="projects|issues|merge_requests|milestones|snippet_titles|users"),
    q: str = Query(..., description="Free-text query"),
    limit: int = Query(20, ge=1, le=100),
):
    return search.search_global(scope, q, limit)  # type: ignore[arg-type]


@router.get("/projects/{project_id:path}/search", tags=["search"])
async def rest_search_project(
    project_id: str,
    scope: str = Query(..., description="blobs|commits|issues|merge_requests|milestones|notes|wiki_blobs|users"),
    q: str = Query(...),
    ref: Optional[str] = None,
    limit: int = Query(20, ge=1, le=100),
):
    return search.search_in_project(project_id, scope, q, ref, limit)  # type: ignore[arg-type]


# ---------- Users ----------
@router.get("/me", tags=["users"])
async def rest_me():
    return users.current_user()


@router.get("/users", tags=["users"])
async def rest_search_users(q: str, limit: int = Query(20, ge=1, le=100)):
    return users.search_users(q, limit)





# ---------- Events ----------

@router.get("/events", tags=["events"])
async def rest_events_user(
    action: Optional[str] = None,
    target_type: Optional[str] = None,
    after: Optional[str] = None,
    before: Optional[str] = None,
    sort: str = Query("desc", pattern="^(asc|desc)$"),
    limit: int = Query(50, ge=1, le=100),
):
    return events.list_events(
        scope="user",
        action=action,
        target_type=target_type,
        after=after,
        before=before,
        sort=sort,
        limit=limit,
    )


@router.get("/projects/{project_id:path}/events", tags=["events"])
async def rest_events_project(
    project_id: str,
    action: Optional[str] = None,
    target_type: Optional[str] = None,
    after: Optional[str] = None,
    before: Optional[str] = None,
    sort: str = Query("desc", pattern="^(asc|desc)$"),
    limit: int = Query(50, ge=1, le=100),
):
    return events.list_events(
        scope="project",
        scope_id=project_id,
        action=action,
        target_type=target_type,
        after=after,
        before=before,
        sort=sort,
        limit=limit,
    )


@router.get("/groups/{group_id:path}/events", tags=["events"])
async def rest_events_group(
    group_id: str,
    action: Optional[str] = None,
    target_type: Optional[str] = None,
    after: Optional[str] = None,
    before: Optional[str] = None,
    sort: str = Query("desc", pattern="^(asc|desc)$"),
    limit: int = Query(50, ge=1, le=100),
):
    return events.list_events(
        scope="group",
        scope_id=group_id,
        action=action,
        target_type=target_type,
        after=after,
        before=before,
        sort=sort,
        limit=limit,
    )


# ---------- Group issues ----------

@router.get("/groups/{group_id:path}/issues", tags=["issues"])
async def rest_list_group_issues(
    group_id: str,
    state: str = "opened",
    labels: Optional[str] = None,
    author_username: Optional[str] = None,
    assignee_username: Optional[str] = None,
    updated_after: Optional[str] = None,
    updated_before: Optional[str] = None,
    created_after: Optional[str] = None,
    created_before: Optional[str] = None,
    order_by: Optional[str] = None,
    sort: Optional[str] = Query(None, pattern="^(asc|desc)$"),
    limit: int = Query(20, ge=1, le=100),
):
    return issues.list_group_issues(
        group_id,
        state=state,
        labels=labels,
        author_username=author_username,
        assignee_username=assignee_username,
        updated_after=updated_after,
        updated_before=updated_before,
        created_after=created_after,
        created_before=created_before,
        order_by=order_by,
        sort=sort,
        limit=limit,
    )


# Expose ToolError as a proper error in case any route raises it
from fastapi import HTTPException, status


async def _convert_tool_error(exc: ToolError):
    raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc))
