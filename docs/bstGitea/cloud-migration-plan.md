# bstGitea Cloud Migration Plan

**Target domain:** git.bizera.la  
**Contact email:** devops@bizera.la  
**Current state:** Gitea on localhost, SQLite backend  
**Target state:** Gitea on cloud VPS, PostgreSQL 15 backend, TLS via Let's Encrypt

---

## 1. Provider Comparison

| Provider | Plan | vCPU | RAM | Storage | Price | Notes |
|---|---|---|---|---|---|---|
| **Hetzner** | CX21 | 2 | 4 GB | 40 GB NVMe | ~€5/mo | Best value; EU datacenters |
| DigitalOcean | Basic | 1 | 1 GB | 25 GB SSD | $6/mo | 1 GB RAM tight for PG + Gitea |
| Vultr | Cloud Compute | 1 | 1 GB | 25 GB NVMe | $6/mo | Similar to DO; RAM marginal |

**Recommendation: Hetzner CX21.** 2 vCPU + 4 GB RAM at ~€5/mo. Gitea idle ~200 MB; PostgreSQL 15 light-load ~300–500 MB. On a 1 GB plan, OS + PG + Gitea + nginx leaves ≤200 MB headroom — causes swap on any spike (webhook fan-out, large push, LFS). Hetzner 4 GB runs all services comfortably. NVMe-backed storage makes pack-file operations and PG WAL writes faster.

---

## 2. Export from Localhost

```bash
# Stop Gitea for consistent dump
sudo systemctl stop gitea

# Full dump (repos + config + DB + attachments)
sudo -u git gitea admin dump \
  --config /etc/gitea/app.ini \
  --work-path /var/lib/gitea \
  --file /tmp/gitea-dump-$(date +%s).zip \
  --type zip

# Cross-DB dump (JSON — required for SQLite → PostgreSQL)
sudo -u git gitea dump-db \
  --config /etc/gitea/app.ini \
  --type json \
  --output /tmp/gitea-db.json

sudo systemctl start gitea
```

> `gitea-dump-*.zip` contains `gitea-db.sql` (SQLite-flavored SQL, NOT directly loadable into PG). Use `gitea-db.json` for the database migration step.

```bash
# Transfer to VPS
scp /tmp/gitea-dump-*.zip devops@<VPS_IP>:/tmp/
scp /tmp/gitea-db.json    devops@<VPS_IP>:/tmp/
```

---

## 3. VPS Setup (Ubuntu 22.04)

```bash
apt update && apt upgrade -y
apt install -y git wget curl unzip nginx certbot python3-certbot-nginx postgresql-15 postgresql-client-15

# Gitea OS user
adduser --system --shell /bin/bash --group --home /home/git git

# Gitea binary — must match localhost version (verify with: .\gitea.exe --version)
GITEA_VERSION="1.26.4"  # update if localhost binary version changes
wget -O /usr/local/bin/gitea \
  "https://dl.gitea.com/gitea/${GITEA_VERSION}/gitea-${GITEA_VERSION}-linux-amd64"
chmod +x /usr/local/bin/gitea

# Directory layout
mkdir -p /etc/gitea /var/lib/gitea/{custom,data,log,repos}
chown -R git:git /var/lib/gitea /etc/gitea
chmod 750 /var/lib/gitea
chmod 770 /etc/gitea

# systemd service
cat > /etc/systemd/system/gitea.service <<'EOF'
[Unit]
Description=Gitea
After=network.target postgresql.service

[Service]
Type=simple
User=git
Group=git
WorkingDirectory=/var/lib/gitea
ExecStart=/usr/local/bin/gitea web --config /etc/gitea/app.ini
Restart=always
RestartSec=2s
Environment=USER=git HOME=/home/git GITEA_WORK_DIR=/var/lib/gitea

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
```

**nginx (pre-TLS, for certbot HTTP-01):**

```nginx
# /etc/nginx/sites-available/gitea
server {
    listen 80;
    server_name git.bizera.la;
    location / {
        proxy_pass         http://127.0.0.1:3000;
        proxy_set_header   Host              $host;
        proxy_set_header   X-Real-IP         $remote_addr;
        proxy_set_header   X-Forwarded-For   $proxy_add_x_forwarded_for;
        proxy_set_header   X-Forwarded-Proto $scheme;
        client_max_body_size 512m;
    }
}
```

```bash
ln -s /etc/nginx/sites-available/gitea /etc/nginx/sites-enabled/gitea
nginx -t && systemctl reload nginx
```

---

## 4. Database: SQLite → PostgreSQL

```bash
sudo -u postgres psql <<'SQL'
CREATE USER gitea WITH PASSWORD 'CHANGE_ME_STRONG_PASSWORD';
CREATE DATABASE gitea OWNER gitea ENCODING 'UTF8'
    LC_COLLATE 'en_US.UTF-8' LC_CTYPE 'en_US.UTF-8' TEMPLATE template0;
\q
SQL

# Verify
psql -h 127.0.0.1 -U gitea -d gitea -c '\conninfo'
```

