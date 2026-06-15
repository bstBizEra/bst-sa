# `bst-coffee` — usage guide

A command-line tool for **costing and pricing a green-coffee export** out of Laos:
farm-gate price → processing → **EXW** → **delivered** (FOB or DAP-bonded), plus an
**ICO-benchmark pricing** view that compares your delivered **COST** against a realized
**PRICE** and reports the **MARGIN**.

> Every command and number in this guide was produced by running the real CLI
> (`bst-coffee` / `python -m bst_coffee.cli`). The cost-model basis is documented in
> [`docs/research/coffee-export-cost-model.md`](research/coffee-export-cost-model.md).

---

## 1. Install

`bst-coffee` ships as a wheel attached to a **GitHub Release** (built by the release
workflow on each `vX.Y.Z` tag). The repo is **private**, so authenticate `gh` first.

```bash
# one-time: authenticate to the private repo
gh auth login            # or: export GH_TOKEN=<a token with repo read access>

# download the latest release wheel (replace with the current version)
gh release download v0.32.2 -R BizEraERP/bst-sa -p '*.whl'

# run it without a manual venv (uvx fetches deps into an ephemeral env)
uvx --from ./bst_coffee-0.32.2-py3-none-any.whl bst-coffee quote --help
```

Prefer a persistent install? `uv tool install ./bst_coffee-0.32.2-py3-none-any.whl`
(or `pip install ./bst_coffee-*.whl` in a venv) gives you a `bst-coffee` command on
your PATH. From a source checkout you can also run `uv run bst-coffee …` or
`uv run python -m bst_coffee.cli …`.

> All examples below use `bst-coffee …`; substitute your install form
> (`uvx --from ./<wheel> bst-coffee …` / `uv run bst-coffee …`) as needed.

---

## 2. What it computes (the mental model)

**The cost build-up** (all per **kg of green coffee**, in USD):

```
farm-gate price (per PURCHASED kg, e.g. LAK)
  ÷ FX rate                → USD per purchased kg
  × conversion ratio       → raw bean cost per kg GREEN (processing loses weight)
  + processing fees        → wet / hulling / grading (which apply depends on --entry)
  ÷ (1 − reject%)          → spread rejects over the sellable kg
  + packaging + warehousing
  = EXW cost base
  ÷ (1 − margin)           → EXW  (the cost-plus factory-gate price)
  + logistics add-ons      → inland, clearance, docs, border, transit, + THC or bonded
  (+ export levy %)
  = DELIVERED  (FOB Laem Chabang, or DAP-bonded Binh Duong, or EXW itself)
```

**ICO-benchmark pricing** (shown only when you pass `--ico-price`): your real export
**selling price is anchored to the ICO benchmark, not to cost-plus**:

```
PRICE  = ICO_reference (USD/kg) × (1 + differential)      # default differential −0.30
COST   = the PURE delivered build-up (margin stripped to 0, for the chosen mode)
MARGIN = PRICE − COST   (USD/kg)   and   (PRICE − COST) / PRICE   (% of revenue)
```

The MARGIN is reported **negative honestly** if `PRICE < COST` (a "selling below cost"
signal) — it is never clamped.

---

## 3. `bst-coffee quote` — full flag reference

Verify any time with `bst-coffee quote --help`. All fee/logistics flags are **USD per
kg green**; all `*-pct` flags are fractions in `[0, 1)`.

**Required — what & how much you bought**

| Flag | Values | Meaning |
|---|---|---|
| `--entry` | `cherry` \| `natural` \| `parchment` \| `green` | purchase basis / entry point (selects the conversion ratio + which processing stages apply) |
| `--type` | `arabica` \| `robusta` | coffee type |
| `--farm-gate` | number | price per **purchased** kg, in `--currency` |

**Currency & FX** (farm-gate → USD)

| Flag | Default | Meaning |
|---|---|---|
| `--currency` | `LAK` | `LAK` (converted to USD via the FX rate) or `USD` (no conversion) |
| `--rate` | — | explicit USD→LAK rate (bypasses the cache/fetch) |
| `--live-rate` | — | cache-aware rate: serve a fresh cache, else fetch from BCEL |
| `--refresh-rate` | — | force a fresh BCEL fetch, ignoring cache TTL |

*(`--rate` / `--live-rate` / `--refresh-rate` are mutually exclusive. With no FX flag on
a LAK price, the last-known default rate is used and printed.)*

