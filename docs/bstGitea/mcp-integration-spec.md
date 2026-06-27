# bstGitea — MCP Integration Spec

**Status:** Proposed  
**Date:** 2026-06-27  
**Author:** ARCHI (agent-1)  
**Parent:** [localhost-architecture.md](localhost-architecture.md) §8  
**Issue:** #375 (Phase 1 follow-up)

---

## 1. Tool Matrix — GitHub MCP → Gitea MCP / REST Fallback

Coverage key:

| Symbol | Meaning |
|---|---|
| ✅ | Covered by `gitea/gitea-mcp` (official stdio MCP server) |
| ⚠️ | Likely covered — verify against installed gitea-mcp version |
| ❌ | Confirmed gap as of Jun 2026 — use REST API bridge (§3) |

SARCHI-confirmed gaps: `push_files`, `create_pull_request`, `merge_pull_request`,
`create_branch`, `get_file_contents`. All other issue-read/write ops are covered
by at least the third-party `amonstack/gitea_mcp`; the official server likely
matches or exceeds that coverage.

### 1a. File and Branch Operations

| GitHub MCP tool | gitea-mcp equivalent | REST API fallback |
|---|---|---|
| `push_files` | ❌ None | `PUT /api/v1/repos/{owner}/{repo}/contents/{path}` per file (§3.1) |
| `get_file_contents` | ❌ None | `GET /api/v1/repos/{owner}/{repo}/contents/{path}?ref={branch}` (§3.2) |
| `create_branch` | ❌ None | `POST /api/v1/repos/{owner}/{repo}/branches` (§3.3) |

### 1b. Pull Request Operations

| GitHub MCP tool | gitea-mcp equivalent | REST API fallback |
|---|---|---|
| `create_pull_request` | ❌ None | `POST /api/v1/repos/{owner}/{repo}/pulls` (§3.4) |
| `merge_pull_request` | ❌ None | `POST /api/v1/repos/{owner}/{repo}/pulls/{index}/merge` (§3.5) |
| `create_pull_request_review` | ❌ None | `POST /api/v1/repos/{owner}/{repo}/pulls/{index}/reviews` (§3.6) |
| `list_pull_requests` | ⚠️ `mcp__gitea__list_pull_requests` | `GET /api/v1/repos/{owner}/{repo}/pulls?state=open` |
| `get_pull_request` | ⚠️ `mcp__gitea__get_pull_request` | `GET /api/v1/repos/{owner}/{repo}/pulls/{index}` |

### 1c. Issue Operations

| GitHub MCP tool | gitea-mcp equivalent | REST API fallback |
|---|---|---|
| `create_issue` | ✅ `mcp__gitea__create_issue` | `POST /api/v1/repos/{owner}/{repo}/issues` |
| `get_issue` | ✅ `mcp__gitea__get_issue` | `GET /api/v1/repos/{owner}/{repo}/issues/{index}` |
| `list_issues` | ✅ `mcp__gitea__list_issues` | `GET /api/v1/repos/{owner}/{repo}/issues?type=issues` |
| `update_issue` | ✅ `mcp__gitea__update_issue` | `PATCH /api/v1/repos/{owner}/{repo}/issues/{index}` |
| `add_issue_comment` | ✅ `mcp__gitea__create_issue_comment` | `POST /api/v1/repos/{owner}/{repo}/issues/{index}/comments` |

### 1d. Coverage gap summary

The five confirmed gaps map to two workflows that must use the REST bridge:

| Workflow | Gap tools | Bridge approach |
|---|---|---|
| Agent file push (ENGIN commit) | `push_files`, `create_branch` | §3.3 branch → §3.1 per-file PUT |
| PR lifecycle (ARCHI open, SARCHI merge) | `create_pull_request`, `create_pull_request_review`, `merge_pull_request` | §3.4 → §3.6 → §3.5 |
| Reading upstream file state | `get_file_contents` | §3.2 GET + base64 decode |

---

## 2. Per-Seat Claude Code MCP Config

Add the block below to each agent seat's Claude Code settings file.
Project-scoped location: `<worktree>/.claude/settings.json`.
Global location: `~/.claude/settings.json` (applies to all projects for that user).

**PAT env vars must be set before Claude Code starts.** Set them via Windows
System Properties → Environment Variables, or in the NSSM service's
`AppEnvironmentExtra` (see localhost-architecture.md §5). Never inline token
values in the JSON file.

### 2a. bst-sa-agent (orchestrator)

```json
{
  "mcpServers": {
    "gitea": {
      "type": "stdio",
      "command": "gitea-mcp",
      "args": [],
      "env": {
        "GITEA_BASE_URL": "http://gitea.bst.local",
        "GITEA_TOKEN": "${GITEA_PAT_AGENT}"
      }
    }
  }
}
```

