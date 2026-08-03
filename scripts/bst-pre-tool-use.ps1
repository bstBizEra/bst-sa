#Requires -Version 5.1
<#
.SYNOPSIS
    BST-SA PreToolUse gate — Windows counterpart of bst-pre-tool-use.sh.

.DESCRIPTION
    Invoked by Claude Code before every tool call. Reads PreToolUse JSON from
    stdin; exits 0 (allow) or 2 (block / DENY). Requires BST_MANIFEST_PATH and
    BST_OPERATOR_PUBKEY_PATH in the environment.

    This is a launcher, not a gate: every authorization decision is made by
    bst_coffee.l0.hook_gate, which is shared verbatim with POSIX. The only job
    here is to resolve a working interpreter and hand off — and to fail CLOSED
    if it cannot.

    Fail-closed interpreter resolution (mirrors issue #139 on the .sh side):
    under a fenced pane `uv` may be off PATH. A bare `uv ...` that dies with a
    "command not found" style status is NOT 2, and Claude Code treats any
    non-2 hook exit as non-blocking — the gate would fail OPEN. So we resolve
    via the chain uv -> project .venv\Scripts\python.exe -> python, and if NONE
    resolves we DENY (exit 2) loudly.

    Hardening (mirrors issue #144): `Get-Command uv` only proves the LAUNCHER
    exists. If uv is present but its managed Python is missing or corrupt,
    `uv run ...` exits non-2 — failing OPEN again through a different trigger.
    So the uv branch runs the same cheap pre-flight probe as the .sh side
    (`uv run python -c ''`) proving a Python actually launches, and falls
    through to the next candidate when it does not.

.NOTES
    Exit codes are the contract: 0 = allow, 2 = block. Never let any other
    status escape, because every other status re-opens the gate.
#>

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

# Read the whole PreToolUse payload from stdin before spawning anything, so a
# failure to launch cannot consume it. -Raw keeps the JSON intact.
$payload = [Console]::In.ReadToEnd()

# Resolve the project venv python relative to this script (scripts/ -> repo root).
# The interpreter lives in a different place per platform, and PowerShell 7 also
# runs on Linux — hardcoding the Windows layout would silently disable this
# candidate everywhere else, leaving the chain one link shorter than it reads.
# DirectorySeparatorChar rather than $IsWindows: the latter is undefined under
# Windows PowerShell 5.1, which Set-StrictMode would then turn into a throw.
$repoRoot = Split-Path -Parent $PSScriptRoot
$onWindows = ($PSVersionTable.PSEdition -eq 'Desktop') -or
             ([System.IO.Path]::DirectorySeparatorChar -eq '\')
$venvPython = if ($onWindows) {
    Join-Path $repoRoot '.venv\Scripts\python.exe'
} else {
    Join-Path $repoRoot '.venv/bin/python'
}

$module = @('-m', 'bst_coffee.l0.hook_gate')

# The probe imports the GATE, not merely a Python. Proving that an interpreter
# launches is not the same as proving it can run the gate: a bare `python` from
# outside the project starts fine and then dies with ModuleNotFoundError, exit 1
# — and Claude Code treats every non-2 hook exit as non-blocking, so that
# "working" interpreter would fail the gate OPEN. A candidate that cannot import
# the gate is not a candidate.
$probe = 'import bst_coffee.l0.hook_gate'

function Test-GateImport {
    <#
        True only if $Exe (with any $Prefix args) can import the gate module.
        Every stream is redirected to $null, so nothing this runs can leak into
        the caller's pipeline — the function returns a bool and only a bool.
    #>
    param(
        [Parameter(Mandatory)][string] $Exe,
        [string[]] $Prefix = @()
    )
    try {
        & $Exe @Prefix -c $probe *> $null
        return ($LASTEXITCODE -eq 0)
    } catch {
        # A throwing probe is a failing probe — fall through, never abort.
        return $false
    }
}

# The invocations below are deliberately NOT wrapped in a function. A function
# would have to return the exit code through the pipeline, and the child's own
# stdout travels that same pipeline — the two would merge and the caller would
# read the gate's console output as if it were an exit status. Calling inline
# lets the child's stdout/stderr flow straight to this process's streams and
# leaves $LASTEXITCODE holding the one value that is the contract.

# Candidate 1: uv.
$uv = Get-Command uv -ErrorAction SilentlyContinue
if ($uv -and (Test-GateImport -Exe $uv.Source -Prefix @('run', 'python'))) {
    $payload | & $uv.Source run python @module @args
    exit $LASTEXITCODE
}

# Candidate 2: the project virtualenv interpreter.
if ((Test-Path -LiteralPath $venvPython -PathType Leaf) -and
    (Test-GateImport -Exe $venvPython)) {
    $payload | & $venvPython @module @args
    exit $LASTEXITCODE
}

# Candidate 3: whatever `python` resolves to on PATH.
$py = Get-Command python -ErrorAction SilentlyContinue
if ($py -and (Test-GateImport -Exe $py.Source)) {
    $payload | & $py.Source @module @args
    exit $LASTEXITCODE
}

# No interpreter resolved — fail CLOSED. Exit 2 so Claude Code blocks the tool
# call; never exit 1 or 127, which would let the call proceed unenforced.
[Console]::Error.WriteLine(
    'bst-pre-tool-use: no Python interpreter can import the gate ' +
    "(tried uv, $venvPython, python) — DENY"
)
exit 2
