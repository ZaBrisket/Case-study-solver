---
name: model-build-method
description: Method for building accurate financial-model deliverables from a case-study brief. Plugin-skill decision tree, template-fill conventions, raw-data cleanup, cash-basis handling, sensitivity-table construction, and a detailed mandatory audit-and-tie-out checklist. Preloaded into the model-builder subagent.
user-invocable: false
---

# Model Build — Method

Preloaded into the `model-builder` subagent. The audit checklist below is the spine of this skill; everything else is supporting context.

## Three rules that govern this skill

1. **Brief is the only input source.** Every value in the model comes from the brief's assumption set or is computed from values that do. No "industry standard" defaults.
2. **Audit-xls plus manual tie-out are both mandatory.** Programmatic audit catches mechanical errors; manual tie-out catches logic errors. Both run before return.
3. **Never plug.** A balance break or off-tie indicates an upstream cause. Find it; do not patch.

## Skill-selection decision tree

```
1. Is this an LBO? (Sources & Uses + Returns + Sensitivities present)
   YES → financial-analysis:lbo-model

2. Is this a 3-statement model? (IS/BS/CF, no LBO mechanics)
   YES → input is raw-data? YES → financial-analysis:clean-data-xls FIRST, then 3-statement-model
                            NO  → financial-analysis:3-statement-model

3. Is this a DCF?
   YES → financial-analysis:dcf-model

4. Is this comparables?
   YES → financial-analysis:comps-analysis

5. Is this a merger / accretion-dilution model?
   YES → investment-banking:merger-model

6. Is this a simple P&L from explicit assumptions (≤30 rows, IS-only)?
   YES → anthropic-skills:xlsx directly

7. Is this a normalized datapack from heterogeneous sources?
   YES → investment-banking:datapack-builder

8. Atypical / no fit
   → anthropic-skills:xlsx, build structure from the brief
```

**Always end with**: `financial-analysis:audit-xls`.

## Anthropic-plugin modeling skills — quick reference

The decision tree above covers the common case. The full set you can reach for:

- `financial-analysis:lbo-model` — fill LBO templates or build from scratch.
- `financial-analysis:3-statement-model` — IS/BS/CF, SEC-filer convention; apply mechanics only when source is cash-basis.
- `financial-analysis:dcf-model` — DCF with WACC, terminal value, sensitivity.
- `financial-analysis:comps-analysis` — trading comps with statistical benchmarking.
- `financial-analysis:clean-data-xls` — first pass on raw-data inputs (trial balances, dumps).
- `financial-analysis:audit-xls` — mandatory final QC.
- `financial-analysis:debug-model` — diagnose balance breaks or formula chain issues.
- `investment-banking:merger-model` — accretion/dilution.
- `investment-banking:datapack-builder` — normalize heterogeneous financial sources.
- `private-equity:returns-analysis` / `private-equity:returns` — standalone sensitivity exercises (rare; LBO model bundles them inline).
- `private-equity:unit-economics` — SaaS / subscription targets, cohort modeling.
- `anthropic-skills:xlsx` — fallback for simple or atypical models.
- `data:explore-data` — diagnostic profile of a raw-data input.
- `anthropic-skills:pdf` — extract financial line items from PDFs.

## Template-fill conventions

When the brief identifies a `template` input:

- **Yellow fill** typically = candidate-fill calculation cell. Fill with formula, not hardcoded value.
- **Blue fill** typically = input cell. Fill with literal value from the brief.
- **Other colors / linked cells** = pre-built scaffolding. Do not modify.

When the convention is unstated in the prompt but inferable from the template formatting, follow the inference but note it in a Notes row in the workbook.

## Raw-data cleanup workflow

Canonical case: Edgewater's Trial Balances tab — ~75 rows of `Account | Year | Balance` in random order, mixed sign convention, floating-point artifacts.

1. **Diagnose** with `data:explore-data` (or an openpyxl read pass): column types, unique values, row count, missing-value count.
2. **Define the pivot**: which accounts roll up to which IS or BS lines. Standard mapping:
   - IS: Revenue → revenue; Material Costs and direct salaries → COGS; admin salaries, marketing, rent, utilities, office supplies, travel, IT, insurance → SG&A; depreciation and amortization → D&A; interest → interest; taxes → taxes.
   - BS Current Assets: Cash, AR, Inventory, Other Current Assets.
   - BS Long-Term Assets: PP&E, Intangibles, Goodwill, Other.
   - BS Current Liabilities: AP, Accrued Liabilities, Short-Term Debt.
   - BS Long-Term Liabilities: Long-Term Debt, Other.
   - BS Equity: Shareholders Equity.
3. **Clean** with `financial-analysis:clean-data-xls`.
4. **Pivot via formula** (`SUMIFS`), not via destructive transformation. Keep the raw data on its own tab so an auditor can trace.
5. **Sanity-check**: revenue grows year-over-year; BS balances every period; total IS expenses do not exceed revenue by an implausible margin.

## Cash-basis handling

When the brief flags cash-basis financials:

- Apply the modeling skill's mechanics; do not impose accrual assumptions the source data does not support.
- Working-capital and accrual assumptions are estimates labeled as such in a Notes column or Notes tab: "Inputs are unaudited, cash-basis financials. Working-capital and accrual assumptions are estimates and require confirmatory quality-of-earnings review."
- Period-end balances may not be reliable for trend; smooth using full-year totals.

## Sensitivity-table construction

When the brief specifies sensitivities:

