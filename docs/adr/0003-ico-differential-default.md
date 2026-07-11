<!--
ADR convention (MADR-lite — Markdown Any Decision Records, trimmed).
File: docs/adr/NNNN-kebab-title.md, with NNNN a zero-padded sequential number.
Sections: Title · Status · Context · Decision · Consequences (plus any
decision-specific sections, e.g. trigger criteria). Status vocabulary:
Proposed / Accepted / Superseded by ADR-NNNN. This preamble is the
self-documenting format spec for ADR-0002+; the index lives in README.md.
-->

# ADR-0003: ICO-Differential Default Calibration

## Status

Accepted — Option C (doc-only fix). Implementation: update ico_pricing.py comment, add channel-range table to docs, update CLI help text. Closes #309 on implementing PR. SARCHI 2026-06-28.

## Context

### The flag and its default

`bst-coffee` quotes an export price as `ICO-benchmark × (1 + differential)`.
The differential is set via `--ico-differential` (CLI) or `[export].ico_differential`
(config), resolving through the chain `flag > config > DEFAULT_ICO_DIFFERENTIAL`.

The constant is defined in `src/bst_coffee/ico_pricing.py:21`:

```python
# Lao-origin discount: realized price ≈ 30% below the ICO benchmark. A labeled,
# overridable estimate with the "⚠ confirm with your buyer" posture of export_levy.
DEFAULT_ICO_DIFFERENTIAL: float = -0.30
```

This propagates to `ExportParams.ico_differential` (`export_cost.py:136`) and the
`--ico-differential` help text in `cli.py:342` and `cli.py:514`:

```
(default -0.30 → ICO × 0.70); flag > [export].ico_differential > -0.30
```