**Conversion, rejects, processing & markup**

| Flag | Default | Meaning |
|---|---|---|
| `--conversion-ratio` | per entry×type | purchased kg per 1 kg green (overrides the default) |
| `--reject-pct` | `0.08` | reject fraction at grading |
| `--wet` `--hulling` `--grading` | per entry | processing fees (only the stages your `--entry` uses contribute) |
| `--packaging` `--warehousing` | est. | packaging; warehousing/financing |
| `--margin` | `0.20` | exporter gross margin for the cost-plus EXW/delivered lines |

**Delivery mode & logistics add-ons** (see §4)

| Flag | Default | Meaning |
|---|---|---|
| `--delivery-mode` | `fob_laem_chabang` | `exw` \| `fob_laem_chabang` \| `dap_bonded_binh_duong` |
| `--inland` `--clearance` `--docs` `--border` `--transit` | est. | the overland add-ons (Lao origin → border → destination) |
| `--thc` | est. | foreign-port terminal handling (FOB mode only) |
| `--bonded-delivery` | est. | bonded-warehouse in-gate delivery/handling (`dap_bonded_binh_duong` only) |
| `--export-levy-pct` | `0` ⚠ | export levy as a fraction of delivered-before-levy (see §7) |

**ICO-benchmark pricing** (adds the COST/PRICE/MARGIN block)

| Flag | Default | Meaning |
|---|---|---|
| `--ico-price` | — | ICO benchmark value in its native unit (a per-run market input) |
| `--ico-unit` | `auto` | `auto` (arabica→`usc_lb` ICE 'C', robusta→`usd_mt` London), or force `usc_lb`/`usd_mt` |
| `--ico-differential` | `-0.30` | Lao-origin price differential vs the benchmark, `(-1, ∞)` |

**Quantity & output**

| Flag | Meaning |
|---|---|
| `--qty-mt` / `--qty-kg` | a quantity → adds a total column (mutually exclusive) |
| `--out PATH` | also write the full itemized breakdown as a one-row CSV (stdout unchanged) |
| `--config PATH` | TOML config (default: `./bst-coffee.toml` if present — see §5) |

Every printed price line shows **USD/kg | USD/MT | USD/container (19,200 kg)**, plus a
`USD total` column when you pass a quantity.

---

## 4. Delivery modes

The mode selects **which post-EXW logistics add-ons apply**:

| Mode | Delivered = EXW + … | Use when |
|---|---|---|
| `exw` | (nothing — EXW *is* the delivered price) | buyer collects at the factory gate; you want the bare gate price |
| `fob_laem_chabang` *(default)* | inland + clearance + docs + border + transit + **THC** | ocean export via the Thai port (Laem Chabang) — no vessel/ocean freight included |
| `dap_bonded_binh_duong` | inland + clearance + docs + border + transit + **bonded-delivery** (no THC) | delivered to **LDC's customs-bonded warehouse** in Binh Duong, Vietnam (import duty/VAT suspended at bond; buyer clears later) |

In `exw` mode only the EXW line prints (no second delivered line). For the other two,
EXW prints first, then the labeled delivered line.

---

## 5. Config file — `bst-coffee.toml`

Put a `bst-coffee.toml` in your working directory (auto-discovered) or pass
`--config PATH`. **Precedence per setting: CLI flag > config > built-in default.**
Unknown keys inside a known table are rejected (a typo would silently drop your
override); unknown top-level tables are ignored (forward-compat).

Tables relevant to `quote`:

- **`[processing]`** — `wet`, `hulling`, `grading`, `packaging`, `warehousing` (USD/kg green).
- **`[export]`** — `conversion_ratio`, `reject_pct`, `margin`, `export_levy_pct`,
  `inland`, `clearance`, `docs`, `border`, `transit`, `thc`, `delivery_mode`,
  `bonded_delivery`, `ico_differential`.

```toml
[processing]
hulling = 0.12
grading = 0.10

[export]
delivery_mode   = "dap_bonded_binh_duong"
transit         = 0.07
bonded_delivery = 0.03
ico_differential = -0.30
export_levy_pct  = 0.0     # ⚠ confirm (see §7)
```

A starter config for the **`report`** (import landed-cost) side lives at
[`docs/bst-coffee.example.toml`](bst-coffee.example.toml) — copy it to
`bst-coffee.toml` and edit. (`[landed]`/`[report]` apply to `bst-coffee report`, the
legacy import direction; `quote` uses `[processing]`/`[export]`.)

