"""Consolidate stage — periodic memory.md compaction + AGENTS.md promotions.

Per issue #31. Trigger fires when either threshold from a single config block
is met. One reflective pass per trigger produces one PR; the human merges.
Never auto-commits to main.

Size metric is **memory.md line count** (default threshold 400 lines).
Section-count trigger is deferred per Reviewer plan must-fix #2.

State machine:
- After PR open: `pending_pr` flag set; subsequent calls no-op until merge.
- On consolidation-PR merge: caller invokes `mark_consolidation_merged()`
  which clears `pending_pr` AND advances `merges_at_last_consolidation`.
- Rejected/closed-without-merge: caller invokes `mark_consolidation_dropped()`
  to clear `pending_pr` without advancing the counter (drift resumes correctly).

Legacy peek note: `/opt/bst-sa_legacy/config/memory_promotion_policy.yaml`
was read for config-block shape only. Nothing copied. The larger
`tools/memory_evolution_engine.py` was rejected as too large to wholesale-port.
"""

from __future__ import annotations

import json
import re
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path


@dataclass
class ConsolidateConfig:
    """Both trigger thresholds in one block (plan AC #1)."""

    merge_cadence_threshold: int = 5
    memory_size_threshold_lines: int = 400


def should_trigger(
    merges_since_last: int,
    memory_size_lines: int,
    config: ConsolidateConfig,
) -> bool:
    """OR semantics on the two thresholds (plan AC #1)."""
    return (
        merges_since_last >= config.merge_cadence_threshold
        or memory_size_lines > config.memory_size_threshold_lines
    )


@dataclass
class ConsolidationResult:
    new_memory_text: str
    new_agents_text: str
    changelog: list[str]
    promotions: list[dict]


LOCKED_HEADER = "## Locked design decisions"
PER_TASK_HEADER = "## Per-task learnings"
PROMOTION_RE = re.compile(
    r"Rule change \(if any\)\s*→\s*AGENTS\.md:\s*(?P<rule>.+?)\s*"
    r"\((?P<n>\d+)\s*applications?\s*(?P<apps>#[^)]+)\)",
    re.IGNORECASE,
)
KEEP_RECENT_PER_TASK = 3


def consolidate_memory(
    memory_text: str,
    agents_text: str,
) -> ConsolidationResult:
    """Pure pass: preserve locked decisions, extract promotions, prune oldest
    per-task entries beyond the keep window.

    Honors plan ACs #4 (locked decisions survive), #5 (changelog lists every
    removed/merged entry), #6 (promotions carry provenance).
    """
    lines = memory_text.splitlines()
    locked_start, locked_end, per_task_start = _section_offsets(lines)
    per_task_entries = _extract_per_task(lines, per_task_start)

    promotions: list[dict] = []
    changelog: list[str] = []
    kept: list[list[str]] = []

    for entry in per_task_entries:
        match = PROMOTION_RE.search("\n".join(entry))
        if match:
            promotions.append(
                {
                    "rule": match.group("rule").strip(),
                    "provenance": (
                        f"Source: {match.group('apps').strip()} "
                        f"({match.group('n')} applications)"
                    ),
                }
            )
            heading = entry[0].lstrip("#").strip()
            changelog.append(
                f"Promoted to AGENTS.md (from {heading}): {match.group('rule').strip()}"
            )
        else:
            kept.append(entry)

    if len(kept) > KEEP_RECENT_PER_TASK:
        pruned = kept[:-KEEP_RECENT_PER_TASK]
        kept = kept[-KEEP_RECENT_PER_TASK:]
        for entry in pruned:
            heading = entry[0].lstrip("#").strip()
            changelog.append(f"Pruned: {heading}")

    new_memory_text = _reassemble(lines, locked_start, locked_end, per_task_start, kept)
    new_agents_text = _append_promotions(agents_text, promotions)
    return ConsolidationResult(
        new_memory_text=new_memory_text,
        new_agents_text=new_agents_text,
        changelog=changelog,
        promotions=promotions,
    )


def _section_offsets(lines: list[str]) -> tuple[int | None, int | None, int | None]:
    locked_start: int | None = None
    locked_end: int | None = None
    per_task_start: int | None = None
    for i, line in enumerate(lines):
        if line.startswith(LOCKED_HEADER):
            locked_start = i
        elif locked_start is not None and locked_end is None and line.startswith("## "):
            locked_end = i
        if line.startswith(PER_TASK_HEADER):
            per_task_start = i
    if locked_start is not None and locked_end is None:
        locked_end = len(lines)
    return locked_start, locked_end, per_task_start


def _extract_per_task(lines: list[str], per_task_start: int | None) -> list[list[str]]:
    if per_task_start is None:
        return []
    entries: list[list[str]] = []
    current: list[str] = []
    for i in range(per_task_start + 1, len(lines)):
        line = lines[i]
        if line.startswith("### "):
            if current:
                entries.append(current)
            current = [line]
        elif line.startswith("## "):
            if current:
                entries.append(current)
            return entries
        elif current:
            current.append(line)
    if current:
        entries.append(current)
    return entries


