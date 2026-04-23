"""Pipeline and job tools: list, get, trigger, cancel, retry, job logs.

Iteration 6: list_pipelines now accepts updated_after/before and order_by/sort.
"""
from __future__ import annotations

from typing import Optional

from ..client import get_gitlab_client, safe_call


def list_pipelines(
    project_id: str,
    ref: Optional[str] = None,
    status: Optional[str] = None,
    updated_after: Optional[str] = None,
    updated_before: Optional[str] = None,
    username: Optional[str] = None,
    source: Optional[str] = None,
    order_by: str = "id",
    sort: str = "desc",
    limit: int = 20,
) -> list[dict]:
    """List pipelines in a project.

    Args:
        ref: Branch or tag name.
        status: 'created', 'pending', 'running', 'success', 'failed', 'canceled',
                'skipped', 'manual'.
        updated_after, updated_before: ISO-8601 timestamps, e.g. '2026-04-01T00:00:00Z'.
        username: only pipelines triggered by this user.
        source: 'push', 'schedule', 'api', 'web', 'trigger', 'merge_request_event', etc.
        order_by: 'id', 'updated_at', 'user_id', 'status'. Default 'id'.
        sort: 'asc' or 'desc'. Default 'desc'.
    """
    gl = get_gitlab_client()
    project = safe_call(gl.projects.get, project_id, lazy=True)
    kwargs: dict = {
        "per_page": min(limit, 100),
        "get_all": False,
        "order_by": order_by,
        "sort": sort,
    }
    for name, val in [
        ("ref", ref),
        ("status", status),
        ("updated_after", updated_after),
        ("updated_before", updated_before),
        ("username", username),
        ("source", source),
    ]:
        if val:
            kwargs[name] = val
    pipelines = safe_call(project.pipelines.list, **kwargs)
    return [
        {
            "id": p.id,
            "iid": getattr(p, "iid", None),
            "ref": p.ref,
            "sha": p.sha,
            "status": p.status,
            "source": getattr(p, "source", None),
            "created_at": p.created_at,
            "updated_at": p.updated_at,
            "web_url": p.web_url,
        }
        for p in pipelines[:limit]
    ]


def get_pipeline(project_id: str, pipeline_id: int) -> dict:
    """Get full details for a pipeline including timing and user."""
    gl = get_gitlab_client()
    project = safe_call(gl.projects.get, project_id, lazy=True)
    p = safe_call(project.pipelines.get, pipeline_id)
    return {
        "id": p.id,
        "ref": p.ref,
        "sha": p.sha,
        "status": p.status,
        "source": getattr(p, "source", None),
        "created_at": p.created_at,
        "updated_at": p.updated_at,
        "started_at": getattr(p, "started_at", None),
        "finished_at": getattr(p, "finished_at", None),
        "duration": getattr(p, "duration", None),
        "queued_duration": getattr(p, "queued_duration", None),
        "user": (p.user or {}).get("username") if getattr(p, "user", None) else None,
        "web_url": p.web_url,
    }


def get_pipeline_jobs(project_id: str, pipeline_id: int, scope: Optional[str] = None) -> list[dict]:
    """List jobs for a pipeline. `scope` = 'success', 'failed', 'running', etc."""
    gl = get_gitlab_client()
    project = safe_call(gl.projects.get, project_id, lazy=True)
    p = safe_call(project.pipelines.get, pipeline_id, lazy=True)
    kwargs: dict = {"per_page": 100, "get_all": False}
    if scope:
        kwargs["scope"] = scope
    jobs = safe_call(p.jobs.list, **kwargs)
    return [
        {
            "id": j.id,
            "name": j.name,
            "stage": j.stage,
            "status": j.status,
            "ref": j.ref,
            "duration": getattr(j, "duration", None),
            "started_at": getattr(j, "started_at", None),
            "finished_at": getattr(j, "finished_at", None),
            "web_url": j.web_url,
        }
        for j in jobs
    ]


def get_job_log(project_id: str, job_id: int, max_bytes: int = 100_000) -> dict:
    """Return the trace (log) of a job, truncated to `max_bytes` characters."""
    gl = get_gitlab_client()
    project = safe_call(gl.projects.get, project_id, lazy=True)
    job = safe_call(project.jobs.get, job_id, lazy=True)
    raw = safe_call(job.trace)
    if isinstance(raw, bytes):
        text = raw.decode("utf-8", errors="replace")
    else:
        text = str(raw or "")
    truncated = len(text) > max_bytes
    return {"job_id": job_id, "truncated": truncated, "content": text[-max_bytes:] if truncated else text}


def trigger_pipeline(
    project_id: str,
    ref: str,
    variables: Optional[dict[str, str]] = None,
) -> dict:
    """Trigger a new pipeline on `ref` (branch or tag), passing optional variables."""
    gl = get_gitlab_client()
    project = safe_call(gl.projects.get, project_id, lazy=True)
    payload: dict = {"ref": ref}
    if variables:
        payload["variables"] = [{"key": k, "value": v} for k, v in variables.items()]
    p = safe_call(project.pipelines.create, payload)
    return {
        "id": p.id,
        "ref": p.ref,
        "sha": p.sha,
        "status": p.status,
        "web_url": p.web_url,
    }


def cancel_pipeline(project_id: str, pipeline_id: int) -> dict:
    """Cancel all running jobs in a pipeline."""
    gl = get_gitlab_client()
    project = safe_call(gl.projects.get, project_id, lazy=True)
    p = safe_call(project.pipelines.get, pipeline_id)
    safe_call(p.cancel)
    return get_pipeline(project_id, pipeline_id)


def retry_pipeline(project_id: str, pipeline_id: int) -> dict:
    """Retry all failed/canceled jobs in a pipeline."""
    gl = get_gitlab_client()
    project = safe_call(gl.projects.get, project_id, lazy=True)
    p = safe_call(project.pipelines.get, pipeline_id)
    safe_call(p.retry)
    return get_pipeline(project_id, pipeline_id)


TOOLS = [
    list_pipelines,
    get_pipeline,
    get_pipeline_jobs,
    get_job_log,
    trigger_pipeline,
    cancel_pipeline,
    retry_pipeline,
]
