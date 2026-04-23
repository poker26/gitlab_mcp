"""python-gitlab client singleton with lazy init."""
from __future__ import annotations

import logging
from functools import lru_cache

import gitlab
from gitlab.exceptions import GitlabAuthenticationError, GitlabError

from .config import settings

logger = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def get_gitlab_client() -> gitlab.Gitlab:
    """Return a cached, authenticated python-gitlab client.

    Uses a module-level cache so we pay the auth cost once per process.
    """
    logger.info("Initializing GitLab client for %s", settings.gitlab_url)
    gl = gitlab.Gitlab(
        url=settings.gitlab_url,
        private_token=settings.gitlab_token,
        ssl_verify=settings.gitlab_ssl_verify,
        timeout=settings.gitlab_timeout,
    )
    try:
        gl.auth()
    except GitlabAuthenticationError as exc:
        raise RuntimeError(
            f"GitLab authentication failed for {settings.gitlab_url}: {exc}"
        ) from exc
    logger.info("GitLab client authenticated as %s", getattr(gl.user, "username", "?"))
    return gl


class ToolError(Exception):
    """Raised by tool functions on expected errors (converted to user-friendly messages)."""


def safe_call(fn, *args, **kwargs):
    """Run a python-gitlab call and translate library exceptions into ToolError."""
    try:
        return fn(*args, **kwargs)
    except GitlabError as exc:
        raise ToolError(f"GitLab API error: {exc}") from exc

# Jira issue key extractor (Итерация 6)
import re as _re
_JIRA_KEY_RE = _re.compile(r"\b([A-Z]{2,})-(\d+)\b")

def extract_jira_keys(*texts: str | None) -> list[str]:
    """Extract Jira-style issue keys (e.g. PP-240, PAY-17) from arbitrary text.

    Returns a de-duplicated list preserving first-seen order.
    Accepts None gracefully (ignored).
    """
    seen: dict[str, None] = {}
    for text in texts:
        if not text:
            continue
        for m in _JIRA_KEY_RE.finditer(text):
            key = f"{m.group(1)}-{m.group(2)}"
            if key not in seen:
                seen[key] = None
    return list(seen.keys())

