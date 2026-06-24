# Coffee export cost build-up model (Laos → Laem Chabang)

> The documented basis for `bst_coffee.export_cost` and `bst-coffee quote` (#228).
> Distilled from a 4-agent research sweep (2026-06-14) + the #228 issue scope.
> **Every reference number below is a labeled ESTIMATE, overridable** via a CLI flag
> or the `[export]` / `[processing]` config table. Laos-specific data is thin and
> often stale (2020–21); confirm current figures before relying on a quote.

## 1. Direction & scope

The operator is an **exporter**, not an importer: buy coffee from Lao farmers → hire
factories to process it → export green beans. So the cost flows **farm-gate (LAK) →
processing (with conversion losses) → EXW (factory gate, USD) → FOB foreign port
(Laem Chabang, USD)** — the opposite of the #220 *import* landed-cost model (ICO price
→ +freight/duty/VAT → LAK), which is retained only as legacy.

- **Incoterms in scope:** **EXW** (factory gate) and **FOB** (Laem Chabang). FCA / CFR
  / CIF are out of v1.
- **Types:** Arabica (washed) and Robusta — separate conversion ratios, fees, pricing.
- **Route:** Laos → Thailand → Laem Chabang (the practical sea gateway; Laos is
  landlocked).
- **Unit:** the engine works entirely in **USD per kg green**; per-MT (×1000) and
  per-container (×`CONTAINER_KG`) are presentation only.

## 2. The four entry points & the conversion math

The operator may purchase at any of four stages; each implies a different green-bean
**conversion ratio** (purchased kg per 1 kg green) and a different set of processing
stages still to pay for. We use one canonical field, `conversion_ratio` =
**purchased kg per 1 kg of green** (one multiply; matches the "÷5.5 cherry" intuition).

| Buy as | conversion_ratio (Arabica / Robusta) | derivation | stages still paid |
|---|---|---|---|
| Fresh **cherry** | 5.5 / 5.0 | ~5.5 kg washed Arabica cherry → 1 kg green (Robusta natural ~5.0) | wet + hulling + grading |
| **Natural** (dried cherry) | 2.0 | ~2 kg dried cherry → 1 kg green | hulling + grading |
| Dried **parchment** | 1.25 | ICO hull-loss factor green = parchment × **0.80** → ratio = 1/0.80 = **1.25** | hulling + grading |
| Already **green** | 1.0 | no mass loss | grading (re-grade/sort) only |

So `raw_cost_usd_per_green_kg = farm_gate_usd × conversion_ratio`. The conversion ratio
(and the reject % below) swing the landed cost more than any single fee — they are the
headline inputs.

## 3. Reject % at grading

A fraction of beans is rejected at grading (~3–10%). Because the rejects are paid for
but not sold, the cost is spread over the **sellable** kg: `÷ (1 − reject_pct)`, applied
to `raw + applicable processing` (rejection happens at grading, so packaging /
warehousing — which apply per sellable kg — sit *after* the reject divide).

## 4. EXW build-up (USD/kg green)

```
raw = farm_gate_usd × conversion_ratio
+ wet        (cherry only)
+ hulling    (cherry / natural / parchment)
+ grading    (all entry points)
= pre_reject
÷ (1 − reject_pct)
+ packaging  (GrainPro + jute)
+ warehousing / financing
= exw_cost_base          ← the pure cost
÷ (1 − margin)           ← exporter gate price (reuses the #218 margin formula)
= EXW
```

Stage applicability (the `_stages_for` table):

| Entry point | wet | hulling | grading |
|---|:--:|:--:|:--:|
| cherry | ✅ | ✅ | ✅ |
| natural | — | ✅ | ✅ |
| parchment | — | ✅ | ✅ |
| green | — | — | ✅ |

The breakdown surfaces **both** `exw_cost_base` (pure cost) and `exw` (gate price with
margin), so the operator sees cost *and* quote.

## 5. FOB build-up (Laos → Laem Chabang)

```
EXW
+ inland trucking   (origin → Lao border)
+ clearance/broker  (Lao export clearance)
+ docs              (phyto, CoO / Form D-E-EUR.1, ICO Certificate of Origin)
+ border            (crossing)
+ transit trucking  (border → Laem Chabang)
+ thc               (foreign-port terminal handling)
= fob_before_levy
+ export_levy_pct × fob_before_levy   ← DEFAULT 0 (⚠ see §6)
= FOB
```

**Landlocked add-on:** routing through Thailand adds roughly **$0.08–0.18/kg**
(≈ **$1,500–3,500 per 20ft container**) over a coastal origin. Laem Chabang THC for a
20ft is ~$70–120. `CONTAINER_KG = 19,200` (≈ 320 × 60 kg bags) converts per-kg ↔
per-container.

## 5b. DAP bonded — LDC Binh Duong (the 3rd delivery term, #229)

