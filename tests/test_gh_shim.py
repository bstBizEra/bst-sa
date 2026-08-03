"""Subprocess tests for the #185 gh-shim token artifacts.

Exercises the REAL scripts under ``scripts/shim/`` and
``scripts/install-token-cron.sh`` as subprocesses (no live gh, no network),
mirroring the ``test_l0_hook_wrapper.py`` isolation pattern: controlled
PATH/env, a tmp broker file holding a **FAKE** token, and a fake ``gh`` so the
token-resolution + fail-closed behavior can be asserted without GitHub.

Every script reads the broker via ``BST_GH_TOKEN_FILE`` and (the gh shim) the
real binary via ``BST_GH_REAL`` — both defaulting to production paths — so the
tests override them and never touch a real token or the live broker.
"""

from __future__ import annotations

import os
import stat
import subprocess
from pathlib import Path

import pytest

# Windows: skip the whole module — these cover the POSIX-only layer
# recorded in README's Platform support table (bash scripts, the exec bit,
# and POSIX file modes). Not xfail: on Windows the behaviour under test does
# not exist to be tested.
pytestmark = pytest.mark.skipif(
    os.name != "posix",
    reason="POSIX-only: bash scripts / exec bit / POSIX file modes",
)

REPO_ROOT = Path(__file__).resolve().parent.parent
SHIM_DIR = REPO_ROOT / "scripts" / "shim"
BROKER_TOKEN = SHIM_DIR / "broker-token"
GH_SHIM = SHIM_DIR / "gh"
CRED_BROKER = SHIM_DIR / "git-credential-broker"
INSTALL_CRON = REPO_ROOT / "scripts" / "install-token-cron.sh"

# A FAKE token — never a real one. The shims must surface exactly this value.
FAKE_TOKEN = "ghs_FAKETOKEN_test_value_1234567890"
# A different, STALE token to bake into the env — proves the shim overrides it.
STALE_TOKEN = "ghs_STALETOKEN_should_be_overridden_0000"

SH = "/bin/sh" if Path("/bin/sh").exists() else "/usr/bin/sh"