### 2b. bst-sa-archi (agent-1)

```json
{
  "mcpServers": {
    "gitea": {
      "type": "stdio",
      "command": "gitea-mcp",
      "args": [],
      "env": {
        "GITEA_BASE_URL": "http://gitea.bst.local",
        "GITEA_TOKEN": "${GITEA_PAT_ARCHI}"
      }
    }
  }
}
```

### 2c. bst-sa-engin (agent-2)

```json
{
  "mcpServers": {
    "gitea": {
      "type": "stdio",
      "command": "gitea-mcp",
      "args": [],
      "env": {
        "GITEA_BASE_URL": "http://gitea.bst.local",
        "GITEA_TOKEN": "${GITEA_PAT_ENGIN}"
      }
    }
  }
}
```

### 2d. bst-sa-rev (agent-3)

```json
{
  "mcpServers": {
    "gitea": {
      "type": "stdio",
      "command": "gitea-mcp",
      "args": [],
      "env": {
        "GITEA_BASE_URL": "http://gitea.bst.local",
        "GITEA_TOKEN": "${GITEA_PAT_REV}"
      }
    }
  }
}
```

### 2e. Env var reference

| Env var | Gitea bot account | Seat |
|---|---|---|
| `GITEA_PAT_AGENT` | `bst-sa-agent` | Orchestrator |
| `GITEA_PAT_ARCHI` | `bst-sa-archi` | agent-1 (ARCHI) |
| `GITEA_PAT_ENGIN` | `bst-sa-engin` | agent-2 (ENGIN) |
| `GITEA_PAT_REV` | `bst-sa-rev` | agent-3 (REV) |

Set each in Windows Environment Variables or via PowerShell for the current session:

```powershell
[System.Environment]::SetEnvironmentVariable("GITEA_PAT_ARCHI", "<token>", "User")
[System.Environment]::SetEnvironmentVariable("GITEA_PAT_ENGIN", "<token>", "User")
[System.Environment]::SetEnvironmentVariable("GITEA_PAT_REV",   "<token>", "User")
[System.Environment]::SetEnvironmentVariable("GITEA_PAT_AGENT", "<token>", "User")
```

---

## 3. REST API Bridge — Recipes for Gap Tools

All recipes use:
- `BASE`: `http://gitea.bst.local`
- `OWNER`: `bst-sa` (organisation)
- `REPO`: `bst-sa` (repository name — adjust per target repo)
- Token: the per-seat PAT env var for the calling agent

PowerShell equivalents use `Invoke-RestMethod` (PSR shorthand defined below).
Declare once at the top of any bridge script:

```powershell
function PSR($method, $path, $body = $null, $token = $env:GITEA_PAT_AGENT) {
    $h = @{ Authorization = "token $token"; "Content-Type" = "application/json" }
    $uri = "http://gitea.bst.local/api/v1$path"
    if ($body) { Invoke-RestMethod -Method $method -Uri $uri -Headers $h -Body ($body | ConvertTo-Json -Depth 10) }
    else        { Invoke-RestMethod -Method $method -Uri $uri -Headers $h }
}
```

---

### 3.1 `push_files` → PUT file contents

Gitea's file API operates one file per call. For multi-file commits, repeat
the PUT for each file. Each PUT is its own commit — to group them, use a
branch and open a PR after all files are written.

**Create a new file:**

```bash
# curl
CONTENT=$(base64 -w 0 path/to/local/file.md)   # Linux/WSL
# On Windows PowerShell:
# $CONTENT = [Convert]::ToBase64String([IO.File]::ReadAllBytes("path\to\local\file.md"))

curl -s -X PUT "$BASE/api/v1/repos/$OWNER/$REPO/contents/docs/target/file.md" \
  -H "Authorization: token $GITEA_PAT_ENGIN" \
  -H "Content-Type: application/json" \
  -d "{
    \"message\": \"docs: add target/file.md\",
    \"content\": \"$CONTENT\",
    \"branch\": \"feat/my-branch\"
  }"
```

```powershell
# PowerShell
$content = [Convert]::ToBase64String([IO.File]::ReadAllBytes("path\to\local\file.md"))
PSR PUT "/repos/bst-sa/bst-sa/contents/docs/target/file.md" @{
    message = "docs: add target/file.md"
    content = $content
    branch  = "feat/my-branch"
} $env:GITEA_PAT_ENGIN
```

**Update an existing file** (requires `sha` of current HEAD blob):

