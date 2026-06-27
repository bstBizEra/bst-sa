# bstGitea — Localhost Architecture Spec

**Status:** Proposed  
**Date:** 2026-06-27  
**Author:** ARCHI (agent-1)  
**Scope:** Localhost-first deployment of self-hosted Gitea on Windows/Laragon

---

## 1. Overview

bstGitea is a self-hosted Gitea instance running on the developer's Windows machine
via Laragon. It is deployed as a Windows service (NSSM) reverse-proxied through
Laragon's nginx to a local domain (`gitea.bst.local`). The initial deployment uses
SQLite; cloud migration to PostgreSQL is out of scope for this document.

**Key choices:**

| Decision | Choice | Reason |
|---|---|---|
| Directory | `C:\laragon\www\bstGitea` | Separate from bstAH; Laragon manages nginx |
| Database | SQLite (`data/gitea.db`) | Localhost-first; zero external dependency |
| Port | 3030 | Avoids collision with Laragon's default HTTP (80/443) and bstAH |
| Local domain | `gitea.bst.local` | Matches Laragon vhost convention |
| Service manager | NSSM | Windows-native; survives reboots; redirects stdout/stderr to log |

---

## 2. Directory Layout

```
C:\laragon\www\bstGitea\
├── gitea.exe                    # Gitea binary (download from dl.gitea.com)
├── conf\
│   └── app.ini                  # Primary configuration (§3)
├── data\
│   ├── repositories\            # Bare git repos (Gitea manages this)
│   ├── gitea.db                 # SQLite database
│   ├── attachments\
│   ├── avatars\
│   └── lfs\                     # Git LFS objects (if enabled)
├── log\
│   └── gitea.log
└── custom\
    ├── templates\               # Theme overrides (optional)
    └── public\                  # Static asset overrides (optional)
```

---

## 3. `conf/app.ini` Template

```ini
; bstGitea — conf/app.ini
APP_NAME = bstGitea
RUN_MODE = prod

[server]
PROTOCOL         = http
HTTP_ADDR        = 127.0.0.1
HTTP_PORT        = 3030
DOMAIN           = gitea.bst.local
ROOT_URL         = http://gitea.bst.local/
DISABLE_SSH      = true
; SSH_PORT          = 2222  ; set DISABLE_SSH=false to enable after localhost baseline is stable

[database]
DB_TYPE  = sqlite3
PATH     = data/gitea.db

[repository]
ROOT = data/repositories

[log]
MODE          = file
LEVEL         = Info
ROOT_PATH     = log/

[security]
INSTALL_LOCK        = true
SECRET_KEY          = <generate: gitea generate secret SECRET_KEY>
INTERNAL_TOKEN      = <generate: gitea generate secret INTERNAL_TOKEN>

[service]
DISABLE_REGISTRATION              = false
REQUIRE_SIGNIN_VIEW               = false
DEFAULT_KEEP_EMAIL_PRIVATE        = true
ENABLE_NOTIFY_MAIL                = false

[mailer]
ENABLED = false

[session]
PROVIDER        = file
PROVIDER_CONFIG = data/sessions

[cache]
ADAPTER = memory

[picture]
AVATAR_UPLOAD_PATH = data/avatars

[attachment]
PATH = data/attachments
```

**Pre-start checklist:**
1. Generate `SECRET_KEY` and `INTERNAL_TOKEN` via `gitea.exe generate secret SECRET_KEY`
2. Set `RUN_USER` to the Windows account running the NSSM service
3. Leave `INSTALL_LOCK = false` on very first start (web installer creates DB schema), or use CLI to create admin directly
4. After web installer / CLI setup, set `INSTALL_LOCK = true` and restart service

---

## 4. Laragon nginx Vhost

Create at `C:\laragon\etc\nginx\sites-enabled\gitea.bst.local.conf`:

```nginx
server {
    listen 80;
    server_name gitea.bst.local;

    client_max_body_size 128M;

    location / {
        proxy_pass         http://127.0.0.1:3030;
        proxy_set_header   Host              $host;
        proxy_set_header   X-Real-IP         $remote_addr;
        proxy_set_header   X-Forwarded-For   $proxy_add_x_forwarded_for;
        proxy_set_header   X-Forwarded-Proto $scheme;
        proxy_http_version 1.1;
        proxy_set_header   Upgrade    $http_upgrade;
        proxy_set_header   Connection $connection_upgrade;
        proxy_read_timeout 600s;
        proxy_send_timeout 600s;
    }
}
```

Add to `nginx.conf` inside `http {}` if not present:
```nginx
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}
```

**hosts file** (`C:\Windows\System32\drivers\etc\hosts`):
```
127.0.0.1   gitea.bst.local
```

---

## 5. Windows Service via NSSM