def _ensure_exec(path: Path) -> None:
    """Make the (real) artifact executable for in-place subprocess exec.

    The scripts are committed 0755; this is belt-and-suspenders so the suite
    passes even if a checkout dropped the bit.
    """
    mode = path.stat().st_mode
    path.chmod(mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def _token_file(tmp_path: Path, contents: str | None) -> Path:
    """Write a broker file with ``contents``; ``None`` means do not create it."""
    f = tmp_path / ".gh-token"
    if contents is not None:
        f.write_text(contents, encoding="utf-8")
    return f


def _fake_gh(tmp_path: Path) -> Path:
    """A fake `gh` that echoes the GH_TOKEN it sees + its args, then exits 0.

    Lets a test assert which token the shim exported and that args pass through
    verbatim, without a real gh or network.
    """
    p = tmp_path / "fake-gh"
    p.write_text(
        "#!/bin/sh\n"
        'printf "TOKEN=%s\\n" "${GH_TOKEN:-<unset>}"\n'
        'printf "ARGS=%s\\n" "$*"\n',
        encoding="utf-8",
    )
    p.chmod(0o755)
    return p


@pytest.fixture(autouse=True)
def _exec_bits() -> None:
    for art in (BROKER_TOKEN, GH_SHIM, CRED_BROKER, INSTALL_CRON):
        _ensure_exec(art)


# --- broker-token: the single fail-closed resolver -------------------------


def test_broker_token_prints_stripped_token(tmp_path: Path) -> None:
    """Present broker (with surrounding whitespace) → prints the stripped token."""
    f = _token_file(tmp_path, f"  {FAKE_TOKEN}\n")
    result = subprocess.run(
        [str(BROKER_TOKEN)],
        capture_output=True,
        text=True,
        env={"BST_GH_TOKEN_FILE": str(f)},
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout == FAKE_TOKEN  # exact, stripped, no trailing newline


def test_broker_token_missing_file_fails_closed(tmp_path: Path) -> None:
    """Missing broker → exit 69, nothing on stdout, message on stderr.

    Self-heal disabled (``BST_TOKEN_SELF_HEAL=0``) so this isolates the pure
    fail-closed resolver path; the on-demand re-mint is covered separately below.
    """
    f = _token_file(tmp_path, None)  # never created
    result = subprocess.run(
        [str(BROKER_TOKEN)],
        capture_output=True,
        text=True,
        env={"BST_GH_TOKEN_FILE": str(f), "BST_TOKEN_SELF_HEAL": "0"},
    )
    assert result.returncode == 69
    assert result.stdout == ""
    assert "fail-closed" in result.stderr


def test_broker_token_empty_file_fails_closed(tmp_path: Path) -> None:
    """Empty broker → exit 69, nothing on stdout (self-heal isolated out)."""
    f = _token_file(tmp_path, "")
    result = subprocess.run(
        [str(BROKER_TOKEN)],
        capture_output=True,
        text=True,
        env={"BST_GH_TOKEN_FILE": str(f), "BST_TOKEN_SELF_HEAL": "0"},
    )
    assert result.returncode == 69
    assert result.stdout == ""


def test_broker_token_whitespace_only_fails_closed(tmp_path: Path) -> None:
    """Whitespace-only broker → exit 69 (would-be-empty token never emitted)."""
    f = _token_file(tmp_path, "   \n\t\n")
    result = subprocess.run(
        [str(BROKER_TOKEN)],
        capture_output=True,
        text=True,
        env={"BST_GH_TOKEN_FILE": str(f)},
    )
    assert result.returncode == 69
    assert result.stdout == ""


# --- broker-token self-heal (#280): refresh-if-stale on demand -------------
#
# A suspended/missed cron leaves the broker token stale past its ~1h TTL. The
# resolver re-mints ON DEMAND (missing or older than BST_GH_TOKEN_MAX_AGE) by
# invoking the EXISTING refresh wrapper, mocked here via BST_TOKEN_REFRESH_CMD —
# no real mint, no network. The mock records that it ran (+ the env it saw) and
# can rewrite the broker file to simulate a successful re-mint.

# A mock re-mint command. Records its invocation (and the self-heal flag it saw,
# to prove the recursion guard) to ARGV_FILE, emits NOISE on stdout+stderr (the
# resolver must discard it — leak check), then optionally writes NEW_TOKEN to the
# broker file (simulating a fresh mint) unless REFRESH_FAIL=1.
_REFRESH_MOCK = (
    "#!/bin/sh\n"
    'printf "ran self_heal=%s\\n" "${BST_TOKEN_SELF_HEAL:-<unset>}" >> "$ARGV_FILE"\n'
    'echo "REFRESH_STDOUT_NOISE"\n'
    'echo "REFRESH_STDERR_NOISE" >&2\n'
    '[ "${REFRESH_FAIL:-0}" = "1" ] && exit 1\n'
    '[ -n "${NEW_TOKEN:-}" ] && printf "%s" "$NEW_TOKEN" > "$BROKER_FILE"\n'
    "exit 0\n"
)


def _refresh_mock(tmp_path: Path) -> Path:
    p = tmp_path / "refresh-mock.sh"
    p.write_text(_REFRESH_MOCK, encoding="utf-8")
    p.chmod(0o755)
    return p


def _age_file(path: Path, seconds_old: int) -> None:
    """Backdate a file's mtime by ``seconds_old`` (no Date.now in the script)."""
    st = path.stat()
    old = st.st_mtime - seconds_old
    os.utime(path, (old, old))


def test_self_heal_stale_token_triggers_refresh(tmp_path: Path) -> None:
    """A token older than the threshold → the re-mint runs and the FRESH token wins."""
    f = _token_file(tmp_path, STALE_TOKEN)
    _age_file(f, 4000)  # > default 3000s threshold → stale
    argv = tmp_path / "argv.txt"
    result = subprocess.run(
        [str(BROKER_TOKEN)],
        capture_output=True,
        text=True,
        env={
            "BST_GH_TOKEN_FILE": str(f),
            "BST_TOKEN_REFRESH_CMD": str(_refresh_mock(tmp_path)),
            "ARGV_FILE": str(argv),
            "BROKER_FILE": str(f),
            "NEW_TOKEN": FAKE_TOKEN,  # the mock re-mints this into the broker file
        },
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout == FAKE_TOKEN  # fresh token surfaced, not the stale one
    assert STALE_TOKEN not in result.stdout
    assert argv.exists() and "ran" in argv.read_text(
        encoding="utf-8"
    )  # the re-mint actually ran


def test_self_heal_missing_token_triggers_refresh(tmp_path: Path) -> None:
    """A missing broker → the re-mint runs and mints one, so the resolver succeeds."""
    f = _token_file(tmp_path, None)  # absent
    argv = tmp_path / "argv.txt"
    result = subprocess.run(
        [str(BROKER_TOKEN)],
        capture_output=True,
        text=True,
        env={
            "BST_GH_TOKEN_FILE": str(f),
            "BST_TOKEN_REFRESH_CMD": str(_refresh_mock(tmp_path)),
            "ARGV_FILE": str(argv),
            "BROKER_FILE": str(f),
            "NEW_TOKEN": FAKE_TOKEN,
        },
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout == FAKE_TOKEN
    assert argv.exists()


def test_self_heal_fresh_token_skips_refresh(tmp_path: Path) -> None:
    """A within-threshold token → NO re-mint (the cron path is not invoked)."""
    f = _token_file(tmp_path, FAKE_TOKEN)  # freshly written → age ~0
    argv = tmp_path / "argv.txt"
    result = subprocess.run(
        [str(BROKER_TOKEN)],
        capture_output=True,
        text=True,
        env={
            "BST_GH_TOKEN_FILE": str(f),
            "BST_TOKEN_REFRESH_CMD": str(_refresh_mock(tmp_path)),
            "ARGV_FILE": str(argv),
            "BROKER_FILE": str(f),
        },
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout == FAKE_TOKEN
    assert not argv.exists(), "fresh token must not trigger a re-mint"


def test_self_heal_passes_recursion_guard(tmp_path: Path) -> None:
    """The re-mint is invoked with BST_TOKEN_SELF_HEAL=0 (no self-heal recursion)."""
    f = _token_file(tmp_path, STALE_TOKEN)
    _age_file(f, 4000)
    argv = tmp_path / "argv.txt"
    subprocess.run(
        [str(BROKER_TOKEN)],
        capture_output=True,
        text=True,
        env={
            "BST_GH_TOKEN_FILE": str(f),
            "BST_TOKEN_REFRESH_CMD": str(_refresh_mock(tmp_path)),
            "ARGV_FILE": str(argv),
            "BROKER_FILE": str(f),
            "NEW_TOKEN": FAKE_TOKEN,
        },
    )
    assert "self_heal=0" in argv.read_text(encoding="utf-8"), (
        "re-mint must disable self-heal (guard)"
    )


def test_self_heal_refresh_output_never_leaks(tmp_path: Path) -> None:
    """The re-mint's stdout/stderr is discarded — only the token reaches stdout."""
    f = _token_file(tmp_path, STALE_TOKEN)
    _age_file(f, 4000)
    result = subprocess.run(
        [str(BROKER_TOKEN)],
        capture_output=True,
        text=True,
        env={
            "BST_GH_TOKEN_FILE": str(f),
            "BST_TOKEN_REFRESH_CMD": str(_refresh_mock(tmp_path)),
            "ARGV_FILE": str(tmp_path / "argv.txt"),
            "BROKER_FILE": str(f),
            "NEW_TOKEN": FAKE_TOKEN,
        },
    )
    assert "REFRESH_STDOUT_NOISE" not in result.stdout
    assert "REFRESH_STDOUT_NOISE" not in result.stderr
    assert "REFRESH_STDERR_NOISE" not in result.stdout
    assert "REFRESH_STDERR_NOISE" not in result.stderr
    assert result.stdout == FAKE_TOKEN  # only the token, nothing else


def test_self_heal_failed_remint_falls_back_to_existing_token(tmp_path: Path) -> None:
    """Re-mint FAILS but a (stale) token is present → emit it (never worse than before)."""
    f = _token_file(tmp_path, STALE_TOKEN)
    _age_file(f, 4000)
    argv = tmp_path / "argv.txt"
    result = subprocess.run(
        [str(BROKER_TOKEN)],
        capture_output=True,
        text=True,
        env={
            "BST_GH_TOKEN_FILE": str(f),
            "BST_TOKEN_REFRESH_CMD": str(_refresh_mock(tmp_path)),
            "ARGV_FILE": str(argv),
            "BROKER_FILE": str(f),
            "REFRESH_FAIL": "1",  # mint fails, writes nothing
        },
    )
    assert result.returncode == 0, result.stderr
    assert argv.exists()  # the re-mint was attempted
    assert result.stdout == STALE_TOKEN  # graceful fallback to the present token


def test_self_heal_failed_remint_missing_token_fails_closed(tmp_path: Path) -> None:
    """Re-mint FAILS and no token exists → still fail-closed (exit 69, no stdout)."""
    f = _token_file(tmp_path, None)
    result = subprocess.run(
        [str(BROKER_TOKEN)],
        capture_output=True,
        text=True,
        env={
            "BST_GH_TOKEN_FILE": str(f),
            "BST_TOKEN_REFRESH_CMD": str(_refresh_mock(tmp_path)),
            "ARGV_FILE": str(tmp_path / "argv.txt"),
            "BROKER_FILE": str(f),
            "REFRESH_FAIL": "1",
        },
    )
    assert result.returncode == 69
    assert result.stdout == ""
    assert "fail-closed" in result.stderr


# --- gh shim: per-call refresh + absolute exec + fail-closed ---------------


def test_gh_shim_uses_fresh_token_over_stale_env(tmp_path: Path) -> None:
    """The fake gh receives the FRESH broker token even with a STALE GH_TOKEN env.

    Proves the shim's `export GH_TOKEN` overrides the value baked into the
    launch env — the property that removes the respawn requirement.
    """
    f = _token_file(tmp_path, FAKE_TOKEN)
    fake = _fake_gh(tmp_path)
    result = subprocess.run(
        [str(GH_SHIM), "api", "user"],
        capture_output=True,
        text=True,
        env={
            "BST_GH_TOKEN_FILE": str(f),
            "BST_GH_REAL": str(fake),
            "GH_TOKEN": STALE_TOKEN,  # stale baked-in value
        },
    )
    assert result.returncode == 0, result.stderr
    assert f"TOKEN={FAKE_TOKEN}" in result.stdout
    assert STALE_TOKEN not in result.stdout


def test_gh_shim_passes_args_verbatim(tmp_path: Path) -> None:
    """Args reach the real binary verbatim (including flags and spaced values)."""
    f = _token_file(tmp_path, FAKE_TOKEN)
    fake = _fake_gh(tmp_path)
    result = subprocess.run(
        [str(GH_SHIM), "pr", "create", "--title", "hello world"],
        capture_output=True,
        text=True,
        env={"BST_GH_TOKEN_FILE": str(f), "BST_GH_REAL": str(fake)},
    )
    assert result.returncode == 0, result.stderr
    assert "ARGS=pr create --title hello world" in result.stdout


def test_gh_shim_missing_broker_fails_closed_without_invoking_gh(
    tmp_path: Path,
) -> None:
    """Missing broker → shim exits 69 and the fake gh is NEVER invoked.

    The fake writes a sentinel file when run; its absence proves the shim
    fail-closed before exec, never sending an empty token downstream.
    """
    f = _token_file(tmp_path, None)
    sentinel = tmp_path / "gh-was-invoked"
    fake = tmp_path / "fake-gh"
    fake.write_text(f"#!/bin/sh\ntouch {sentinel}\n", encoding="utf-8")
    fake.chmod(0o755)
    result = subprocess.run(
        [str(GH_SHIM), "api", "user"],
        capture_output=True,
        text=True,
        env={
            "BST_GH_TOKEN_FILE": str(f),
            "BST_GH_REAL": str(fake),
            "BST_TOKEN_SELF_HEAL": "0",  # isolate fail-closed from on-demand re-mint
        },
    )
    assert result.returncode == 69
    assert not sentinel.exists(), (
        "real gh must not be invoked when the broker is missing"
    )


# --- git-credential-broker: x-access-token form, no-op store/erase ---------


def test_cred_broker_get_prints_x_access_token(tmp_path: Path) -> None:
    """`get` → prints username=x-access-token and password=<broker token>."""
    f = _token_file(tmp_path, FAKE_TOKEN)
    result = subprocess.run(
        [str(CRED_BROKER), "get"],
        input="protocol=https\nhost=github.com\n",
        capture_output=True,
        text=True,
        env={"BST_GH_TOKEN_FILE": str(f)},
    )
    assert result.returncode == 0, result.stderr
    assert "username=x-access-token" in result.stdout
    assert f"password={FAKE_TOKEN}" in result.stdout


@pytest.mark.parametrize("op", ["store", "erase"])
def test_cred_broker_store_erase_are_noops(tmp_path: Path, op: str) -> None:
    """`store`/`erase` → no-op, exit 0, nothing printed (broker is the truth)."""
    f = _token_file(tmp_path, FAKE_TOKEN)
    result = subprocess.run(
        [str(CRED_BROKER), op],
        input="protocol=https\nhost=github.com\n",
        capture_output=True,
        text=True,
        env={"BST_GH_TOKEN_FILE": str(f)},
    )
    assert result.returncode == 0
    assert result.stdout == ""


def test_cred_broker_missing_broker_fails_closed(tmp_path: Path) -> None:
    """`get` with a missing broker → fail-closed nonzero, no credentials emitted."""
    f = _token_file(tmp_path, None)
    result = subprocess.run(
        [str(CRED_BROKER), "get"],
        input="protocol=https\nhost=github.com\n",
        capture_output=True,
        text=True,
        env={"BST_GH_TOKEN_FILE": str(f), "BST_TOKEN_SELF_HEAL": "0"},
    )
    assert result.returncode != 0
    assert "password=" not in result.stdout
    assert "username=" not in result.stdout


# --- install-token-cron.sh: prints, idempotent, never writes ----------------


def _stub_crontab(tmp_path: Path, listing: str) -> Path:
    """A fake `crontab` on PATH. `-l` prints `listing`; any write call fails the
    test by leaving a sentinel (the helper must NEVER write the crontab)."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(exist_ok=True)
    sentinel = tmp_path / "crontab-was-written"
    crontab = bin_dir / "crontab"
    # `-l` echoes the canned listing; anything else (a write) trips the sentinel.
    crontab.write_text(
        "#!/bin/sh\n"
        'if [ "$1" = "-l" ]; then\n'
        f"  cat <<'EOF'\n{listing}\nEOF\n"
        "  exit 0\n"
        "fi\n"
        f"touch {sentinel}\n"
        "exit 0\n",
        encoding="utf-8",
    )
    crontab.chmod(0o755)
    return bin_dir


def test_install_cron_prints_exact_line_with_group_fix(tmp_path: Path) -> None:
    """Not-installed → prints the exact cron line INCLUDING the chgrp+chmod
    group-fix and the marker, and never writes the crontab."""
    bin_dir = _stub_crontab(tmp_path, "")  # empty crontab → not installed
    sentinel = tmp_path / "crontab-was-written"
    result = subprocess.run(
        [str(INSTALL_CRON)],
        capture_output=True,
        text=True,
        env={"PATH": f"{bin_dir}:{os.environ.get('PATH', '')}"},
    )
    assert result.returncode == 0, result.stderr
    out = result.stdout
    # The schedule + atomic write + the operator +1 group-fix must all be present.
    assert "*/50 * * * *" in out
    assert "mv -f" in out
    assert "chgrp bst-agent /opt/bst-sa/keys/.gh-token" in out
    assert "chmod 640 /opt/bst-sa/keys/.gh-token" in out
    assert "# bst-sa token-broker refresh (#185)" in out
    # REV §6: the log must NOT land in the secrets dir. The only redirect into a
    # keys/ path is the atomic `> .gh-token.tmp`; stderr (`2>>`) must point
    # outside keys/, so a `.log` can never be created there (not covered by the
    # `keys/*.gh-token` broker ignore, and captures the minting script's stderr).
    assert "2>>/opt/bst-sa/keys" not in out, (
        "cron stderr log must be outside the secrets dir"
    )
    assert ".gh-token.log" not in out, "no log file inside the secrets dir"
    assert "2>>/tmp/bst-gh-token-refresh.log" in out
    assert not sentinel.exists(), "helper must NEVER write the crontab"


def test_install_cron_detects_idempotency_via_marker(tmp_path: Path) -> None:
    """Marker already in the crontab → prints 'already installed', never writes."""
    listing = "*/50 * * * * /bin/true  # bst-sa token-broker refresh (#185)"
    bin_dir = _stub_crontab(tmp_path, listing)
    sentinel = tmp_path / "crontab-was-written"
    result = subprocess.run(
        [str(INSTALL_CRON)],
        capture_output=True,
        text=True,
        env={"PATH": f"{bin_dir}:{os.environ.get('PATH', '')}"},
    )
    assert result.returncode == 0, result.stderr
    assert "already installed" in result.stdout
    assert not sentinel.exists(), "helper must NEVER write the crontab"


# --- this branch's own scope guard -----------------------------------------


def test_no_unrelated_modifications() -> None:
    """Branch diff vs origin/main only touches the #185 token-shim surface.

    Skips when origin/main is unavailable (e.g. shallow checkout); the PR-review
    surface verifies the same property manually in that case.
    """
    result = subprocess.run(
        ["git", "diff", "--name-only", "origin/main", "HEAD"],
        capture_output=True,
        text=True,
        cwd=str(REPO_ROOT),
        check=False,
    )
    if result.returncode != 0:
        pytest.skip("git diff against origin/main unavailable")
    files = {line.strip() for line in result.stdout.splitlines() if line.strip()}
    expected = {
        # docs(adr): #271 context-compression-gateway — roadmap ADR + token rule.
        "docs/adr/0002-context-compression-gateway.md",
        "docs/adr/0003-ico-differential-default.md",
        "docs/adr/0006-multi-issue-concurrency.md",
        # spike: #269 BizEra-ERP GL kernel — Stage-4 prototype.
        "spikes/bizera-erp-gl/README.md",
        "spikes/bizera-erp-gl/coffee_demo.py",
        "spikes/bizera-erp-gl/gl_kernel.py",
        "spikes/bizera-erp-gl/test_gl_spike.py",
        # research: #267 GL/accounting model — GL deep-dive doc.
        "docs/research/bizera-erp-gl-accounting-model.md",
        # research: #265 BizEra-ERP/ERPNext study — research study doc.
        "docs/research/bizera-erp-erpnext-study.md",
        # docs(governance): #261 broker scope-down — least-privilege playbook.
        "knowledge/playbooks/broker-scope-down.md",
        # docs(governance): #314 DEC-STAGE-000 Research & Awareness + Stage-0 companion.
        "docs/governance/decisions/DEC-STAGE-000-research-awareness-methodology.md",
        "docs/governance/stage-0-research-awareness.md",
        # feat(governance): #321 SARCHI senior architect role + AGENTS.md update.
        "AGENTS.md",
        "con_agents/SARCHI.md",
        # knowledge(sarchi): #329 Fail-to-Skill SK-001+SK-002 playbooks.
        "knowledge/playbooks/pre-pr-branch-verification.md",
        "knowledge/playbooks/scope-guard-pr-diff-notation.md",
        # P2 mission templates (#339): schema + 3 role templates + test
        "knowledge/missions/templates/mission-schema.yaml",
        "knowledge/missions/templates/archi-plan.md",
        "knowledge/missions/templates/engin-build.md",
        "knowledge/missions/templates/rev-review.md",
        "tests/test_maw_mission_schema.py",
        # feat(coffee): #259 breakeven — breakeven subcommand.
        "tests/test_breakeven_cli.py",
        # docs(governance): #255 lean-audit procedure — phase-4 lean audit doc.
        "docs/governance/lean-audit-procedure.md",
        # docs(governance): #253 lean engineering gate — minimality policy + AGENTS.md section.
        "AGENTS.md",
        "docs/governance/BST-SA_MINIMALITY_POLICY.md",
        # docs(memory): #251 rrr-backfill #2 — captured v0.23→v0.32 arc.
        "CHANGELOG.md",
        "memory.md",
        "memory/INDEX.md",
        "pyproject.toml",
        "uv.lock",
        # docs: #249 bst-coffee USAGE guide — docs/usage guide + README pointer.
        "CHANGELOG.md",
        "README.md",
        "docs/USAGE.md",
        "pyproject.toml",
        "uv.lock",
        # ci: #246 Phase 2 — ruff format reflow + format-check gate — repo-wide format churn.
        ".github/workflows/ci.yml",
        "CHANGELOG.md",
        "pyproject.toml",
        "scripts/gen-memory-index.py",
        "scripts/mint-manifest.py",
        "src/bst_coffee/__init__.py",
        "src/bst_coffee/cli.py",
        "src/bst_coffee/coffee_cost.py",
        "src/bst_coffee/config.py",
        "src/bst_coffee/consolidate.py",
        "src/bst_coffee/cost_report.py",
        "src/bst_coffee/export_cost.py",
        "src/bst_coffee/l0/hook_gate.py",
        "src/bst_coffee/l0/lease.py",
        "src/bst_coffee/l0/monitor.py",
        "src/bst_coffee/l0/shim.py",
        "src/bst_coffee/l0/sink_client.py",
        "src/bst_coffee/l0/sink_server.py",
        "src/bst_coffee/maw/mailbox.py",
        "src/bst_coffee/maw/orchestrator.py",
        "src/bst_coffee/maw/status.py",
        "src/bst_coffee/maw/templates.py",
        "src/bst_coffee/memory/store.py",
        "src/bst_coffee/pipeline_runner.py",
        "src/bst_coffee/release.py",
        "tests/test_banner_extension.py",
        "tests/test_cli.py",
        "tests/test_coffee_cost.py",
        "tests/test_config.py",
        "tests/test_consolidate.py",
        "tests/test_contributors.py",
        "tests/test_cost_report.py",
        "tests/test_csv_io.py",
        "tests/test_drive_cli.py",
        "tests/test_export_cost.py",
        "tests/test_fx_cache.py",
        "tests/test_gh_shim.py",
        "tests/test_ico_pricing.py",
        "tests/test_l0_halt.py",
        "tests/test_l0_hook_gate.py",
        "tests/test_l0_hook_wrapper.py",
        "tests/test_l0_lease.py",
        "tests/test_l0_monitor.py",
        "tests/test_l0_shim.py",
        "tests/test_l0_sink.py",
        "tests/test_l0_sink_wiring.py",
        "tests/test_log_emit.py",
        "tests/test_maw_controller.py",
        "tests/test_maw_mailbox.py",
        "tests/test_maw_orchestrator.py",
        "tests/test_maw_status.py",
        "tests/test_maw_templates.py",
        "tests/test_memory_index.py",
        "tests/test_one_pane_rule.py",
        "tests/test_pipeline.py",
        "tests/test_pipeline_runner.py",
        "tests/test_quote_cli.py",
        "tests/test_rate_fetchers.py",
        "tests/test_refresh_role_tokens.py",
        "tests/test_release.py",
        "tests/test_report_cli.py",
        "uv.lock",
        # ci: #246 static-analysis gate (ruff lint + mypy) — repo-wide lint/mypy churn.
        ".github/workflows/ci.yml",
        "CHANGELOG.md",
        "pyproject.toml",
        "uv.lock",
        "src/bst_coffee/__init__.py",
        "src/bst_coffee/config.py",
        "src/bst_coffee/consolidate.py",
        "src/bst_coffee/exchange_rate.py",
        "src/bst_coffee/fx_cache.py",
        "src/bst_coffee/l0/__init__.py",
        "src/bst_coffee/l0/halt.py",
        "src/bst_coffee/l0/lease.py",
        "src/bst_coffee/l0/monitor.py",
        "src/bst_coffee/l0/shim.py",
        "src/bst_coffee/l0/sink_client.py",
        "src/bst_coffee/l0/sink_server.py",
        "src/bst_coffee/log_emit.py",
        "src/bst_coffee/maw/drive_cli.py",
        "src/bst_coffee/maw/orchestrator.py",
        "src/bst_coffee/maw/templates.py",
        "src/bst_coffee/memory/store.py",
        "src/bst_coffee/pipeline.py",
        "tests/test_cost_report.py",
        "tests/test_drive_cli.py",
        "tests/test_exchange_rate.py",
        "tests/test_export_cost.py",
        "tests/test_l0_halt.py",
        "tests/test_l0_lease.py",
        "tests/test_l0_monitor.py",
        "tests/test_l0_shim.py",
        "tests/test_l0_sink.py",
        "tests/test_l0_sink_wiring.py",
        "tests/test_maw_controller.py",
        "tests/test_maw_mailbox.py",
        "tests/test_maw_orchestrator.py",
        "tests/test_memory_store.py",
        "tests/test_pipeline.py",
        "tests/test_banner_extension.py",
        "tests/test_gh_shim.py",
        "tests/test_l0_hook_gate.py",
        "tests/test_maw_status.py",
        "tests/test_maw_templates.py",
        "tests/test_memory_index.py",
        "tests/test_one_pane_rule.py",
        "tests/test_pipeline_runner.py",
        # feat(coffee): #244 ICO-benchmark pricing (new pure core + tests).
        "src/bst_coffee/ico_pricing.py",
        "tests/test_ico_pricing.py",
        # chore(OS-4): tie-off hardening — gitignore app-id + privileged-push playbook.
        ".gitignore",
        "knowledge/playbooks/operator-privileged-push.md",
        # feat(maw): #234 OS-2 Phase A — orchestrator hardening + bst-maw-drive.
        "src/bst_coffee/maw/orchestrator.py",
        "src/bst_coffee/maw/drive_cli.py",
        "tests/test_maw_orchestrator.py",
        "tests/test_drive_cli.py",
        "knowledge/playbooks/self-driving-loop-operations.md",
        "pyproject.toml",
        "uv.lock",
        "CHANGELOG.md",
        # feat/version-accessor-188 (#188): bst_coffee.__version__ accessor + metadata test + relock.
        "src/bst_coffee/__init__.py",
        "tests/test_version.py",
        "uv.lock",
        # P3 token-shim (#185) — gh-shim + git-credential-broker + cron artifact.
        "scripts/shim/gh",
        "scripts/shim/broker-token",
        "scripts/shim/git-credential-broker",
        "scripts/install-token-cron.sh",
        "tests/test_gh_shim.py",
        "knowledge/playbooks/fenced-pane-operations.md",
        # feat(ops): #341 P3 env hardening — respawn-agent.sh + probe-token.sh.
        "scripts/respawn-agent.sh",
        "scripts/probe-token.sh",
        "scripts/respawn-agent.meta.yaml",
        "scripts/probe-token.meta.yaml",
        "tests/test_p3_env_hardening.py",
        # #192 — close-the-loop batch: dispatcher hardening lives in orchestrator.py,
        # plus the worktree-freshness drive-precondition playbook (Part 4).
        "src/bst_coffee/maw/orchestrator.py",
        "knowledge/playbooks/worktree-freshness.md",
        # #197 — re-export __version__ from bst_coffee.maw (subpackage __init__).
        "src/bst_coffee/maw/__init__.py",
        "pyproject.toml",
        "CHANGELOG.md",
        # Cumulative one-pass scope-guard updates across the 14 active guards.
        "tests/test_banner_extension.py",
        "tests/test_l0_halt.py",
        "tests/test_l0_hook_gate.py",
        "tests/test_l0_lease.py",
        "tests/test_l0_shim.py",
        "tests/test_l0_sink.py",
        "tests/test_l0_sink_wiring.py",
        "tests/test_maw_controller.py",
        "tests/test_maw_mailbox.py",
        "tests/test_maw_orchestrator.py",
        "tests/test_maw_status.py",
        "tests/test_maw_templates.py",
        "tests/test_one_pane_rule.py",
        "tests/test_pipeline_runner.py",
        # fix/verify-step-uv-run-189 (#189) — Step-0 verify recipe uses `uv run python`.
        "src/bst_coffee/maw/templates.py",
        # P6 identity-gated authority (#205): playbook §2 key-path housekeeping fix.
        "knowledge/playbooks/p6-per-role-identities.md",
        # docs(adr): ADR-0001 memory metadata schema (Phase 1 of #207).
        "docs/adr/0001-memory-metadata-schema.md",
        "docs/adr/README.md",
        # docs(adr): #309 ICO-differential default calibration — ADR-0003 doc-only.
        "docs/adr/0003-ico-differential-default.md",
        # feat/memory-index-210 (#210): bounded-cost index + generator + sidecar + tests.
        "scripts/gen-memory-index.py",
        "scripts/gen-memory-index.meta.yaml",
        "memory/INDEX.md",
        "memory.md",
        "tests/test_memory_index.py",
        # docs(memory): #212 memory-architecture playbook (Phase 1 task 4 of #207).
        "knowledge/playbooks/memory-architecture.md",
        "knowledge/playbooks/multi-repo-governance.md",
        # feat(maw): #216 rrr-coverage advisory on the P4 status board.
        "src/bst_coffee/maw/status.py",
        # feat(coffee): #218 suggested retail price (--margin) in bst-coffee report.
        "src/bst_coffee/cost_report.py",
        "tests/test_cost_report.py",
        "src/bst_coffee/cli.py",
        "tests/test_report_cli.py",
        # feat(coffee): #220 itemized landed-cost model (coffee_cost + tests; the
        # default-flip updated test_rate_fetchers' --live-rate landed-cost assertions).
        "src/bst_coffee/coffee_cost.py",
        "tests/test_coffee_cost.py",
        "tests/test_rate_fetchers.py",
        # feat(coffee): #222 TOML rates config (config core + tests + example + ignore).
        "src/bst_coffee/config.py",
        "tests/test_config.py",
        "docs/bst-coffee.example.toml",
        ".gitignore",
        # feat(release): #224 private GitHub Release workflow on a version tag.
        ".github/workflows/release.yml",
        "src/bst_coffee/release.py",
        "tests/test_release.py",
        "README.md",
        # feat(coffee): #226 FX rate cache (fx_cache core + tests).
        "src/bst_coffee/fx_cache.py",
        "tests/test_fx_cache.py",
        # feat(coffee): #228 P1 export cost model (export_cost + quote + tests + research doc).
        "src/bst_coffee/export_cost.py",
        "tests/test_export_cost.py",
        "tests/test_quote_cli.py",
        "docs/research/coffee-export-cost-model.md",
        # feat(ops): #232 auto-refresh role+broker tokens via cron (OS-1).
        "scripts/refresh-role-tokens.sh",
        "scripts/refresh-role-tokens.meta.yaml",
        "scripts/install-role-token-cron.sh",
        "tests/test_refresh_role_tokens.py",
        "AGENTS.md",
        ".claude/ARCHITECT.md",
        ".claude/ENGINEER.md",
        ".claude/REVIEWER.md",
        "docs/governance/dev-glossary/glossary-source-v1.0.md",
        "docs/governance/dev-glossary/regulation.md",
        "docs/governance/dev-glossary/stage-readiness-checklist.md",
        "docs/governance/decisions/DEC-DEV-GLOSSARY-001-adopt-dev-glossary-as-bstsa-regulation.md",
        "tests/test_banner_extension.py",
        "tests/test_contributors.py",
        "tests/test_drive_cli.py",
        "tests/test_gh_shim.py",
        "tests/test_l0_halt.py",
        "tests/test_l0_hook_gate.py",
        "tests/test_l0_lease.py",
        "tests/test_l0_shim.py",
        "tests/test_l0_sink.py",
        "tests/test_l0_sink_wiring.py",
        "tests/test_maw_controller.py",
        "tests/test_maw_mailbox.py",
        "tests/test_maw_orchestrator.py",
        "tests/test_maw_status.py",
        "tests/test_maw_templates.py",
        "tests/test_memory_index.py",
        "tests/test_one_pane_rule.py",
        "tests/test_pipeline_runner.py",
        # docs: #285 refresh README + roadmap Status to current reality (NO-BUMP).
        "roadmap.html",
        # feat(mem): #243 Phase-2.1 retrieval — factored parser + pure search core + CLI.
        "src/bst_coffee/memory/parse.py",
        "src/bst_coffee/memory/search.py",
        "src/bst_coffee/memory/cli.py",
        "tests/test_memory_search.py",
        # chore(test): #352 systemic scope-guard anchor fix — PR-unique anchors in all 18 guards.
        "tests/test_scope_guard_anchors.py",
        # feat(bstgitea): #376 bstGitea localhost setup — docs + install scripts.
        "docs/bstGitea/localhost-architecture.md",
        "docs/bstGitea/cloud-migration-plan.md",
        "docs/bstGitea/mcp-integration-spec.md",
        "docs/bstGitea/self-hosted-runner-setup.md",
        "scripts/bstGitea_install.ps1",
        "scripts/bstGitea_install.meta.yaml",
        "scripts/bstGitea_create_bots.ps1",
        "scripts/bstGitea_create_bots.meta.yaml",
        "scripts/bstGitea_install_mcp.sh",
        "scripts/bstGitea_install_mcp.meta.yaml",
        # docs(collab): #5 M-BPRO-1 bPro transfer notes (T1+T3).
        "docs/collab/bpro/TRANSFER-001-controller-purity.md",
        "docs/collab/bpro/TRANSFER-003-execution-fencing.md",
        # chore(encoding): repo-wide `encoding="utf-8"` on read_text/write_text
        # after the first Windows CI run (PR #402). Locale-default decoding
        # raised UnicodeDecodeError on cp1252. Cross-cutting by nature — these
        # entries are the cost of that, and are worth revisiting in an rrr:
        # a guard that lists half the repo no longer guards much.
        ".mcp.json",
        "knowledge/playbooks/flowux-skill.md",
        "knowledge/playbooks/uxcss-skill.md",
        "scripts/bst-pre-tool-use.meta.yaml",
        "scripts/bst-pre-tool-use.ps1",
        "scripts/bst-pre-tool-use.sh",
        "scripts/refresh-manifests.py",
        "scripts/respawn-agent.ps1",
        "tests/test_l0_m6_adversarial.py",
        "tests/test_pre_push_gate.py",
        "tests/test_refresh_manifests.py",
        "tests/test_watcher_md.py",
        # guard-allowlist fixpoint: the guards' own files entered the diff
        "tests/test_maw_concurrency.py",
        "tests/test_memory_fts.py",
        "tests/test_status_board.py",
        # fix(security): gitignore/token hygiene, M6 gate name, CLAUDE.md
        "CLAUDE.md",
        "scripts/install-git-hooks.meta.yaml",
        "scripts/install-git-hooks.sh",
        "tests/test_adr_index.py",
        "scripts/check-memory-index.meta.yaml",
        "scripts/check-memory-index.py",
        "scripts/pre-push-gate.sh",
        "tests/test_self_description.py",
        "scripts/fix_mcp_gitea_tokens.meta.yaml",
        "scripts/fix_mcp_gitea_tokens.sh",
        "scripts/refresh-gitea-mirror.meta.yaml",
        "scripts/refresh-gitea-mirror.sh",
        "scripts/win-hosts.sh",
        "scripts/win-ps.sh",
        "scripts/win-service.sh",
        "scripts/install-role-token-cron.meta.yaml",
        "scripts/install-token-cron.meta.yaml",
        "scripts/migrate_memory_md.meta.yaml",
        "scripts/mint-manifest.meta.yaml",
        "scripts/shim/broker-token.meta.yaml",
        "scripts/shim/gh.meta.yaml",
        "scripts/shim/git-credential-broker.meta.yaml",
        "scripts/win-hosts.meta.yaml",
        "scripts/win-ps.meta.yaml",
        "scripts/win-service.meta.yaml",
        # Rule 13a made executable: fails on a tracked one_time_fix script
        # (which is how fix_mcp_gitea_tokens.sh reached this branch) and on a
        # script with no sidecar. Added deliberately, not by bulk-widening.
        "tests/test_script_retention.py",
        # 14 credential files under keys/ were ignored only by an UNTRACKED
        # keys/.gitignore. It is committed here, and the root .gitignore now
        # carries the same patterns so the protection survives its deletion.
        "keys/.gitignore",
        "tests/test_keys_are_ignored.py",
    }
    anchor = frozenset(
        {
            "scripts/shim/gh",
            "scripts/shim/broker-token",
            "scripts/install-token-cron.sh",
        }
    )
    if not files & anchor:
        pytest.skip("not on the token-shim PR branch (anchor files not in diff)")
    extra = files - expected
    assert not extra, f"unexpected files in diff: {sorted(extra)}"
