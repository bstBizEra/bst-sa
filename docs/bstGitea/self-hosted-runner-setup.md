# GitHub Actions Self-Hosted Runner — Setup Guide

**Status:** Operational  
**Date:** 2026-06-27  
**Author:** ARCHI (agent-1)  
**ADR ref:** ADR-0007 §Implementation — Short-term (CI billing resilience)  
**Target repo:** `bstBizEra/bst-sa`  
**Estimated setup time:** 15 minutes

---

## Overview

The CI workflow already supports self-hosted runners via the variable-driven
`runs-on` field (merged in PR #374):

```yaml
runs-on: ${{ vars.CI_RUNNER || 'ubuntu-latest' }}
```

Setting the `CI_RUNNER` Actions variable to `self-hosted` activates this runner
with **zero code change**. Clearing it reverts to `ubuntu-latest` instantly.

---

## 1. Prerequisites

### 1a. WSL2 environment

The runner runs inside WSL2 on the dev host. Confirm:

```bash
# In WSL2:
uname -r          # should contain 'microsoft' or 'WSL2'
lsb_release -a    # Ubuntu 22.04+ recommended (has systemd support)
```

**Systemd in WSL2** (required for step 3 — service install):

```bash
# Check if systemd is running:
systemctl --version 2>/dev/null && echo "systemd OK" || echo "systemd NOT running"
```

If systemd is not running, enable it:

```ini
# Add to /etc/wsl.conf (create if absent), then: wsl --shutdown && reopen WSL
[boot]
systemd=true
```

After `wsl --shutdown`, reopen WSL and re-verify with `systemctl --version`.

### 1b. GitHub PAT

A personal access token (PAT) is required to call the GitHub API for the
runner registration token. Scope needed:

| PAT scope | Why |
|---|---|
| `repo` | Read/write access to `bstBizEra/bst-sa` runner registration endpoint |

Create at: `github.com → Settings → Developer settings → Personal access tokens → Tokens (classic)` → tick **repo**.

Store the PAT for this session:

```bash
export GH_REG_PAT="<your-PAT>"
```

### 1c. Dependencies

```bash
# curl and jq are needed for the registration token call
sudo apt-get install -y curl jq tar

# Docker is optional — only needed if CI jobs use Docker containers/services
# docker --version   # skip if not using Docker-based jobs
```

---

## 2. Runner Registration

### 2a. Get the runner registration token

Registration tokens expire after **1 hour**. Run this immediately before `config.sh`.

```bash
REG_TOKEN=$(curl -s -X POST \
  -H "Authorization: token $GH_REG_PAT" \
  -H "Accept: application/vnd.github+json" \
  https://api.github.com/repos/bstBizEra/bst-sa/actions/runners/registration-token \
  | jq -r '.token')

echo "Token: $REG_TOKEN"   # confirm non-empty before proceeding
```

### 2b. Download the actions-runner

Fetch the latest release version, then download the linux-x64 tarball:

```bash
# Get latest version tag (e.g. "2.317.0")
RUNNER_VERSION=$(curl -s \
  -H "Accept: application/vnd.github+json" \
  https://api.github.com/repos/actions/runner/releases/latest \
  | jq -r '.tag_name' | sed 's/^v//')

echo "Latest runner version: $RUNNER_VERSION"

# Download
mkdir -p ~/actions-runner && cd ~/actions-runner
curl -sL \
  "https://github.com/actions/runner/releases/download/v${RUNNER_VERSION}/actions-runner-linux-x64-${RUNNER_VERSION}.tar.gz" \
  -o actions-runner-linux-x64.tar.gz

tar xzf actions-runner-linux-x64.tar.gz
```

Verify the download:

```bash
./run.sh --version   # should print the version string and exit
```

### 2c. Configure the runner

```bash
# Still inside ~/actions-runner
./config.sh \
  --url   https://github.com/bstBizEra/bst-sa \
  --token "$REG_TOKEN" \
  --name  bst-dev-runner \
  --labels self-hosted,linux,bst-sa \
  --work  _work \
  --unattended
```

**Flag reference:**

| Flag | Value | Why |
|---|---|---|
| `--url` | `https://github.com/bstBizEra/bst-sa` | Scopes the runner to this repo only |
| `--token` | `$REG_TOKEN` from step 2a | One-time registration token |
| `--name` | `bst-dev-runner` | Display name in GitHub Actions UI |
| `--labels` | `self-hosted,linux,bst-sa` | Matched by `runs-on: self-hosted` (the default label) |
| `--work` | `_work` | Runner work directory (relative to `~/actions-runner`) |
| `--unattended` | _(flag)_ | Non-interactive; accepts defaults for all prompts |

Successful output ends with: `Runner successfully added`.

Confirm registration in GitHub:  
`github.com/bstBizEra/bst-sa → Settings → Actions → Runners`  
Status should show **Idle** (or **Offline** until the runner starts in step 3).

---

## 3. systemd Service (Survive Reboots)

```bash
cd ~/actions-runner

# Install the systemd unit (requires sudo)
sudo ./svc.sh install

# Start the service
sudo ./svc.sh start

# Confirm running
sudo ./svc.sh status
```

Expected output from `status`: `active (running)`.

The service name is `actions.runner.bstBizEra-bst-sa.bst-dev-runner`. Useful commands:

```bash
# Check logs
sudo journalctl -u actions.runner.bstBizEra-bst-sa.bst-dev-runner -f

# Stop / restart
sudo ./svc.sh stop
sudo ./svc.sh start

# Remove service (before re-registering or decommissioning)
sudo ./svc.sh uninstall
```

---

## 4. Activation

Set the `CI_RUNNER` Actions variable in the GitHub UI — **no code change required**.

**Steps:**

1. `github.com/bstBizEra/bst-sa → Settings → Secrets and variables → Actions → Variables tab`
2. Click **New repository variable**
3. Name: `CI_RUNNER`  
   Value: `self-hosted`
4. Save

The next workflow run will pick up `runs-on: self-hosted` automatically.

**Via `gh` CLI** (alternative):

```bash
gh variable set CI_RUNNER --body "self-hosted" --repo bstBizEra/bst-sa
```

---

## 5. Verification

Push any commit to any branch (or re-run the latest workflow):

```bash
# Trigger a no-op run to test:
git commit --allow-empty -m "ci: verify self-hosted runner"
git push
```

Then check:

1. `github.com/bstBizEra/bst-sa → Actions → <latest run>`
2. Expand the job step header — it should show **Runs on: bst-dev-runner**
3. Runner status at `Settings → Actions → Runners` changes from **Idle → Active** during the run

**Confirm via gh CLI:**

```bash
gh run list --repo bstBizEra/bst-sa --limit 1
gh run view <RUN_ID> --repo bstBizEra/bst-sa
# Look for: "runner_name": "bst-dev-runner"
```

---

## 6. Rollback

To revert to GitHub-hosted `ubuntu-latest` with zero code change:

**Via GitHub UI:**

1. `Settings → Secrets and variables → Actions → Variables`
2. Delete `CI_RUNNER` variable (or set value to `ubuntu-latest`)

**Via `gh` CLI:**

```bash
gh variable delete CI_RUNNER --repo bstBizEra/bst-sa
# Next run immediately picks up the || 'ubuntu-latest' fallback
```

The runner registration in GitHub is unaffected — it remains registered and
Idle, ready to be re-activated by setting `CI_RUNNER=self-hosted` again.
To fully decommission, see §7.4.

---

## 7. Troubleshooting

### 7.1 Runner shows Offline in GitHub UI

The runner process is not running. Check:

```bash
# Is the service up?
sudo ./svc.sh status

# If stopped, check why:
sudo journalctl -u actions.runner.bstBizEra-bst-sa.bst-dev-runner --since "10 minutes ago"

# Common cause: WSL was suspended (see §7.3)
# Restart:
sudo ./svc.sh start
```

Check `_diag/` for detailed runner logs:

```bash
ls -lt ~/actions-runner/_diag/
# Most recent Worker_*.log and Runner_*.log files
ls ~/actions-runner/_diag/ | grep '^Runner_' | tail -1 | xargs -I{} tail -100 ~/actions-runner/_diag/{}
```

### 7.2 Job queued but not picked up

**Runner busy:** The runner is already executing another job. By default,
each runner handles one job at a time.

```bash
# Check for running runner processes:
ps aux | grep Runner.Worker
```

Options:
- Wait for the current job to complete (most common fix)
- Register a second runner instance (repeat §2 with `--name bst-dev-runner-2`)
- Configure a second runner or increase concurrent job slots in GitHub Settings

**Token expired during registration:** Registration tokens expire after 1 hour.
If `config.sh` was run more than 1 hour after step 2a, re-run step 2a for a
fresh token, then re-run `config.sh` (no need to uninstall first for a
fresh registration).

### 7.3 WSL suspends and kills the runner

WSL2 suspends when the Windows host has no active WSL processes. This kills the
runner service even though systemd registered it.

**Fix: WSL keepalive systemd service**

Create a unit that keeps WSL alive indefinitely:

```bash
sudo tee /etc/systemd/system/wsl-keepalive.service > /dev/null <<'EOF'
[Unit]
Description=WSL keepalive — prevent WSL auto-suspend
After=network.target

[Service]
Type=simple
ExecStart=/bin/sleep infinity
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable wsl-keepalive
sudo systemctl start wsl-keepalive
sudo systemctl status wsl-keepalive
```

Verify WSL stays alive after Windows lock: lock the screen, wait 5 minutes,
unlock, then check `sudo ./svc.sh status` — should still show `active (running)`.

**Alternative (Windows Task Scheduler):** Run a scheduled task every 5 minutes
that executes `wsl echo keepalive` — achieves the same effect without
modifying WSL.

```powershell
# PowerShell (run as Administrator on Windows host)
$action  = New-ScheduledTaskAction -Execute "wsl.exe" -Argument "echo keepalive"
$trigger = New-ScheduledTaskTrigger -RepetitionInterval (New-TimeSpan -Minutes 5) -Once -At (Get-Date)
Register-ScheduledTask -TaskName "WSL-Keepalive" -Action $action -Trigger $trigger `
    -RunLevel Highest -Force
```

### 7.4 Decommission / re-register

```bash
cd ~/actions-runner

# Stop and remove the systemd service
sudo ./svc.sh stop
sudo ./svc.sh uninstall

# Remove the runner from GitHub
./config.sh remove --token "$(curl -s -X POST \
  -H "Authorization: token $GH_REG_PAT" \
  -H "Accept: application/vnd.github+json" \
  https://api.github.com/repos/bstBizEra/bst-sa/actions/runners/registration-token \
  | jq -r '.token')"

# Optionally delete the runner directory
rm -rf ~/actions-runner
```

Then start again from §2 to re-register with a new name or updated labels.

---

## 8. Quick Reference

```
Setup (one-time, ~15 min):
  §2a  → get registration token (expires 1h)
  §2b  → download actions-runner tarball
  §2c  → ./config.sh --name bst-dev-runner --labels self-hosted,linux,bst-sa
  §3   → sudo ./svc.sh install && sudo ./svc.sh start
  §7.3 → wsl-keepalive.service (prevent WSL suspend)

Activate:
  gh variable set CI_RUNNER --body "self-hosted" --repo bstBizEra/bst-sa

Rollback:
  gh variable delete CI_RUNNER --repo bstBizEra/bst-sa

Diagnose offline runner:
  sudo ./svc.sh status
  sudo journalctl -u actions.runner.bstBizEra-bst-sa.bst-dev-runner -n 50
  ls ~/actions-runner/_diag/ | grep '^Runner_' | tail -1 | xargs -I{} tail -100 ~/actions-runner/_diag/{}
```