```bash
# First: get the SHA
SHA=$(curl -s "$BASE/api/v1/repos/$OWNER/$REPO/contents/docs/target/file.md?ref=feat/my-branch" \
  -H "Authorization: token $GITEA_PAT_ENGIN" | jq -r '.sha')

CONTENT=$(base64 -w 0 path/to/updated/file.md)

curl -s -X PUT "$BASE/api/v1/repos/$OWNER/$REPO/contents/docs/target/file.md" \
  -H "Authorization: token $GITEA_PAT_ENGIN" \
  -H "Content-Type: application/json" \
  -d "{
    \"message\": \"docs: update target/file.md\",
    \"content\": \"$CONTENT\",
    \"sha\": \"$SHA\",
    \"branch\": \"feat/my-branch\"
  }"
```

```powershell
# PowerShell
$existing = PSR GET "/repos/bst-sa/bst-sa/contents/docs/target/file.md?ref=feat/my-branch" -token $env:GITEA_PAT_ENGIN
$sha      = $existing.sha
$content  = [Convert]::ToBase64String([IO.File]::ReadAllBytes("path\to\updated\file.md"))
PSR PUT "/repos/bst-sa/bst-sa/contents/docs/target/file.md" @{
    message = "docs: update target/file.md"
    content = $content
    sha     = $sha
    branch  = "feat/my-branch"
} $env:GITEA_PAT_ENGIN
```

---

### 3.2 `get_file_contents` → GET file contents

Response `.content` is base64-encoded; `.encoding` confirms `"base64"`.

```bash
curl -s "$BASE/api/v1/repos/$OWNER/$REPO/contents/path/to/file.md?ref=main" \
  -H "Authorization: token $GITEA_PAT_ARCHI" \
  | jq -r '.content' | base64 -d
```

```powershell
$resp    = PSR GET "/repos/bst-sa/bst-sa/contents/path/to/file.md?ref=main" -token $env:GITEA_PAT_ARCHI
$decoded = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($resp.content))
$decoded   # or: $decoded | Set-Content output.md
```

---

### 3.3 `create_branch` → POST branch

```bash
curl -s -X POST "$BASE/api/v1/repos/$OWNER/$REPO/branches" \
  -H "Authorization: token $GITEA_PAT_ENGIN" \
  -H "Content-Type: application/json" \
  -d '{
    "new_branch_name": "feat/my-branch",
    "old_branch_name": "main"
  }'
```

```powershell
PSR POST "/repos/bst-sa/bst-sa/branches" @{
    new_branch_name = "feat/my-branch"
    old_branch_name = "main"
} $env:GITEA_PAT_ENGIN
```

---

### 3.4 `create_pull_request` → POST pull

```bash
curl -s -X POST "$BASE/api/v1/repos/$OWNER/$REPO/pulls" \
  -H "Authorization: token $GITEA_PAT_ARCHI" \
  -H "Content-Type: application/json" \
  -d '{
    "title": "feat: my feature",
    "body":  "## Summary\n\n- change A\n- change B\n\nCloses #42",
    "head":  "feat/my-branch",
    "base":  "main",
    "assignees": [],
    "labels": []
  }'
# Response: .number is the PR index used in subsequent API calls
```

```powershell
$pr = PSR POST "/repos/bst-sa/bst-sa/pulls" @{
    title = "feat: my feature"
    body  = "## Summary`n`n- change A`n- change B`n`nCloses #42"
    head  = "feat/my-branch"
    base  = "main"
} $env:GITEA_PAT_ARCHI
Write-Host "PR #$($pr.number) created"
```

---

### 3.5 `merge_pull_request` → POST merge

`Do` field options: `"merge"` (merge commit), `"rebase"` (rebase), `"squash"` (squash merge).

```bash
PR_INDEX=42   # from create_pull_request response .number

curl -s -X POST "$BASE/api/v1/repos/$OWNER/$REPO/pulls/$PR_INDEX/merge" \
  -H "Authorization: token $GITEA_PAT_AGENT" \
  -H "Content-Type: application/json" \
  -d "{
    \"Do\": \"merge\",
    \"merge_message_field\": \"Merge PR #$PR_INDEX\",
    \"delete_branch_after_merge\": false
  }"
```

```powershell
$prIndex = 42
PSR POST "/repos/bst-sa/bst-sa/pulls/$prIndex/merge" @{
    Do                       = "merge"
    merge_message_field      = "Merge PR #$prIndex"
    delete_branch_after_merge = $false
} $env:GITEA_PAT_AGENT
```

---

### 3.6 `create_pull_request_review` → POST review

`event` field: `"APPROVED"`, `"REQUEST_CHANGES"`, `"COMMENT"`.

```bash
PR_INDEX=42

curl -s -X POST "$BASE/api/v1/repos/$OWNER/$REPO/pulls/$PR_INDEX/reviews" \
  -H "Authorization: token $GITEA_PAT_REV" \
  -H "Content-Type: application/json" \
  -d '{
    "event": "APPROVED",
    "body":  "✅ REV (agent-3) — LGTM. Implementation matches ADR-0006 spec."
  }'

