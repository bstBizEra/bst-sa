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

## Next action

**AWARE / reference only.** The **farm-gate price remains the operator input gap** for a
live P&L — it is **not published** in any of the sources above and must be supplied by the
operator. **No build** is authorized by this note; promoting any of this to work requires
an Accepted ADR / `DEC-*` per `DEC-RESEARCH-AWARENESS-001`.
