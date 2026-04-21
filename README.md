# gitlab-mcp

MCP server for self-hosted GitLab built on **FastMCP 2.x** + **python-gitlab**, packaged the same way as `easmcp`: single ASGI app exposing both:

- `POST /mcp` — MCP streamable HTTP transport (for Claude Code, Claude Desktop, n8n MCP client, etc.)
- `GET /api/v1/*` — REST mirror of the most useful tools (for n8n HTTP Request nodes, curl, scripts)
- `GET /health` — unauthenticated liveness probe (also the Docker healthcheck)
- `GET /docs` — Swagger UI for the REST side

## Tools (38)

| Domain | Tools |
|---|---|
| Projects | `list_projects`, `get_project`, `search_projects` |
| Repository | `list_repository_tree`, `get_file_content`, `list_branches`, `list_commits`, `get_commit`, `get_commit_diff`, `compare_refs` |
| Issues | `list_issues`, `get_issue`, `create_issue`, `update_issue`, `close_issue`, `add_issue_comment`, `list_issue_comments` |
| Merge Requests | `list_merge_requests`, `get_merge_request`, `get_mr_changes`, `create_merge_request`, `update_merge_request`, `approve_merge_request`, `merge_merge_request`, `add_mr_comment`, `list_mr_comments` |
| Pipelines | `list_pipelines`, `get_pipeline`, `get_pipeline_jobs`, `get_job_log`, `trigger_pipeline`, `cancel_pipeline`, `retry_pipeline` |
| Search | `search_global`, `search_in_project` (scope `blobs` = grep over code) |
| Users | `current_user`, `search_users`, `list_groups` |

## Quick start

### 1. Create a GitLab Personal Access Token

Settings → Access Tokens on your GitLab instance. Recommended scopes:

- `api` — read/write for issues, MRs, pipelines
- `read_repository` — tree and file content
- `read_user` — for the `current_user` tool

For read-only use `read_api` + `read_repository` instead of `api`.

### 2. Configure `.env`

```bash
cp .env.example .env
vim .env
```

```dotenv
GITLAB_URL=https://gitlab.your-company.ru
GITLAB_TOKEN=glpat-xxxxxxxxxxxxxxxxxxxx
GITLAB_SSL_VERIFY=true

MCP_API_KEY=<paste output of: openssl rand -hex 32>

SERVER_HOST=0.0.0.0
SERVER_PORT=8901
LOG_LEVEL=INFO
```

### 3a. Run locally (dev)

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m gitlab_mcp.main
```

Open `http://localhost:8901/docs` for Swagger, `http://localhost:8901/health` for liveness.

### 3b. Run via Docker Compose (prod, same pattern as easmcp)

Prereqs: Traefik already running in `n8n_default` network with the `mytlschallenge` cert resolver, and DNS for `gitlabmcp.begemot26.ru` pointing at your VDS.

```bash
docker compose up -d --build
docker compose logs -f gitlab-mcp
```

Verify:

```bash
curl -s https://gitlabmcp.begemot26.ru/health | jq
# {"status":"ok","version":"0.1.0","gitlab_url":"...","gitlab_user":"poker26"}
```

## Client configuration

### Claude Code (`~/.claude/mcp.json`)

```json
{
  "mcpServers": {
    "gitlab": {
      "type": "http",
      "url": "https://gitlabmcp.begemot26.ru/mcp",
      "headers": {
        "X-API-Key": "<MCP_API_KEY from .env>"
      }
    }
  }
}
```

### Claude Desktop (stdio via `mcp-remote`)

If your client only speaks stdio:

```json
{
  "mcpServers": {
    "gitlab": {
      "command": "npx",
      "args": [
        "-y",
        "mcp-remote",
        "https://gitlabmcp.begemot26.ru/mcp",
        "--header",
        "X-API-Key: <MCP_API_KEY>"
      ]
    }
  }
}
```

### n8n — via MCP Client node

Transport: HTTP / SSE. URL: `https://gitlabmcp.begemot26.ru/mcp`. Header: `X-API-Key: <key>`.

### n8n — via HTTP Request node (REST mirror)

Example: list open MRs.

- Method: `GET`
- URL: `https://gitlabmcp.begemot26.ru/api/v1/projects/{{$json.project}}/merge_requests?state=opened`
- Header: `X-API-Key: <key>`

Both `{project_id}` as a numeric ID and as a URL-encoded `group%2Fproject` path work.

## Authentication model

- `/health`, `/docs`, `/openapi.json` — public
- `/api/v1/*` — `X-API-Key` via FastAPI `Depends`
- `/mcp/*` — same key via Starlette middleware, accepts either `X-API-Key: <key>` or `Authorization: Bearer <key>`

Rotate the key by editing `.env` and `docker compose up -d --force-recreate`.

## Extending

Three steps to add a new tool:

1. Write the function in the relevant `gitlab_mcp/tools/<domain>.py` with type hints and a concise docstring — FastMCP derives the JSON schema from types and the description from the docstring.
2. Append it to `TOOLS = [...]` at the bottom of the same module.
3. Restart the server. `tools/__init__.py` aggregates every domain's `TOOLS` into `ALL_TOOLS`, and `mcp_server.py` registers all of them.

Add a matching route in `rest_api.py` if you want REST coverage.

### Conventions

- Wrap `python-gitlab` calls in `safe_call(...)` — turns `GitlabError` into `ToolError` with a readable message.
- Return plain `dict` / `list[dict]`, not `python-gitlab` model objects (they don't serialize cleanly).
- First paragraph of the docstring is what the LLM sees. Keep it short and unambiguous.

## Troubleshooting

**`401 Missing or invalid X-API-Key header`** — the key in `.env` and the header your client sends don't match. Header name is `X-API-Key`.

**`GitLab authentication failed` on startup** — token expired or missing `api` / `read_user` scope. Container won't stay up; check `docker compose logs gitlab-mcp`.

**Traefik `404 page not found`** — container not on the `n8n_default` network, or the Host rule doesn't match DNS. `docker network inspect n8n_default` and `docker compose logs traefik`.

**MCP client sees zero tools** — transport mismatch. Use "HTTP" (streamable HTTP), not plain SSE. If you need SSE, change `mcp.http_app()` → `mcp.sse_app()` in `main.py`.

**Self-signed GitLab cert** — set `GITLAB_SSL_VERIFY=false` in `.env`. For production, mount a CA bundle into the container.

## License

MIT.