A specific real buyer — **LDC (Louis Dreyfus Company) Vietnam** — takes green coffee
**delivered to its customs-bonded warehouse** at the **Binh Duong plant, 8 Thống Nhất,
Thủ Dầu Một (Thu Dau Mot), Bình Dương** — the industrial belt just north of Ho Chi Minh
City. The term is **NOT FOB**: "export with all documents, delivered to a bonded
warehouse" → effectively **DAP (Delivered At Place)** into a duty-suspended bond.

**Build-up — swap the port leg for the overland+bond leg (no port THC, no vessel,
no ocean freight):**

```
EXW
+ inland trucking   (origin → Lao border)
+ clearance/broker  (Lao export clearance)
+ docs              (phyto, CoO Form D / ATIGA, ICO CoO, invoice, packing list, SGS)
+ border            (crossing)
+ transit trucking  (Lao border → Thu Dau Mot / Binh Duong)   ← longer inland haul, no port
+ bonded_delivery   (in-gate delivery / handling at LDC's bonded warehouse)
= delivered_before_levy
+ export_levy_pct × delivered_before_levy   ← DEFAULT 0 (⚠ see §6)
= DELIVERED (DAP bonded)
```

- **Route:** Laos → a southern VN border crossing toward HCMC → Thu Dau Mot/Binh Duong
  (the HCMC industrial belt; the existing EWEC / Da Nang corridors in the sources cover
  the northern routes — the Binh Duong destination is a longer southern overland haul).
  The exact freight is an **operator/research input** (the actual Laos→Binh Duong quote).
- **Bonded-warehouse procedure (duty-suspended):** the goods enter a Vietnamese
  **customs-bonded warehouse** where **import duty and VAT are SUSPENDED at the bond** —
  the seller delivers in, and **the buyer (LDC) clears the goods from bond later** when
  they draw them. The Lao exporter's obligation is *delivery-with-all-documents into the
  bond*, not Vietnamese import clearance.
- **Documents ("with all document"):** **CoO Form D (ATIGA)** is the relevant origin cert
  for Laos↔Vietnam (ASEAN preference) — alongside phytosanitary, ICO Certificate of
  Origin, commercial invoice, packing list, and SGS weight/quality.
- **Two configurable estimates (labeled, overridable — same "⚠ confirm" posture as the
  levy):** `transit` (Lao border → Binh Duong, the BD-route default
  `DEFAULT_TRANSIT_BINH_DUONG_USD`) and `bonded_delivery`
  (`DEFAULT_BONDED_DELIVERY_USD`). Both are placeholders pending the operator's real
  freight quote and LDC's delivery/QC terms; override with `--transit` /
  `--bonded-delivery` or `[export].transit` / `[export].bonded_delivery`.

## 6. Two HIGH-IMPACT unknowns (configurable + warned)

1. **Export-tax classification.** Green-coffee export from Laos may be **0% zero-rated**
   *or* subject to **~10% natural-resources / unfinished-goods VAT**. At ~$4,000/MT that
   is **~$0.40/kg** — it dwarfs every logistics line item. The model defaults
   `export_levy_pct = 0` and **does NOT bake 10%**; `bst-coffee quote` prints a prominent
   stderr warning whenever the levy is 0:
   *"⚠ export levy assumed 0% (zero-rated) — CONFIRM zero-rated vs ~10% unfinished-goods
   VAT with Lao Customs; at ~$4/kg a 10% levy adds ~$0.40/kg."* **Confirm with Lao
   Customs.** (Levy base = FOB-before-levy; moot until the rate is confirmed.)
