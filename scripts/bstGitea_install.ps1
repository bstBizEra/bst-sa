#Requires -Version 5.1
<#
.SYNOPSIS
    bstGitea localhost setup — installs Gitea under Laragon on Windows.
.DESCRIPTION
    Downloads the Gitea Windows binary, creates the directory structure,
    writes conf/app.ini, creates the admin user via Gitea CLI, and prints
    the NSSM service registration commands for an operator admin shell.

    Prerequisites: Laragon at C:\laragon, internet access, NSSM on PATH,
    PowerShell 5.1+.

    Admin password is NEVER hardcoded. Supply via GITEA_ADMIN_PASS env var.
.EXAMPLE
    $env:GITEA_ADMIN_PASS = 'your-password-here'
    .\bstGitea_install.ps1
#>

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

# ── Constants ─────────────────────────────────────────────────────────────────
$INSTALL_ROOT = 'C:\laragon\www\bstGitea'
$PORT         = 3030
$DOMAIN       = 'gitea.bst.local'
$ADMIN_USER   = 'bstGitea'
$ADMIN_EMAIL  = 'devops@bizera.la'
$FALLBACK_VER = '1.26.4'

# ── Step 1: Guard on GITEA_ADMIN_PASS ────────────────────────────────────────
if ([string]::IsNullOrEmpty($env:GITEA_ADMIN_PASS)) {
    Write-Error 'GITEA_ADMIN_PASS is not set. Aborting.'
    exit 1
}
Write-Host '[1/8] GITEA_ADMIN_PASS is set.'

# ── Step 2: Create directory structure ───────────────────────────────────────
Write-Host '[2/8] Creating directories...'
foreach ($sub in 'conf', 'data', 'data\repositories', 'log', 'custom') {
    $dir = Join-Path $INSTALL_ROOT $sub
    if (-not (Test-Path $dir)) {
        New-Item -ItemType Directory -Path $dir -Force | Out-Null
        Write-Host "  Created: $dir"
    } else {
        Write-Host "  Exists:  $dir"
    }
}

# ── Step 3: Download Gitea binary ────────────────────────────────────────────
Write-Host '[3/8] Resolving Gitea version...'
$giteaExe = Join-Path $INSTALL_ROOT 'gitea.exe'

if (Test-Path $giteaExe) {
    Write-Host "  gitea.exe already present — skipping download. Delete to upgrade."
} else {
    $version = $FALLBACK_VER
    try {
        $api     = 'https://api.github.com/repos/go-gitea/gitea/releases/latest'
        $release = Invoke-RestMethod -Uri $api -Headers @{ 'User-Agent' = 'bstGitea-install/1.0' } -UseBasicParsing
        $version = $release.tag_name.TrimStart('v')
        Write-Host "  Latest release: $version"
    } catch {
        Write-Warning "  GitHub API unavailable. Falling back to $FALLBACK_VER."
    }
    $url = "https://dl.gitea.com/gitea/$version/gitea-$version-windows-4.0-amd64.exe"
    Write-Host "  Downloading $url ..."
    Invoke-WebRequest -Uri $url -OutFile $giteaExe -UseBasicParsing
    Write-Host "  Saved to $giteaExe"
}

# ── Step 4: Write conf/app.ini ───────────────────────────────────────────────
Write-Host '[4/8] Writing conf/app.ini...'
$appIni   = Join-Path $INSTALL_ROOT 'conf\app.ini'
$dbPath   = Join-Path $INSTALL_ROOT 'data\gitea.db'
$logPath  = Join-Path $INSTALL_ROOT 'log'
$repoRoot = Join-Path $INSTALL_ROOT 'data\repositories'

# Generate secrets at install time (never committed)
$secretKey     = ((New-Guid).ToString('N') + (New-Guid).ToString('N'))
$internalToken = ((New-Guid).ToString('N') + (New-Guid).ToString('N'))

$iniContent = @"
APP_NAME = bstGitea
RUN_MODE = prod

[server]
HTTP_ADDR   = 127.0.0.1
HTTP_PORT   = $PORT
ROOT_URL    = http://$DOMAIN/
DOMAIN      = $DOMAIN
PROTOCOL    = http
DISABLE_SSH = true

[database]
DB_TYPE = sqlite3
PATH    = $dbPath

