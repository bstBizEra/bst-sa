# Lao coffee market intel (LCA + sector)

> **Market reference that informs `bst-coffee` — NOT a build trigger.** Coach-gathered
> web intel on the Lao coffee sector (Lao Coffee Association + national figures),
> captured under the Research & Awareness procedure (`DEC-RESEARCH-AWARENESS-001`,
> `docs/governance/research-awareness-procedure.md`). Classified **Aware**: it
> *validates and sharpens* the assumptions behind `bst_coffee` (`docs/research/coffee-export-cost-model.md`),
> it does **not** authorize any code change. Figures are external estimates (mostly
> 2023–2025, LCA-member-scoped where noted); confirm before relying on any number.

```
Awareness: Lao coffee market (LCA + national production / export / price intel)
Source: laoscoffee.org/lca, laoscoffee.org/markets-exports, laocoffeeboard.org,
        en.wikipedia.org/wiki/Coffee_production_in_Laos, kpl.gov.la (Geisha auction),
        blog.deepbeez.com/laos-coffee-industry
Captured: 2026-06-24
Summary: SE Asia's #3 producer (~20–24k t/yr, 95%+ Bolaven); green beans ~85% of
         exports; Asia 98.5% of volume (Vietnam re-export dominant), specialty to
         Thailand/Germany/Japan. Validates the farm-gate→green→FOB model and the
         buyer-differential (commodity-low vs specialty-high) input.
Stage-map: market reference for bst_coffee export-cost / quote (#228) — no stage entry
Score: value = sharpens existing model inputs; cost = 0 (a doc); fit = high (directly
       on the coffee P&L domain). Lean Gate: fund as awareness; reject as a build trigger.
Level: Aware
Record: this note   Owner: Coach (web gather) + bst-sa-agent (capture)
```

## 1. Organisations

- **Lao Coffee Association (LCA)** — a coffee-sector **member body** based in **Pakse**
  (Champasak); runs the **annual Lao coffee competition**. Web presence:
  [laoscoffee.org/lca](https://laoscoffee.org/lca) + a Facebook page (login-walled, so
  **not capturable** here).
