#Requires -Version 5.1
<#
.SYNOPSIS
    bstGitea bot account provisioning — creates 4 MAW OS bot accounts, org, and PATs.
.DESCRIPTION
    Uses the Gitea REST API against http://localhost:3030 to:
      1. Guard on GITEA_ADMIN_PASS
      2. Create 4 bot accounts with generated passwords
      3. Create the bst-sa organisation
      4. Add all 4 bots to the Owners team
      5. Generate a scoped PAT per bot (shown once — store immediately)
      6. Print a PAT storage checklist

    Idempotency: if a user or org already exists (HTTP 422) the step is skipped.
    PAT generation requires each bot's password; if a bot was pre-existing its
    PAT step is skipped with a warning — generate it manually from the Gitea UI.

    Admin creds: username=bstGitea, password from $env:GITEA_ADMIN_PASS.
.EXAMPLE
    $env:GITEA_ADMIN_PASS = 'super-secret-pass'
    .\bstGitea_create_bots.ps1
#>

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

# ── Constants ─────────────────────────────────────────────────────────────────
$BASE_URL   = 'http://localhost:3030'
$ADMIN_USER = 'bstGitea'
$ORG_NAME   = 'bst-sa'

# ── Step 1: Guard on GITEA_ADMIN_PASS ────────────────────────────────────────
if ([string]::IsNullOrEmpty($env:GITEA_ADMIN_PASS)) {
    Write-Error 'GITEA_ADMIN_PASS environment variable is not set or is empty. Aborting.'
    exit 1
}
$ADMIN_PASS = $env:GITEA_ADMIN_PASS
Write-Host '[1/6] GITEA_ADMIN_PASS is set. Proceeding.'

# ── API helper ────────────────────────────────────────────────────────────────
function Invoke-GiteaApi {
    param(
        [string]$Method,
        [string]$Path,
        [hashtable]$Body     = @{},
        [string]$AuthUser    = $ADMIN_USER,
        [string]$AuthPass    = $ADMIN_PASS
    )

    $encoded = [System.Convert]::ToBase64String(
        [System.Text.Encoding]::ASCII.GetBytes("${AuthUser}:${AuthPass}")
    )
    $headers = @{
        Authorization  = "Basic $encoded"
        'Content-Type' = 'application/json'
    }
    $uri    = "${BASE_URL}${Path}"
    $params = @{ Method = $Method; Uri = $uri; Headers = $headers; UseBasicParsing = $true }
    if ($Body.Count -gt 0) {
        $params['Body'] = ($Body | ConvertTo-Json -Compress -Depth 5)
    }
    return Invoke-RestMethod @params
}

function Get-StatusCode {
    param($Ex)
    $resp = $Ex.Exception.Response
    if ($resp -ne $null) { return [int]$resp.StatusCode }
    return 0
}

# ── Load System.Web for password generation ───────────────────────────────────
Add-Type -AssemblyName System.Web

# ── Bot definitions ───────────────────────────────────────────────────────────
$bots = @(
    [pscustomobject]@{ username = 'bst-sa-agent'; email = 'agent@bst.local'; seat = 'agent' },
    [pscustomobject]@{ username = 'bst-sa-archi'; email = 'archi@bst.local'; seat = 'archi' },
    [pscustomobject]@{ username = 'bst-sa-engin'; email = 'engin@bst.local'; seat = 'engin' },
    [pscustomobject]@{ username = 'bst-sa-rev';   email = 'rev@bst.local';   seat = 'rev'   }
)

# ── Step 2: Create bot accounts ───────────────────────────────────────────────
Write-Host '[2/6] Creating bot accounts ...'
$botPasswords = @{}   # username → generated password (only for bots created this run)

foreach ($bot in $bots) {
    $pass = [System.Web.Security.Membership]::GeneratePassword(24, 4)
    try {
        Invoke-GiteaApi -Method POST -Path '/api/v1/admin/users' -Body @{
            username             = $bot.username
            email                = $bot.email
            login_name           = $bot.username
            password             = $pass
            must_change_password = $false
            send_notify          = $false
            source_id            = 0
        } | Out-Null
        $botPasswords[$bot.username] = $pass
        Write-Host "  Created: $($bot.username)  password: $pass"
    } catch {
        if ((Get-StatusCode $_) -eq 422) {
            Write-Warning "  $($bot.username) already exists — skipping creation (PAT step will also be skipped)."
        } else {
            throw
        }
    }
}