[repository]
ROOT = $repoRoot

[log]
ROOT_PATH = $logPath
MODE      = file
LEVEL     = info

[security]
INSTALL_LOCK   = true
SECRET_KEY     = $secretKey
INTERNAL_TOKEN = $internalToken

[service]
DISABLE_REGISTRATION       = false
REQUIRE_SIGNIN_VIEW        = false
ENABLE_NOTIFY_MAIL         = false
DEFAULT_KEEP_EMAIL_PRIVATE = false

[picture]
DISABLE_GRAVATAR = true
"@

Set-Content -Path $appIni -Value $iniContent -Encoding UTF8
Write-Host "  Written: $appIni"

# ── Step 5: Print nginx vhost snippet ────────────────────────────────────────
Write-Host ''
Write-Host "[5/8] nginx vhost — save as C:\laragon\etc\nginx\sites-enabled\$DOMAIN.conf"
Write-Host '─' * 70
Write-Host @"
server {
    listen      80;
    server_name $DOMAIN;
    client_max_body_size 128m;
    location / {
        proxy_pass         http://127.0.0.1:$PORT;
        proxy_http_version 1.1;
        proxy_set_header   Host              `$host;
        proxy_set_header   X-Real-IP         `$remote_addr;
        proxy_set_header   X-Forwarded-For   `$proxy_add_x_forwarded_for;
        proxy_set_header   Upgrade           `$http_upgrade;
        proxy_set_header   Connection        `$connection_upgrade;
    }
}
# Also ensure nginx.conf http{} block has the upgrade map:
# map `$http_upgrade `$connection_upgrade { default upgrade; '' close; }
"@
Write-Host '─' * 70

# ── Step 6: Create admin user ────────────────────────────────────────────────
Write-Host ''
Write-Host '[6/8] Creating Gitea admin user...'
Push-Location $INSTALL_ROOT
try {
    & .\gitea.exe --work-path '.' admin user create `
        --admin `
        --username $ADMIN_USER `
        --password $env:GITEA_ADMIN_PASS `
        --email    $ADMIN_EMAIL `
        --must-change-password=false
    if ($LASTEXITCODE -ne 0) { throw "exit $LASTEXITCODE" }
    Write-Host "  Admin '$ADMIN_USER' ($ADMIN_EMAIL) created."
} catch {
    Write-Warning "  Admin creation failed: $($_.Exception.Message)"
    Write-Warning "  Manual: cd $INSTALL_ROOT; .\gitea.exe admin user create --admin --username $ADMIN_USER --email $ADMIN_EMAIL --password <pass>"
} finally {
    Pop-Location
}

# ── Step 7: NSSM service commands ────────────────────────────────────────────
Write-Host ''
Write-Host ('=' * 70)
Write-Host '[7/8] Run in ADMIN PowerShell to register Windows service:'
Write-Host ''
Write-Host "  nssm install bstGitea '$giteaExe' web"
Write-Host "  nssm set bstGitea AppDirectory '$INSTALL_ROOT'"
Write-Host "  nssm set bstGitea Start SERVICE_AUTO_START"
Write-Host "  nssm start bstGitea"
Write-Host "  nssm status bstGitea"
Write-Host ('=' * 70)

# ── Step 8: Post-install checklist ───────────────────────────────────────────
Write-Host ''
Write-Host ('=' * 70)
Write-Host '[8/8] POST-INSTALL CHECKLIST'
Write-Host ('=' * 70)
Write-Host "  [ ] Add to hosts file (admin): 127.0.0.1  $DOMAIN"
Write-Host '  [ ] Add nginx vhost (step 5); reload Laragon nginx'
Write-Host "  [ ] Browse http://$DOMAIN/ — verify login page"
Write-Host '  [ ] Create bot accounts: bst-sa-archi, bst-sa-engin, bst-sa-rev, bst-sa-agent'
Write-Host '  [ ] Generate PAT per bot; store in /opt/bst-sa/keys/ (WSL) or Windows Credential Manager'
Write-Host '  [ ] Update Claude Code MCP config with GITEA_BASE_URL + token'
Write-Host '  [ ] Set DISABLE_REGISTRATION=true in app.ini; restart service'
Write-Host ''
Write-Host 'Done. Service registration (step 7) requires an admin shell.'