- **Lao Coffee Board / CNCL** — the national **sector body**:
  [laocoffeeboard.org](https://laocoffeeboard.org).

## 2. Production

- **~1,000,000 × 60 kg bags/yr** ≈ **20,000–24,000 t/yr** green — **SE Asia's #3**
  producer (after Vietnam and Indonesia).
- **95%+ from the Bolaven Plateau** — Champasak / Sekong / Attapeu / Salavan.
- **Arabica : Robusta ≈ 50 : 50** and **arabica is rising** (historically the mix was
  closer to ~5k arabica : ~15k robusta).
- Quality signal: **cherries processed within ~8 h** of picking.

## 3. Exports (2023, LCA-member-scoped)

- **> 24,000 t** for **~USD 60M** (LCA members).
- **Destination split by volume:** **Asia 98.5%**, **Europe 1.5%**, **Americas 0.02%**.
  - **Vietnam** dominates as a **re-export** channel (~**12,190 t**).
  - **Thailand** buys **arabica**; also **China** and **Japan**.
  - **Europe** ≈ Germany (the 1.5%).
- **Green beans ≈ 85% of exports** — green is the dominant traded form (the basis of the
  farm-gate → green → FOB model in `coffee-export-cost-model.md`).
- **Instant-coffee segment** projected at **~USD 158.4M by 2025** (a separate
  value-added stream, not green trade).

## 4. Prices

- **Green specialty arabica (FOB):** ~**USD 4–7/lb** ≈ **USD 8.80–15.40/kg**.
- **2025 global reference:** arabica ~**USD 8.47/kg**, robusta ~**USD 4.86/kg**.
- **Specialty auction (Geisha):** up to **USD 37.6/kg** (kpl.gov.la auction report).
- **Farm-gate price: NOT published** — this is the **open data gap**. It is the operator
  input the live P&L still needs (see Next action).

## 5. Players

- **Dao Heuang Group** — market leader.
- **Miracle Lao Coffee**
- **CPC (Bolaven coop)**
- **Lao Mountain Coffee**

## 6. Relevance to bst-coffee

This intel **validates the model assumptions** already encoded in `bst_coffee`:

- **ICO-anchored / reference pricing** (#244) — the 2025 arabica ~8.47 / robusta ~4.86
  reference numbers corroborate the ICO-anchored pricing path.
- **Arabica vs robusta** split — the ~50:50 mix and separate price bands match the
  per-type conversion/pricing the model already separates.
- **Bolaven origin** — confirms the single-origin sourcing assumption (95%+).
- **Green-bean = dominant trade form** (~85%) — confirms the **farm-gate → green → FOB**
  cost flow is the right spine (vs an import landed-cost model).

It also **sharpens the buyer-differential input**: destinations split into a
**commodity-low** tier (Vietnam re-export) vs a **specialty-high** tier
(Thailand arabica / Germany / Japan, up to Geisha auction levels) — useful when modelling
the FOB price a given buyer supports.

## Sources

- [laoscoffee.org/lca](https://laoscoffee.org/lca) — LCA org / competition
- [laoscoffee.org/markets-exports](https://laoscoffee.org/markets-exports) — export figures
- [laocoffeeboard.org](https://laocoffeeboard.org) — national sector body
- [en.wikipedia.org/wiki/Coffee_production_in_Laos](https://en.wikipedia.org/wiki/Coffee_production_in_Laos) — production overview
- [kpl.gov.la](https://kpl.gov.la) — Geisha specialty auction report
- [blog.deepbeez.com/laos-coffee-industry](https://blog.deepbeez.com/laos-coffee-industry) — industry summary

## Value-chain prices + bst-coffee validation (RWAE 2023)

```
Source: Research on World Agricultural Economy, Vol 4 Issue 4, December 2023
        "Mapping the Coffee Value Chain in Lao PDR"
        https://doi.org/10.36956/rwae.v4i4.938
FX assumption used in study: 15,000 LAK/USD
Processing basis: wash processing; green export price = Thailand market
Captured: 2026-06-24
Level: Aware (data only; no build authorised)
```

### Value-chain table (output value / net value-add, USD/kg)

| Actor | Product | Output value (USD/kg) | Net value-add (USD/kg) | LAK reference |
|---|---|---|---|---|
| Farmer | Red cherry | 0.67 | 0.27 | ~10,000 LAK/kg cherry |
| Farmer | Dry parchment | 4.00 | 2.18 | ~60,000 LAK/kg |
| Collector | Cherry | 0.69 | 0.02 | — |
| Collector | Parchment | 4.33 | 0.31 | — |
| Exporter | Green coffee | 6.00 | 1.13 | — |
| Processor | Roasted | 18.67 | 2.67 | — |
| Coffee shop | Espresso | 51.92 | 22.87 | — |

### Export-tax classification

Lao green-coffee export carries **0% or 10% VAT** depending on customs classification:
- **0%** — VAT-exempt unprocessed agricultural product.
- **10% VAT** — if classified as a natural resource that is not a finished good.

The `bst-coffee` model's 0 / 10% toggle is **correctly calibrated** for this ambiguity.
Classification must be confirmed with Lao Customs for any live shipment.

### bst-coffee model validation (cherry/robusta, 10,000 LAK/kg, FX 21,700 LAK/USD)

Two scenarios were run against the RWAE study figures:

| Scenario | Green price | EXW margin | FOB margin | DAP margin | Breakeven ceiling |
|---|---|---|---|---|---|
| Model default (−30% ICO differential) | USD 3.40/kg | thin 2–8% | thin 2–8% | thin 2–8% | 6,308 LAK/kg |
| RWAE study (real Thailand-channel green) | USD 6.00/kg | 48% | 45% | 44% | 13,569 LAK/kg |

**Finding:** the model arithmetic is mechanically correct. The **−30% ICO-differential
default is miscalibrated** for the commodity-robusta-to-Thailand channel: the real
Thailand price (~USD 6.00/kg green per RWAE) sits at **par-to-premium** vs the robusta
global reference (USD 4.86/kg, ICO 2025), not at a 30% discount.

Context for the full price range:
- **Commodity robusta → Vietnam/Thailand:** real green ~USD 6.00/kg (RWAE, Thailand market).
- **Specialty arabica → EU/Japan FOB:** USD 8.80–15.40/kg (see Section 4 above).

### Stage-Gate candidate flag

> **FLAG — STAGE-GATE CANDIDATE (code change, do NOT action here):**
> The `−30%` ICO-differential default in `bst_coffee` is miscalibrated for the
> commodity-robusta-to-Thailand channel. Real price is ~par-to-premium vs robusta
> global, not −30%.
>
> **Options for ARCHI verdict:**
> 1. Change the default to 0% (or +5%) for robusta/Thailand channel.
> 2. Keep −30% as a conservative floor and document per-channel ranges in the model.
>
> **This note does NOT authorise the change.** Requires an Accepted ADR / `DEC-*` per
> `DEC-RESEARCH-AWARENESS-001` before any code edit.

## Next action

**AWARE / reference only.** The **farm-gate price remains the operator input gap** for a
live P&L — it is **not published** in any of the sources above and must be supplied by the
operator. **No build** is authorized by this note; promoting any of this to work requires
an Accepted ADR / `DEC-*` per `DEC-RESEARCH-AWARENESS-001`.

The **−30% differential default** is additionally flagged as a Stage-Gate candidate (see
above section); it also requires an Accepted ADR before any code change.