# ── Step 3: Create org 'bst-sa' ───────────────────────────────────────────────
Write-Host '[3/6] Creating org bst-sa ...'
try {
    Invoke-GiteaApi -Method POST -Path '/api/v1/orgs' -Body @{
        username    = $ORG_NAME
        visibility  = 'private'
        description = 'bst-sa MAW OS agent organisation'
        full_name   = 'bst-sa'
    } | Out-Null
    Write-Host "  Org '$ORG_NAME' created."
} catch {
    if ((Get-StatusCode $_) -eq 422) {
        Write-Warning "  Org '$ORG_NAME' already exists — skipping."
    } else {
        throw
    }
}

# ── Step 4: Add all 4 bots to Owners team ────────────────────────────────────
Write-Host '[4/6] Adding bots to Owners team ...'
$teams = Invoke-GiteaApi -Method GET -Path "/api/v1/orgs/$ORG_NAME/teams?limit=50"
$ownersTeam = $teams | Where-Object { $_.name -eq 'Owners' } | Select-Object -First 1
if (-not $ownersTeam) {
    Write-Error "Owners team not found in org '$ORG_NAME' — cannot continue."
    exit 1
}
$teamId = $ownersTeam.id
Write-Host "  Owners team ID: $teamId"

foreach ($bot in $bots) {
    try {
        Invoke-GiteaApi -Method PUT -Path "/api/v1/teams/$teamId/members/$($bot.username)" | Out-Null
        Write-Host "  Added $($bot.username) to Owners team."
    } catch {
        Write-Warning "  Could not add $($bot.username): $($_.Exception.Message)"
    }
}

# ── Step 5: Generate PATs ─────────────────────────────────────────────────────
Write-Host ''
Write-Host '[5/6] Generating PATs ...'
Write-Host '═══════════════════════════════════════════════════════════════'
Write-Host '  STORE NOW — each token is shown exactly once'
Write-Host '═══════════════════════════════════════════════════════════════'

$pats = @{}   # username → token string

foreach ($bot in $bots) {
    if (-not $botPasswords.ContainsKey($bot.username)) {
        Write-Warning "  $($bot.username): skipped — bot was pre-existing; generate PAT via Gitea UI."
        continue
    }
    $botPass = $botPasswords[$bot.username]
    try {
        $resp = Invoke-GiteaApi -Method POST -Path "/api/v1/users/$($bot.username)/tokens" `
            -AuthUser $bot.username -AuthPass $botPass `
            -Body @{
                name   = 'bst-sa-cli'
                scopes = @('write:repository','write:issue','write:pull_request','read:user')
            }
        $token = $resp.sha1
        $pats[$bot.username] = $token
        Write-Host "  $($bot.username): $token"
    } catch {
        Write-Warning "  $($bot.username): PAT generation failed — $($_.Exception.Message)"
    }
}
Write-Host '═══════════════════════════════════════════════════════════════'

# ── Step 6: Storage checklist ─────────────────────────────────────────────────
Write-Host ''
Write-Host '[6/6] PAT STORAGE CHECKLIST  (run in WSL / Linux shell)'
Write-Host '─────────────────────────────────────────────────────────────'
foreach ($bot in $bots) {
    $seat  = $bot.seat
    $token = if ($pats.ContainsKey($bot.username)) { $pats[$bot.username] } else { '<generate-via-ui>' }
    Write-Host "  [ ] printf '%s' '$token' > /opt/bst-sa/keys/gitea-pat-$seat"
    Write-Host "      chmod 600 /opt/bst-sa/keys/gitea-pat-$seat"
}
Write-Host ''
Write-Host '  [ ] Verify keys directory permissions: ls -la /opt/bst-sa/keys/'
Write-Host '  [ ] Update MCP server config to point gitea-mcp at http://localhost:3030'
Write-Host '        and set the token for each agent seat'
Write-Host '  [ ] Smoke-test: MCP get_file_contents, create_branch, create_pull_request'
Write-Host '─────────────────────────────────────────────────────────────'
Write-Host ''
Write-Host 'Done.'