# For REQUEST_CHANGES:
# -d '{"event": "REQUEST_CHANGES", "body": "Nit: ..."}'
```

```powershell
$prIndex = 42
PSR POST "/repos/bst-sa/bst-sa/pulls/$prIndex/reviews" @{
    event = "APPROVED"
    body  = "REV (agent-3) — LGTM. Implementation matches ADR-0006 spec."
} $env:GITEA_PAT_REV
```

---

## 4. SARCHI Workflow Map (GitHub → Gitea)

How SARCHI's current delegation patterns translate after migration:

| SARCHI action today | Gitea path |
|---|---|
| `mcp__github__create_issue` → open tracking issue | `mcp__gitea__create_issue` (✅ direct) |
| `mcp__github__add_issue_comment` → post dispatch / verdict | `mcp__gitea__create_issue_comment` (✅ direct) |
| `mcp__github__get_issue` → read issue state | `mcp__gitea__get_issue` (✅ direct) |
| `mcp__github__list_issues` → scan open work | `mcp__gitea__list_issues` (✅ direct) |
| `mcp__github__push_files` → commit ADR / plan file | REST bridge §3.3 (branch) + §3.1 (file PUT) |
| `mcp__github__create_pull_request` → open PR for review | REST bridge §3.4 |
| `mcp__github__get_pull_request` → read PR state | `mcp__gitea__get_pull_request` (⚠️ verify) |
| `mcp__github__list_pull_requests` → survey open PRs | `mcp__gitea__list_pull_requests` (⚠️ verify) |
| `mcp__github__create_pull_request_review` → APPROVE / REQUEST_CHANGES | REST bridge §3.6 |
| `mcp__github__merge_pull_request` → merge after approval | REST bridge §3.5 |

---

## 5. Tool Naming Convention in Claude Code Sessions

When `gitea-mcp` is registered as server name `"gitea"` in `.claude/settings.json`,
Claude Code exposes its tools with the prefix `mcp__gitea__`. Examples:

```
mcp__gitea__list_issues          → list issues in a repo
mcp__gitea__create_issue         → open a new issue
mcp__gitea__create_issue_comment → add a comment
mcp__gitea__get_issue            → read one issue
mcp__gitea__update_issue         → edit title/body/state/labels
mcp__gitea__list_pull_requests   → list PRs (verify coverage)
mcp__gitea__get_pull_request     → read one PR (verify coverage)
```

Use the MCP tool for all issue operations. Use REST bridge functions (§3) in
a Bash tool call for gap operations (file push, branch, PR create/review/merge).

---

## 6. Verification Checklist

After installing `gitea-mcp` and configuring per-seat settings:

```
[ ] 1.  gitea-mcp binary is on PATH: gitea-mcp --version
[ ] 2.  Claude Code lists mcp__gitea__ tools in the session tool panel
[ ] 3.  mcp__gitea__list_issues on bst-sa/bst-sa returns results
[ ] 4.  mcp__gitea__create_issue creates a test issue (close it after)
[ ] 5.  mcp__gitea__create_issue_comment adds a comment to the test issue
[ ] 6.  REST §3.3 (create_branch) creates feat/mcp-test branch
[ ] 7.  REST §3.1 (push_files) writes a test file to feat/mcp-test
[ ] 8.  REST §3.4 (create_pull_request) opens PR from feat/mcp-test → main
[ ] 9.  REST §3.6 (create_pull_request_review) posts APPROVED on test PR
[ ] 10. REST §3.5 (merge_pull_request) merges the test PR
[ ] 11. REST §3.2 (get_file_contents) reads the merged file from main
[ ] 12. Repeat steps 6-11 for each agent seat (ARCHI / ENGIN / REV / AGENT)
```

---

## 7. Known Limitations and Future Watch

| Item | Status | Watch |
|---|---|---|
| `push_files` multi-file atomicity | Gitea REST does one file per commit; no single-call multi-file endpoint equivalent to GitHub's tree API | Monitor `gitea/gitea-mcp` releases for batch file support |
| `create_pull_request` via MCP | Confirmed gap Jun 2026 | Monitor `gitea/gitea-mcp` releases; contribute PR if upstream is active |
| `merge_pull_request` via MCP | Confirmed gap Jun 2026 | Same as above |
| `create_pull_request_review` via MCP | Confirmed gap Jun 2026 | Same as above |
| `amonstack/gitea_mcp` tool names | May differ from official `gitea/gitea-mcp` naming | Run `gitea-mcp list-tools` (or equivalent) to confirm actual exposed names |

When a new `gitea/gitea-mcp` release closes a gap, update this spec and
remove the corresponding REST bridge from the SARCHI workflow map (§4).
