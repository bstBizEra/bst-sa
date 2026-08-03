#Requires -Version 5.1
<#
.SYNOPSIS
    Respawn wrapper for a BST-SA agent seat — Windows counterpart of
    respawn-agent.sh.

.DESCRIPTION
    Launches `claude --continue` for a seat, ensuring `uv` is reachable first.

    The .sh version prepends a fixed WSL path
    (/opt/bst_Intel_VC/.venv_hub/bin) because that host keeps uv in another
    project's venv hub. There is no equivalent well-known location on Windows,
    so this resolves uv in the order a Windows install actually produces:

      1. BST_UV_BIN            — explicit operator override, if set
      2. uv already on PATH    — winget / scoop / the standalone installer
      3. %USERPROFILE%\.local\bin — the standalone installer's default

    Missing uv is reported, not worked around. The agent inherits its
    interpreter from uv, so launching without it produces a session that fails
    later and more confusingly than a refusal here would.

    Arguments are forwarded verbatim to `claude`.

.EXAMPLE
    pwsh -File scripts/respawn-agent.ps1
    pwsh -File scripts/respawn-agent.ps1 --model opus

.NOTES
    The mission transport is a separate concern — see
    BST_MAW_TRANSPORT in bst_coffee.maw.orchestrator.make_dispatcher.
    A Windows seat wants BST_MAW_TRANSPORT=subprocess (its default there),
    because tmux has no Windows build.
#>

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

function Test-UvIn {
    <#
        True if $Directory holds a uv executable. Never throws — Join-Path and
        Test-Path both raise under $ErrorActionPreference='Stop' when the path
        names a drive that is not mounted (a disconnected network home is the
        realistic case), and a probe that aborts the launcher is worse than a
        probe that simply says "not here" and lets the next candidate run.
    #>
    param([string] $Directory)
    if ([string]::IsNullOrWhiteSpace($Directory)) { return $false }
    try {
        foreach ($leaf in @('uv.exe', 'uv')) {
            if (Test-Path -LiteralPath (Join-Path $Directory $leaf) -PathType Leaf) {
                return $true
            }
        }
        return $false
    } catch {
        return $false
    }
}

function Resolve-UvDirectory {
    <#
        Returns the directory holding uv, or $null.
    #>
    if ($env:BST_UV_BIN) {
        if (Test-UvIn $env:BST_UV_BIN) {
            return $env:BST_UV_BIN
        }
        Write-Warning "BST_UV_BIN is set to '$($env:BST_UV_BIN)' but holds no uv — ignoring."
    }

    $onPath = Get-Command uv -ErrorAction SilentlyContinue
    if ($onPath) {
        return (Split-Path -Parent $onPath.Source)
    }

    if ($env:USERPROFILE) {
        try {
            $installerDefault = Join-Path $env:USERPROFILE '.local\bin'
        } catch {
            return $null
        }
        if (Test-UvIn $installerDefault) {
            return $installerDefault
        }
    }

    return $null
}

$uvDir = Resolve-UvDirectory
if (-not $uvDir) {
    [Console]::Error.WriteLine(
        'respawn-agent: uv not found (tried BST_UV_BIN, PATH, ' +
        "$env:USERPROFILE\.local\bin). Install uv or set BST_UV_BIN."
    )
    exit 1
}

# Prepend rather than replace: the seat still needs the rest of its PATH (git,
# gh, the shims) and clobbering it would break more than it fixes.
if (":$env:PATH:" -notlike "*;$uvDir;*") {
    $env:PATH = "$uvDir;$env:PATH"
}

$claude = Get-Command claude -ErrorAction SilentlyContinue
if (-not $claude) {
    [Console]::Error.WriteLine('respawn-agent: claude not found on PATH.')
    exit 1
}

& $claude.Source --continue @args
exit $LASTEXITCODE
