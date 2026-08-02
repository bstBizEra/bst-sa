"""Tests for the consolidate stage (issue #31).

Nine tests cover the 6 plan ACs + Reviewer plan must-fix #1 (open-PR
suppression). Byte-preservation strengthened per Reviewer plan must-fix #3.
"""

from __future__ import annotations

from pathlib import Path

from bst_coffee.consolidate import (
    ConsolidateConfig,
    consolidate_memory,
    mark_consolidation_dropped,
    mark_consolidation_merged,
    run_consolidation_pass,
    should_trigger,
)


def test_trigger_on_cadence() -> None:
    """5 merges since last → True (plan AC #1)."""
    config = ConsolidateConfig(
        merge_cadence_threshold=5, memory_size_threshold_lines=400
    )
    assert (
        should_trigger(merges_since_last=5, memory_size_lines=100, config=config)
        is True
    )


def test_trigger_on_size() -> None:
    """Size over threshold, merges below → True (plan AC #1)."""
    config = ConsolidateConfig(
        merge_cadence_threshold=5, memory_size_threshold_lines=400
    )
    assert (
        should_trigger(merges_since_last=2, memory_size_lines=401, config=config)
        is True
    )


def test_no_trigger_below_both() -> None:
    """Under both thresholds → False (plan AC #1)."""
    config = ConsolidateConfig(
        merge_cadence_threshold=5, memory_size_threshold_lines=400
    )
    assert (
        should_trigger(merges_since_last=4, memory_size_lines=400, config=config)
        is False
    )


def test_single_pass_then_stop(tmp_path: Path) -> None:
    """Second call without a new trigger is a no-op (plan AC #2)."""
    memory_path = tmp_path / "memory.md"
    agents_path = tmp_path / "AGENTS.md"
    state_path = tmp_path / ".consolidate_state.json"
    memory_path.write_text(_minimal_memory_with_promotion(), encoding="utf-8")
    agents_path.write_text("# AGENTS\n", encoding="utf-8")
    config = ConsolidateConfig(
        merge_cadence_threshold=5, memory_size_threshold_lines=10000
    )

    calls: list[list[str]] = []

    def runner(cmd: list[str]) -> None:
        calls.append(cmd)

    first = run_consolidation_pass(
        memory_path,
        agents_path,
        state_path,
        config,
        current_total_merges=5,
        runner=runner,
    )
    assert first["status"] == "triggered"

    calls.clear()
    second = run_consolidation_pass(
        memory_path,
        agents_path,
        state_path,
        config,
        current_total_merges=5,
        runner=runner,
    )
    assert second["status"] == "no-op"
    assert calls == []


def test_no_durable_fact_lost() -> None:
    """Locked-decisions section is byte-preserved across the pass (plan AC #4 +
    Reviewer plan must-fix #3 — append-only, existing entries byte-preserved)."""
    locked_block = (
        "## Locked design decisions (don't re-litigate)\n\n"
        "- Markup: LANDED_MULTIPLIER = 1.15\n"
        "- Stack: Python + uv + pytest\n"
        "- Review model: Reviewer comments, human merges\n"
    )
    memory = (
        "# memory.md\n\n"
        "## Status\n\nIn progress.\n\n" + locked_block + "\n## Per-task learnings\n\n"
        "### #100 some-task (merged 2026-01-01)\n"
        "- What worked: nothing important\n"
    )
    result = consolidate_memory(memory, "# AGENTS\n")
    # Structural guarantee: the entire locked block appears byte-identical in
    # the output. Substring presence alone is too weak — must be the same bytes.
    assert locked_block.rstrip() in result.new_memory_text


def test_pruned_items_logged() -> None:
    """Every removed/merged entry appears in changelog (plan AC #5)."""
    memory = _memory_with_many_entries()
    result = consolidate_memory(memory, "# AGENTS\n")
    pruned = [c for c in result.changelog if c.startswith("Pruned:")]
    assert len(pruned) == 2
    assert any("#101 task-one" in c for c in pruned)
    assert any("#102 task-two" in c for c in pruned)


def test_promotion_has_provenance() -> None:
    """Each promotion includes a source line (plan AC #6)."""
    memory = (
        "## Locked design decisions\n\n- nothing\n\n"
        "## Per-task learnings\n\n"
        "### #200 promotion-source (merged 2026-01-01)\n"
        "- What worked: pre-flight math\n"
        "- Rule change (if any) → AGENTS.md: Pre-flight math "
        "(4 applications #1/#2/#3/#200)\n"
    )
    result = consolidate_memory(memory, "# AGENTS\n")
    assert len(result.promotions) == 1
    promo = result.promotions[0]
    assert promo["rule"] == "Pre-flight math"
    assert "Source:" in promo["provenance"]
    assert "#1/#2/#3/#200" in promo["provenance"]
    assert "Pre-flight math" in result.new_agents_text
    assert "Source:" in result.new_agents_text