---

## 6. Worked example — the real margin analysis

**Scenario:** parchment Arabica, bought at **25,000 LAK/kg** (FX 21,700 LAK/USD),
priced against a live **ICO 'C' ≈ 254 USc/lb** benchmark at the default **−30%**
Lao-origin differential. We compare **DAP-bonded (LDC Binh Duong)** vs **FOB (Laem
Chabang)**, and **export-tax 0% vs 10%**.

```bash
bst-coffee quote --entry parchment --type arabica \
  --farm-gate 25000 --currency LAK --rate 21700 \
  --delivery-mode dap_bonded_binh_duong --ico-price 254 --export-levy-pct 0
```

```
parchment · arabica · farm-gate 25000.0 LAK/kg
FX rate (USD→LAK): 21700.0 (explicit --rate) → 1.1521 USD/kg purchased
EXW: 2.4556 USD/kg | 2455.56 USD/MT | 47146.75 USD/container (19200 kg)
DAP bonded (LDC Binh Duong): 2.6856 USD/kg | 2685.56 USD/MT | 51562.75 USD/container (19200 kg)
ICO pricing (delivery: DAP bonded (LDC Binh Duong)):
  delivered COST:    2.1944 USD/kg   (pure build-up, no markup)
  ICO reference:     5.5997 USD/kg   (254 usc_lb)
  PRICE (ICO+diff):  3.9198 USD/kg   (differential -0.3)
  MARGIN:            1.7254 USD/kg   (44.0%)
```

Re-running with `--export-levy-pct 0.10` (a 10% export tax) and with
`--delivery-mode fob_laem_chabang` gives the comparison below. The **PRICE is the same
in all three** (it is ICO-anchored, 3.9198 USD/kg); only the **COST** moves, so the
margin is what changes. Per-container figures are the per-kg margin × the 19,200 kg
container the CLI uses for its per-container lines.

| Scenario | Delivered COST (USD/kg) | PRICE ICO−30% (USD/kg) | MARGIN (USD/kg) | MARGIN % | MARGIN / 20ft container (19,200 kg) |
|---|---|---|---|---|---|
| **FOB Laem Chabang**, levy 0% | 2.1494 | 3.9198 | **1.7704** | **45.2%** | **$33,991.68** |
| **DAP-bonded Binh Duong**, levy 0% | 2.1944 | 3.9198 | **1.7254** | **44.0%** | **$33,127.68** |
| **DAP-bonded Binh Duong**, levy 10% | 2.4139 | 3.9198 | **1.5059** | **38.4%** | **$28,913.28** |

**Reading it:** at a 254 USc/lb ICO 'C' benchmark the math is healthy — ~44–45% gross
margin at a 0% levy. The **export tax is the single biggest swing**: a 10% levy cuts the
DAP-bonded margin from 44.0% to 38.4% (≈ **$0.22/kg**, ≈ **$4,200 per container**). DAP-
bonded costs slightly more than FOB (the bonded-delivery leg replaces port THC) but
delivers all the way to LDC's warehouse.

> Add `--out quote.csv` to any of these to also dump the full itemized breakdown
> (every line item + the ICO columns) as a one-row CSV for a spreadsheet.

---

## 7. ⚠ Inputs to confirm with the operator

Several defaults are **labeled estimates** — the model warns on stderr and **every one
is overridable** by a flag or config:

- **Export levy — defaults to 0%** (`--export-levy-pct`). Lao green-coffee export may be
  zero-rated **or** carry ~10% unfinished-goods VAT. This is the biggest single line
  (~$0.22/kg, ~$4,200/container at this price). **Confirm with Lao Customs.**
- **Lao-origin differential — defaults to −30%** (`--ico-differential`). The realized
  price is `ICO × (1 + differential)`. Confirm your **buyer's actual differential**.
- **Farm-gate price** (`--farm-gate`) — a **required input**; the kip has devalued, so
  pair every LAK figure with the **FX rate** you used.
- **Binh-Duong route estimates** — `--transit` (Lao border → Thu Dau Mot) and
  `--bonded-delivery` are placeholder estimates pending a real freight quote.

The cost-model assumptions, ranges, and sources are documented in
[`docs/research/coffee-export-cost-model.md`](research/coffee-export-cost-model.md).