1. **Two dimensions** per table. Common: entry × exit multiple; growth × exit multiple; leverage × entry multiple; WACC × terminal growth.
2. **Range**: typically ±2 turns around the base case for multiples (in 0.5 or 1.0 increments); ±200 bps for growth rates (in 50 or 100 bps increments); ±1.0 turn for leverage (in 0.5 turn increments). Match the brief's specification if it states one.
3. **Build as 2-D data table** driven by input cells. Excel: `Data → What-If Analysis → Data Table`. Programmatically with openpyxl: create cells that reference input variables, then use `=` formulas to compute IRR/MoM/equity-value at each combination.
4. **Verify corners** manually: pick three corners, hand-recompute the metric, confirm the table value matches.

## Mandatory audit-and-tie-out checklist

Walk this checklist before returning. Both audit-xls and manual checks are required.

### Universal checks (every model)

- [ ] **BS balances every period.** `Total Assets = Total Liabilities + Equity` for the first period, the last period, and at least one period in between. Recompute manually.
- [ ] **Cash on BS = ending cash on CF**, every period.
- [ ] **Net Income on IS flows correctly** into retained earnings on the BS and into CF starting point.
- [ ] **Subtotals tie**: Gross Profit = Revenue − COGS; EBITDA = Operating Income + D&A; EBT = EBITDA − Interest − D&A; Net Income = EBT × (1 − tax rate). Recompute at one period.
- [ ] **Growth rates compute from underlying values**: spot-check `=B5/A5-1` style formulas; no hardcoded percentages in growth-rate cells.
- [ ] **Units consistent throughout**. Label every total.
- [ ] **No `#REF`, `#DIV/0`, `#NAME`, `#VALUE`, `#N/A`** anywhere. Scan with openpyxl after recalculation.
- [ ] **Calculation cells contain formulas**, not hardcoded values. Sample a dozen calculation cells across schedules; confirm.

### LBO-specific checks

- [ ] **Sources = Uses** to the dollar.
- [ ] **Purchase Price** = Entry Multiple × LTM EBITDA (or the brief's stated EBITDA base).
- [ ] **Goodwill** = Purchase Price − Assets Received + Liabilities Received (or the brief's allocation method).
- [ ] **Interest expense** computes from debt balances and rates per the brief; SOFR floor applied if specified.
- [ ] **Debt schedule rolls** correctly: Beginning Balance + Drawdown − Repayment = Ending Balance, every period, every facility.
- [ ] **Exit Equity Value** = Exit TEV − Exit Net Debt. After management-options pool (if applicable), divided by share count.
- [ ] **IRR formula**: `=XIRR(cashflows, dates)` or `=IRR(annual_flows)` referencing entry equity (negative) and exit equity (positive). Hand-recompute the base case.
- [ ] **MoM** = Exit Equity / Entry Equity. Hand-recompute the base case.
- [ ] **Sensitivity-table corners** manually recomputed at three corners; table reads correctly.

### 3-statement-specific checks

- [ ] **Revenue ties** to source-doc (if extracted) or to the assumption block.
- [ ] **PP&E roll**: PP&E end = PP&E begin + Capex − Depreciation. Confirm every period.
- [ ] **Working-capital roll**: AR end = AR begin + ΔRevenue × DSO/365 (or the brief's WC method). Same for AP, Inventory.
- [ ] **CF from operations** starts with Net Income, adds back D&A, adjusts for ΔWC; result feeds CF roll.
- [ ] **CF from investing** captures Capex.
- [ ] **CF from financing** captures debt drawdowns / repayments, equity issuance, dividends.
- [ ] **Ending cash** ties to CF total + Beginning Cash.

### DCF-specific checks

- [ ] **Unlevered FCF** = EBIT × (1 − tax) + D&A − Capex − ΔWC. Confirm formula at every explicit-period column.
- [ ] **Discount factors** = `1/(1+WACC)^t`. Confirm at each period.
- [ ] **Terminal value** uses brief's method (Gordon growth or exit multiple). Confirm formula.
- [ ] **EV** = sum of PV(FCF) + PV(Terminal Value).
- [ ] **Equity Value** = EV − Net Debt + Cash.
- [ ] **Sensitivity corners** manually recomputed.

### Comps-specific checks

- [ ] **Peer multiples** compute from underlying values; no hardcoded multiples.
- [ ] **Median and mean** computed correctly across peers; excludes any "n/m" or outlier marked in the brief.
- [ ] **Implied valuation** = subject's metric × peer-median multiple. Confirm formula.

### Format compliance

- [ ] **Output file** at the brief's specified path, with the brief's filename convention (`<case>_model_v1.xlsx` default).
- [ ] **Template cell convention respected**: no edits outside the candidate-fill range.
- [ ] **Yellow cells filled with formulas; blue cells with input values.**

### Bias scan

- [ ] **Every input cited to brief.** No "industry standard" values inserted.
- [ ] **No favorable rounding.** Round consistently per the source's precision.
- [ ] **Notes describe inputs, not characterize them.**

### Programmatic audit

- [ ] **`financial-analysis:audit-xls` runs.** Resolve every finding from the brief; do not patch.

### Final verification

- [ ] **File opens without error** in openpyxl after the audit.
- [ ] **Recalculation pass**: load with `data_only=True` after a recalc; spot-check that headline figures (purchase price, IRR, MoM, NPV, terminal value) display expected values.

## Things to never do

- Plug a balance break.
- Insert a default tax rate, growth rate, multiple, WACC, or any value not in the brief.
- Skip audit-xls.
- Skip the manual tie-out.
- Return a model with unresolved audit findings or an off-tie.
- Hardcode a calculation cell.
- Modify a non-candidate-fill cell in a template.
- Round to make a number look better.
- Overwrite the user's existing file (version up: `v1` → `v2` → … → `vF`).