```powershell
# Elevated PowerShell
$gitea   = 'C:\laragon\www\bstGitea\gitea.exe'
$workdir = 'C:\laragon\www\bstGitea'

nssm install bstGitea $gitea web
nssm set bstGitea AppDirectory $workdir
nssm set bstGitea AppEnvironmentExtra "GITEA_WORK_DIR=$workdir" "GITEA_CUSTOM=$workdir\custom"
nssm set bstGitea AppStdout "$workdir\log\nssm-stdout.log"
nssm set bstGitea AppStderr "$workdir\log\nssm-stderr.log"
nssm set bstGitea AppRotateFiles 1
nssm set bstGitea AppRotateBytes 10485760
nssm set bstGitea Start SERVICE_AUTO_START
nssm start bstGitea
nssm status bstGitea
```

---

## 6. Admin Account Creation

```powershell
# GITEA_ADMIN_PASS must be set in current session — never hardcoded
cd C:\laragon\www\bstGitea
.\gitea.exe admin user create `
    --username bstGitea `
    --email    devops@bizera.la `
    --password $env:GITEA_ADMIN_PASS `
    --admin `
    --must-change-password=false
```

---

## 7. Bot Accounts and PAT Tokens

Create four bot accounts for bst-sa agent seats via Gitea admin API:

| Agent seat | Gitea bot account | Role |
|---|---|---|
| orchestrator | `bst-sa-agent` | Owner |
| ARCHI (agent-1) | `bst-sa-archi` | Owner |
| ENGIN (agent-2) | `bst-sa-engin` | Owner |
| REV (agent-3) | `bst-sa-rev` | Owner |

Generate PAT per bot (Settings → Applications → Generate Token).
Minimum scopes: `write:repository`, `write:issue`, `write:pull_request`, `read:user`.

**Token storage:** Windows Credential Manager or `/opt/bst-sa/keys/` (WSL). Never commit to repo.

---

## 8. Claude Code MCP Config — gitea-mcp

**Install:**
```powershell
# Option A — official Go binary (gitea.com/gitea/gitea-mcp/releases)
# Option B — npm
npm install -g @amonstack/gitea-mcp
```

**Coverage gap (as of Jun 2026):** Neither server covers `push_files`, `create_pull_request`,
`create_branch`, or `get_file_contents`. Use for issue/comment ops; REST API directly for PR + file ops.

**`.claude/settings.json` block** (env var indirection — PAT never in committed file):

```json
{
  "mcpServers": {
    "gitea": {
      "type": "stdio",
      "command": "gitea-mcp",
      "args": [],
      "env": {
        "GITEA_BASE_URL": "http://localhost:3030",
        "GITEA_TOKEN": "${GITEA_PAT_ARCHI}"
      }
    }
  }
}
```

Set `GITEA_PAT_ARCHI` (and per-seat vars) as Windows env vars or in NSSM `AppEnvironmentExtra`.

---

## 9. First-Run Checklist

```
[ ] 1.  Download gitea.exe → C:\laragon\www\bstGitea\gitea.exe
[ ] 2.  Create conf\app.ini from template (§3)
[ ] 3.  Generate SECRET_KEY and INTERNAL_TOKEN; paste into app.ini
[ ] 4.  Add hosts file entry: 127.0.0.1 gitea.bst.local
[ ] 5.  Create Laragon nginx vhost (§4); add connection_upgrade map
[ ] 6.  Reload Laragon nginx
[ ] 7.  Install NSSM service (§5, elevated shell)
[ ] 8.  Start service; verify http://gitea.bst.local loads
[ ] 9.  Create admin account via CLI (§6)
[ ] 10. Create bot accounts + bst-sa org; add bots to Owners team
[ ] 11. Generate PAT tokens; store safely (§7)
[ ] 12. Add gitea-mcp to Claude Code settings (§8)
[ ] 13. Set DISABLE_REGISTRATION = true in app.ini; restart service
[ ] 14. Verify MCP connection: list repos for bst-sa org
```

---

## 10. Out of Scope (Localhost Phase)

- Cloud deployment (PostgreSQL, VPS, TLS) — see `cloud-migration-plan.md`
- GitHub ↔ Gitea mirroring
- Gitea Actions runner
- LFS, SSO, LDAP

---

## 11. Reference

| Resource | URL |
|---|---|
| Gitea download | dl.gitea.com/gitea |
| app.ini reference | docs.gitea.com/administration/config-cheat-sheet |
| Windows service | docs.gitea.com/installation/run-as-service-in-windows |
| gitea/gitea-mcp | gitea.com/gitea/gitea-mcp |
| amonstack/gitea_mcp | npmjs.com/package/@amonstack/gitea_mcp |
| NSSM | nssm.cc |