def _reassemble(
    lines: list[str],
    locked_start: int | None,
    locked_end: int | None,
    per_task_start: int | None,
    kept: list[list[str]],
) -> str:
    if locked_start is None or per_task_start is None:
        return "\n".join(lines) + ("\n" if lines else "")
    out: list[str] = []
    out.extend(lines[:locked_start])
    out.extend(lines[locked_start:locked_end])
    if per_task_start > (locked_end or 0):
        out.extend(lines[locked_end:per_task_start])
    out.append(lines[per_task_start])
    for entry in kept:
        out.extend(entry)
    return "\n".join(out) + "\n"


def _append_promotions(agents_text: str, promotions: list[dict]) -> str:
    if not promotions:
        return agents_text
    section_lines = ["", "## Promoted Rules (auto-consolidated)", ""]
    for p in promotions:
        section_lines.append(f"- **{p['rule']}** — {p['provenance']}")
    return agents_text.rstrip() + "\n" + "\n".join(section_lines) + "\n"


def _read_state(state_path: Path) -> dict:
    if state_path.exists():
        return json.loads(state_path.read_text(encoding="utf-8"))
    return {"merges_at_last_consolidation": 0, "pending_pr": False}


def _write_state(state_path: Path, state: dict) -> None:
    state_path.write_text(json.dumps(state, indent=2), encoding="utf-8")


def mark_consolidation_merged(state_path: Path, current_total_merges: int) -> None:
    """Clear pending_pr AND advance merges_at_last_consolidation.

    Call this from a post-merge hook (or by a human) after the consolidation PR
    actually merges. Per Reviewer plan must-fix #1: counter resets only on
    merge, NOT on PR open.
    """
    _write_state(
        state_path,
        {
            "merges_at_last_consolidation": current_total_merges,
            "pending_pr": False,
        },
    )


def mark_consolidation_dropped(state_path: Path) -> None:
    """Clear pending_pr WITHOUT advancing the counter.

    Call this when the consolidation PR is closed without merging (rejected,
    superseded, etc.) so drift detection resumes from the same baseline.
    """
    state = _read_state(state_path)
    state["pending_pr"] = False
    _write_state(state_path, state)


Runner = Callable[[list[str]], object]


def run_consolidation_pass(
    memory_path: Path,
    agents_path: Path,
    state_path: Path,
    config: ConsolidateConfig,
    current_total_merges: int,
    *,
    runner: Runner | None = None,
    branch_name: str = "chore/consolidate-memory",
) -> dict:
    """Decide trigger, run pass, write files, open PR via runner.

    Honors plan AC #2 (one trigger = one PR; second call without new trigger is
    a no-op) and AC #3 (never pushes main directly).
    """
    if runner is None:

        def runner(cmd):
            return subprocess.run(cmd, check=True, capture_output=True)

    state = _read_state(state_path)

    if state.get("pending_pr", False):
        return {
            "status": "no-op",
            "reason": "open_consolidation_pr_suppresses_retrigger",
        }

    merges_since_last = current_total_merges - state.get(
        "merges_at_last_consolidation", 0
    )

    memory_text = memory_path.read_text(encoding="utf-8")
    memory_size_lines = len(memory_text.splitlines())

    if not should_trigger(merges_since_last, memory_size_lines, config):
        return {"status": "no-op", "reason": "below_both_thresholds"}

    agents_text = (
        agents_path.read_text(encoding="utf-8") if agents_path.exists() else ""
    )
    result = consolidate_memory(memory_text, agents_text)

    memory_path.write_text(result.new_memory_text, encoding="utf-8")
    if result.promotions:
        agents_path.write_text(result.new_agents_text, encoding="utf-8")

    runner(["git", "switch", "--create", branch_name])
    runner(["git", "add", str(memory_path), str(agents_path)])
    runner(
        [
            "git",
            "commit",
            "-m",
            "chore(consolidate): compact memory.md + promote rules",
        ]
    )
    runner(["git", "push", "-u", "origin", branch_name])
    runner(
        [
            "gh",
            "pr",
            "create",
            "--title",
            "chore(consolidate): periodic memory compaction",
            "--body",
            _build_pr_body(result),
        ]
    )

    # Per Reviewer plan must-fix #1: set pending_pr at PR open; counter only
    # advances on merge (via mark_consolidation_merged). Rejected PRs use
    # mark_consolidation_dropped to clear pending without advancing.
    state["pending_pr"] = True
    _write_state(state_path, state)

    return {
        "status": "triggered",
        "changelog": result.changelog,
        "promotions": result.promotions,
        "merges_since_last": merges_since_last,
        "memory_size_lines": memory_size_lines,
    }


def _build_pr_body(result: ConsolidationResult) -> str:
    lines = [
        "## Summary",
        "",
        "Periodic consolidation pass per #31.",
        "",
        "## Changelog",
        "",
    ]
    for entry in result.changelog:
        lines.append(f"- {entry}")
    if result.promotions:
        lines.extend(["", "## AGENTS.md Promotions", ""])
        for p in result.promotions:
            lines.append(f"- **{p['rule']}** — {p['provenance']}")
    return "\n".join(lines)