2. **Current LAK farm-gate price.** A **required user input** — research figures are
   stale (2020–21) and the kip has devalued (~9,500 → ~21,700 / USD, 2025). The CLI
   converts LAK → USD via the FX cache (#226) and **prints the rate used**; pair every
   LAK figure with its rate.

## 7. Reference numbers (estimates — overridable)

| Component | Estimate (USD/kg green) | Range / note |
|---|---|---|
| wet processing | 0.20 | ~0.10–0.30 (cherry only) |
| hulling | 0.12 | ~0.05–0.20 |
| grading | 0.10 | ~0.05–0.15 |
| packaging | 0.11 | ~0.05–0.17 (GrainPro + jute) |
| warehousing / financing | 0.05 | thin data |
| inland / clearance / docs / border / transit / thc | 0.06 / 0.03 / 0.02 / 0.02 / 0.05 / 0.005 | the FOB add-on stack (landlocked ~$0.08–0.18/kg total) |
| transit (Binh Duong route) | 0.07 | ⚠ DAP-bonded only — Lao border → Thu Dau Mot; confirm freight quote |
| bonded_delivery (LDC Binh Duong) | 0.03 | ⚠ DAP-bonded only — in-gate delivery/handling at bond; confirm |
| reject_pct | 0.08 | ~0.03–0.10 |
| export margin | 0.20 | exporter's call |
| export_levy_pct | **0.0** | ⚠ confirm (0% vs ~10%) |

**Pricing context:** Lao blended export unit value ~$2.49/kg (2023, commodity);
specialty washed Arabica $4–7/lb. **USD/LAK ≈ 21,700 (2025)** is an assumption — supply
the live rate.

## 7b. ICO-benchmark pricing — the realized export price (#244)

The export selling price is **ICO-benchmark-anchored, not cost-plus.** The cost-plus
`EXW`/`FOB` lines (`cost ÷ (1−margin)`) are an EXW-to-local-buyer view; the **export**
headline is **price vs cost vs margin**, where the price is the benchmark minus a
Lao-origin differential:

```
realized price (USD/kg) = ICO_reference_usd_per_kg × (1 + differential)
```

- **`differential` default −0.30** (Lao origin ≈ 30% below benchmark — matches the
  ~$2.49/kg realized vs ~$3.67/kg robusta benchmark observation). A labeled, overridable
  estimate (`--ico-differential` / `[export].ico_differential`) with the same "⚠ confirm
  your buyer's actual differential" posture as `export_levy_pct`.
- **The ICO reference is an INPUT, per type** — Arabica = **ICE 'C' in USc/lb** (converted
  via the reused `ico_normalizer.cents_per_lb_to_usd_per_kg`); Robusta = **London in
  USD/MT** (÷1000). A **live ICO feed is deferred** — input the benchmark for now (same
  posture the FX rate could later take).
- **COST** for the margin is the **pure delivered build-up** (`delivered_cost_pure` —
  `cost_breakdown` at `margin = 0`, for the chosen `delivery_mode`, `export_levy` kept as
  a real tax). **MARGIN** = `price − cost` (USD/kg) and `(price − cost) / price` (gross
  margin on revenue, as #218). The margin is reported **negative honestly** when
  ICO−30% < cost — a real "selling below cost" signal.
- `bst-coffee quote … --ico-price <value>` prints the additive **COST / ICO ref / PRICE /
  MARGIN** block (and adds the columns to `--out`); without `--ico-price` the output is
  unchanged.

## 7c. ICO-benchmark channel ranges (ADR-0003 — RWAE 2023 + LCA 2025)

`DEFAULT_ICO_DIFFERENTIAL = -0.30` is a **conservative floor, NOT a market estimate.**
Real Lao export channels span a wide range; the operator's actual buyer agreement is
the only authoritative input. The table below (sources: RWAE 2023, LCA 2025, ICO 2025
global robusta ref ~USD 4.86/kg) is the normative reference for `--ico-differential`.

| Channel | Typical realized green price | vs ICO robusta ref (4.86) | Suggested differential |
|---|---|---|---|
| Commodity robusta → Vietnam / Thailand | ~6.00 USD/kg | **+23%** | +0.15 to +0.25 |
| Commodity robusta → domestic / regional low | ~4.50–5.00 USD/kg | −8% to +3% | −0.10 to +0.03 |
| Specialty arabica → Thailand / China | ~8.80–10.00 USD/kg | +81% to +106% | +0.80 to +1.05 |
| Specialty arabica → EU / Japan FOB | ~10.00–15.40 USD/kg | +106% to +217% | +1.05 to +2.20 |
| **Conservative floor (current default)** | ~3.40 USD/kg at 4.86 ref | −30% | **−0.30** |
| **Best practice: operator's buyer agreement** | n/a — operator-supplied | n/a | `--ico-differential <value>` |

Pass the appropriate value via `--ico-differential` or `[export].ico_differential` in
your config file. Sources: RWAE 2023 (<https://doi.org/10.36956/rwae.v4i4.938>);
`docs/research/lao-coffee-market-intel.md`.

## 8. Out of scope (v1)

- FCA / CFR / CIF incoterms (EXW + FOB + DAP-bonded only).
- A **live** ICO / ICE / London futures feed (the differential *math* is in #244; only
  the live price fetch is deferred — input the benchmark via `--ico-price`).
- Multi-route / multi-port optimization.

## Sources

Laos-specific data is thin; figures above are estimates pending operator confirmation.

- Coffee production in Laos — https://en.wikipedia.org/wiki/Coffee_production_in_Laos
- Coffee Producers Cooperative (Laos) — https://cpc-laos.org
- Lao coffee markets & exports — https://laoscoffee.org/markets-exports
- Lao coffee prices (Selina Wamucii) — https://www.selinawamucii.com/insights/prices/lao/coffee
- Breaking down FOB prices (Algrano) — https://www.algrano.com/learn/breaking-down-fob-prices
- Dry mill 7-step process (Trabocca) — https://trabocca.com
- Cherry-to-green conversion (Green Coffee Collective glossary) — https://glossary.greencoffeecollective.com
- ICO + Certificate-of-Origin rules — https://www.ico.org / https://www.icocoffee.org
- Coffee C & Robusta futures (ICE) — https://www.ice.com
- Lao export clearance (Lao Trade Portal) — https://www.laotradeportal.gov.la
- e-Certificate of Origin (eCoLao) — https://www.ecolao.gov.la
- Lao PDR VAT / natural-resources tax (PwC) — https://taxsummaries.pwc.com/lao-pdr
- Laos import/export procedures (ASEAN Briefing) — https://www.aseanbriefing.com
- Thailand–Laos freight / THC (Siam Shipping) — https://www.siam-shipping.com
- Taste of Laos (ITC / intracen) — https://www.intracen.org