def test_never_autocommits(tmp_path: Path) -> None:
    """Path opens a PR; never pushes to main (plan AC #3)."""
    memory_path = tmp_path / "memory.md"
    agents_path = tmp_path / "AGENTS.md"
    state_path = tmp_path / ".consolidate_state.json"
    memory_path.write_text(_minimal_memory_with_promotion(), encoding="utf-8")
    agents_path.write_text("# AGENTS\n", encoding="utf-8")
    config = ConsolidateConfig(
        merge_cadence_threshold=5, memory_size_threshold_lines=10000
    )

    calls: list[list[str]] = []

    def runner(cmd: list[str]) -> None:
        calls.append(cmd)

    result = run_consolidation_pass(
        memory_path,
        agents_path,
        state_path,
        config,
        current_total_merges=5,
        runner=runner,
    )
    assert result["status"] == "triggered"

    for cmd in calls:
        if cmd[:2] == ["git", "push"]:
            assert "main" not in cmd[2:], f"illegal push to main: {cmd}"
        if cmd[:1] == ["gh"]:
            assert cmd[1:3] != ["pr", "merge"], f"illegal auto-merge: {cmd}"

    pr_creates = [c for c in calls if c[:3] == ["gh", "pr", "create"]]
    assert len(pr_creates) == 1


def test_open_pr_suppresses_retrigger(tmp_path: Path) -> None:
    """Open consolidation PR suppresses re-trigger; counter only resets on merge
    (Reviewer plan must-fix #1)."""
    memory_path = tmp_path / "memory.md"
    agents_path = tmp_path / "AGENTS.md"
    state_path = tmp_path / ".consolidate_state.json"
    memory_path.write_text(_minimal_memory_with_promotion(), encoding="utf-8")
    agents_path.write_text("# AGENTS\n", encoding="utf-8")
    config = ConsolidateConfig(
        merge_cadence_threshold=5, memory_size_threshold_lines=10000
    )

    calls: list[list[str]] = []

    def runner(cmd: list[str]) -> None:
        calls.append(cmd)

    first = run_consolidation_pass(
        memory_path,
        agents_path,
        state_path,
        config,
        current_total_merges=5,
        runner=runner,
    )
    assert first["status"] == "triggered"
    pr_creates = [c for c in calls if c[:3] == ["gh", "pr", "create"]]
    assert len(pr_creates) == 1

    # More merges happen but the prior PR hasn't merged yet — must NOT open a
    # second PR; counter must not advance.
    calls.clear()
    second = run_consolidation_pass(
        memory_path,
        agents_path,
        state_path,
        config,
        current_total_merges=10,
        runner=runner,
    )
    assert second["status"] == "no-op"
    assert second["reason"] == "open_consolidation_pr_suppresses_retrigger"
    assert calls == []

    # Simulate rejection (close-without-merge): counter still unchanged so
    # drift detection resumes from the same baseline.
    mark_consolidation_dropped(state_path)
    calls.clear()
    third = run_consolidation_pass(
        memory_path,
        agents_path,
        state_path,
        config,
        current_total_merges=10,
        runner=runner,
    )
    assert third["status"] == "triggered"

    # Now simulate successful merge: counter advances to current_total_merges,
    # next call (without new merges) is below threshold.
    mark_consolidation_merged(state_path, current_total_merges=10)
    calls.clear()
    fourth = run_consolidation_pass(
        memory_path,
        agents_path,
        state_path,
        config,
        current_total_merges=10,
        runner=runner,
    )
    assert fourth["status"] == "no-op"
    assert fourth["reason"] == "below_both_thresholds"


def _minimal_memory_with_promotion() -> str:
    return (
        "# memory.md\n\n"
        "## Locked design decisions\n\n- Stack: Python + uv + pytest\n\n"
        "## Per-task learnings\n\n"
        "### #50 promote-source (merged 2026-01-01)\n"
        "- What worked: example\n"
        "- Rule change (if any) → AGENTS.md: Example rule "
        "(3 applications #1/#2/#50)\n"
    )


def _memory_with_many_entries() -> str:
    return (
        "## Locked design decisions\n\n- nothing\n\n"
        "## Per-task learnings\n\n"
        "### #101 task-one (merged 2025-01-01)\n- What worked: a\n\n"
        "### #102 task-two (merged 2025-02-01)\n- What worked: b\n\n"
        "### #103 task-three (merged 2025-03-01)\n- What worked: c\n\n"
        "### #104 task-four (merged 2025-04-01)\n- What worked: d\n\n"
        "### #105 task-five (merged 2025-05-01)\n- What worked: e\n"
    )