The −0.30 was set as a placeholder conservative discount at the time the ICO-pricing
feature was first coded (issue #244), before any channel-specific data was available.

### What RWAE 2023 shows

Research on World Agricultural Economy, Vol 4 Issue 4, December 2023,
"Mapping the Coffee Value Chain in Lao PDR"
(<https://doi.org/10.36956/rwae.v4i4.938>) provides validated green-coffee prices for
the Lao export channel at 15,000 LAK/USD FX, wash processing, Thailand-market basis:

| Channel | Green price (USD/kg) | vs ICO robusta (USD 4.86/kg) | Implied differential |
|---|---|---|---|
| Commodity robusta → Thailand (RWAE 2023) | ~6.00 | **+23%** (premium) | +0.23 |
| Specialty arabica → EU / Japan (FOB range) | 8.80–15.40 | +81% to +217% | +0.81 to +2.17 |
| **Current default (−30% placeholder)** | ~3.40 at 4.86 ref | −30% (discount) | **−0.30** |

The default implies USD 3.40/kg realized vs the Thailand-channel real of USD 6.00/kg,
producing thin 2–8% model margins where the real channel yields ~44–48%. This was
confirmed by two-scenario validation in
`docs/research/lao-coffee-market-intel.md § Value-chain prices + bst-coffee validation
(RWAE 2023)` (issue #309 Stage-Gate trigger).

### Why no single "correct" default exists

The differential is **highly channel-specific**:
- Commodity robusta → Vietnam re-export sits at a different level than Thailand.
- Specialty arabica → Germany or Japan can reach auction-level premiums.
- The operator's actual buyer agreement is the only authoritative source.

No constant — 0.0, −0.30, or anything in between — correctly covers all channels.
The question is therefore not "what is the right default?" but "how should the model
communicate that no default is trustworthy without sacrificing operability?"

### Options considered

| Option | Description | Lean Gate verdict |
|---|---|---|
| **A** — Change default to 0.0 | Replace −0.30 with 0.0 (par with ICO benchmark) | Substitutes one miscalibrated placeholder for another; still wrong for most channels |
| **B** — Remove default, require explicit flag | No `DEFAULT_ICO_DIFFERENTIAL`; `--ico-differential` becomes required | Breaking change for existing scripts and quick estimates; maximum friction for minimum gain |
| **C** — Doc-only: surface channel ranges, keep −0.30 as labelled conservative floor | Document channels in USAGE/cost-model doc; update the constant comment; keep value | Preserves operability and backward compat; corrects the documentation; aligns with Lean Gate |

## Decision

**Adopt Option C — documentation-only fix.**

Keep `DEFAULT_ICO_DIFFERENTIAL = -0.30` as the **conservative floor**, not a market
estimate. The value does not change. The fix is in what the documentation says about it:

1. **Update the inline comment** in `src/bst_coffee/ico_pricing.py` from the current
   "Lao-origin discount ≈ 30% below ICO" framing to a "conservative floor — NOT a
   market estimate; confirm with buyer; real channels vary from −30% to +200%+" label.

2. **Add a channel-range table** to `docs/research/coffee-export-cost-model.md` (the
   cost-model reference doc) showing the validated ranges from RWAE 2023 and the
   specialty FOB range from LCA intel, with the operator's actual buyer agreement as
   the recommended input.

3. **Update the CLI help text** for `--ico-differential` in `cli.py` to reference
   channel ranges and explicitly describe −0.30 as a conservative floor, not a survey
   of actual Lao prices.

No behavioral change. No API change. No default value change. Backward-compatible.

### Rationale over the alternatives

**Why not A?** Changing to 0.0 just moves the marker — it is still miscalibrated for
every channel in the table. An operator who sees `(default 0.0 → ICO × 1.00)` has no
more context than before; the number is only better by accident for the Thailand
commodity channel. Misrepresenting "par" as a market default is no more honest than
misrepresenting "−30%" as one.

**Why not B?** Requiring the flag makes every quick estimate fail without a flag they
don't know how to set. The -0.30 floor at least produces a runnable conservative output
that an operator can sanity-check. Breaking the zero-flag path conflicts with the Lean
Gate posture (minimum viable friction for the current user base).

**Why C is sufficient?** The existing posture in the code is already correct in spirit —
"A labeled, overridable estimate with the '⚠ confirm with your buyer' posture" — but
that spirit is only in the source code comment, not in the documentation or help text
that operators actually read. Moving the channel-range context to USAGE / help text
converts a hidden caveat into a visible one, which is what the Stage-Gate was
triggered to achieve. The code behavior does not need to change for the documentation
fix to be effective.

### Channel-range table (normative, for USAGE / help text)

The following table is the canonical reference to include in documentation and help
text. Sources: RWAE 2023 (Thailand channel); LCA intel 2025 (arabica FOB); ICO 2025
global reference.

| Channel | Typical realized green price | vs ICO robusta ref (4.86) | Suggested differential |
|---|---|---|---|
| Commodity robusta → Vietnam / Thailand | ~6.00 USD/kg | **+23%** | +0.15 to +0.25 |
| Commodity robusta → domestic / regional low | ~4.50–5.00 USD/kg | −8% to +3% | −0.10 to +0.03 |
| Specialty arabica → Thailand / China | ~8.80–10.00 USD/kg | +81% to +106% | +0.80 to +1.05 |
| Specialty arabica → EU / Japan FOB | ~10.00–15.40 USD/kg | +106% to +217% | +1.05 to +2.20 |
| **Conservative floor (current default)** | ~3.40 USD/kg at 4.86 ref | −30% | **−0.30** |
| **Best practice: operator's buyer agreement** | n/a — operator-supplied | n/a | `--ico-differential <value>` |

## Acceptance criteria

- [ ] `src/bst_coffee/ico_pricing.py` comment on `DEFAULT_ICO_DIFFERENTIAL` updated to
  label it as a conservative floor, NOT a market estimate, with channel-range
  pointer. No value change.
- [ ] `docs/research/coffee-export-cost-model.md` (or USAGE.md) includes the
  channel-range table above.
- [ ] `cli.py` `--ico-differential` help text updated in both `quote` and `export-cost`
  subcommand argument definitions (lines ~342 and ~514) to describe −0.30 as a
  conservative floor and reference channel ranges.
- [ ] No tests broken; no default value changed; no API change.
- [ ] Issue #309 closed by the implementing PR.

## Consequences

**Positive**
- Operators reading the help text or USAGE doc will see the validated channel ranges
  before running a quote, not after reading source code.
- The −0.30 conservative floor remains valid and safe for quick sanity-checks; nothing
  breaks.
- Backward-compatible: no flag renaming, no required-argument change, no constant
  change.
- Cheap and reversible — doc-only; three files touched.

**Negative / limits**
- The default value is still wrong for every real channel. An operator who never reads
  the docs will still get a misleading low margin. This ADR does not eliminate that
  risk; it reduces it by surfacing the caveat at the point of use (help text).
- If a future data-collection effort produces a statistically defensible Lao-channel
  median differential, revisiting Option A or B with that evidence base would be
  appropriate. This ADR should be superseded at that point.

## Sources

- RWAE 2023: <https://doi.org/10.36956/rwae.v4i4.938>
- `docs/research/lao-coffee-market-intel.md § Value-chain prices + bst-coffee
  validation (RWAE 2023)`
- `src/bst_coffee/ico_pricing.py:21` — `DEFAULT_ICO_DIFFERENTIAL`
- Issue #309 (Stage-Gate trigger)