Data migration happens in §5 via `gitea restore-db`.

---

## 5. Restore Procedure

### 5a. Unpack files

```bash
cd /tmp && unzip gitea-dump-*.zip -d gitea-restore
rsync -a gitea-restore/repos/ /var/lib/gitea/repos/
rsync -a gitea-restore/data/  /var/lib/gitea/data/
rsync -a gitea-restore/custom/ /var/lib/gitea/custom/
chown -R git:git /var/lib/gitea
```

### 5b. Configure `/etc/gitea/app.ini`

Start from the exported `app.ini`, update `[database]` and `[server]`:

```ini
[database]
DB_TYPE  = postgres
HOST     = 127.0.0.1:5432
NAME     = gitea
USER     = gitea
PASSWD   = CHANGE_ME_STRONG_PASSWORD
SSL_MODE = disable

[server]
DOMAIN        = git.bizera.la
HTTP_PORT     = 3000
ROOT_URL      = https://git.bizera.la/
SSH_DOMAIN    = git.bizera.la
SSH_PORT      = 22
APP_DATA_PATH = /var/lib/gitea/data
```

```bash
chown git:git /etc/gitea/app.ini && chmod 640 /etc/gitea/app.ini
```

### 5c. Restore DB from JSON

```bash
sudo -u git gitea restore-db \
  --config /etc/gitea/app.ini \
  --input /tmp/gitea-db.json
```

### 5d. Run migrations + start

```bash
sudo -u git gitea migrate --config /etc/gitea/app.ini
sudo -u git gitea admin user list --config /etc/gitea/app.ini   # smoke test
systemctl enable gitea && systemctl start gitea
```

---

## 6. DNS Configuration

| Type | Name | Value | TTL |
|---|---|---|---|
| A | `git` | `<VPS_IP>` | 300 (raise to 3600 after stable) |

```bash
# Must resolve before certbot
dig +short git.bizera.la A
```

---

## 7. TLS — Let's Encrypt

```bash
certbot --nginx -d git.bizera.la \
  --email devops@bizera.la \
  --agree-tos \
  --non-interactive

certbot renew --dry-run
```

Verify: `curl -I https://git.bizera.la` → `HTTP/2 200`.

---

## 8. Bot PAT Rotation

All localhost PATs are invalid on cloud (different `SECRET_KEY`). Rotate before pointing automation at new host.

```bash
curl -s -X POST https://git.bizera.la/api/v1/users/<bot-user>/tokens \
  -H "Content-Type: application/json" \
  -u "<bot-user>:<bot-password>" \
  -d '{"name": "bst-agent-cloud", "scopes": ["read:user", "write:repository", "write:issue", "write:pull_request"]}' | jq .sha1
```

**Per bot:** generate new token → copy immediately → revoke old localhost token → update `keys/` + `.env`.

---

## 9. Update Claude Code MCP Config

```json
{
  "mcpServers": {
    "gitea": {
      "env": {
        "GITEA_BASE_URL": "https://git.bizera.la",
        "GITEA_TOKEN": "<new-PAT-from-§8>"
      }
    }
  }
}
```

Verify:
```bash
curl -s -H "Authorization: token $GITEA_TOKEN" \
  "$GITEA_BASE_URL/api/v1/repos/search?limit=5" | jq '.[].full_name'
```

---

## 10. Post-Migration Checklist

### Functional
- [ ] `https://git.bizera.la` loads; TLS cert valid
- [ ] SSH clone: `git clone git@git.bizera.la:<owner>/<repo>.git`
- [ ] HTTPS clone: `git clone https://git.bizera.la/<owner>/<repo>.git`
- [ ] All repos present with correct history
- [ ] Issues, PRs, attachments restored (spot-check 3 repos)
- [ ] `certbot renew --dry-run` succeeds

### Security
- [ ] All bot PATs rotated; old localhost PATs revoked
- [ ] `app.ini` permissions: `640 git:git`
- [ ] `DISABLE_REGISTRATION = true` in `[service]`
- [ ] VPS firewall: allow 80/443 from all, 22 from known IPs only

### Automation
- [ ] `GITEA_BASE_URL` updated in MCP config for all agent seats
- [ ] `GITEA_TOKEN` updated in credential broker (`/opt/bst-sa/keys/`)
- [ ] certbot renewal timer active: `systemctl list-timers | grep certbot`

### Cleanup (after 72 h soak)
- [ ] Localhost Gitea stopped and disabled
- [ ] Localhost data backed up to cold storage (30-day retention)
- [ ] DNS TTL raised to 3600
- [ ] This document updated with actual VPS IP and migration date
