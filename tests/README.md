# Regression Test Harness

A repeatable correctness suite for `case-study-orchestrator`. Each fixture is one of the three known case studies the plugin was designed against. The runner invokes the orchestrator on each fixture's materials and asserts the resulting deliverables against a frozen set of expected values (purchase price, IRR, MoM, slide count, slide titles, sources-equal-uses tie, balance-sheet balance every period, etc.).

## Layout

```
tests/
├── README.md                              ← you are here
├── run_tests.py                           ← entry point (see below)
├── lib/
│   ├── __init__.py
│   └── assertions.py                      ← xlsx/pptx checks (BS balance, slide count, DataTableFormula, etc.)
├── fixtures/
│   ├── vortex-doors-nashville/            ← drop case-study materials here (gitignored)
│   ├── republic-services-gfl/
│   ├── edgewater-lbo/
│   └── summit-bus-services-lbo/
└── expected/
    ├── vortex-doors-nashville/expected.json
    ├── republic-services-gfl/expected.json
    ├── edgewater-lbo/expected.json
    └── summit-bus-services-lbo/expected.json
```

`fixtures/*` directories hold the actual case-study materials (PDFs, xlsx templates, etc.) and are **gitignored**. The materials are owned by their authors; do not commit them here without permission.

`expected/*/expected.json` holds the frozen correctness contract: the headline figures and structural facts the deliverable must match. Each is a small JSON document checked into the repo. The orchestrator writes deliverables to `<fixture>/_output/`, so the harness validates from there.

## Running

```bash
# Run the full suite
python tests/run_tests.py

# Run one case
python tests/run_tests.py --case vortex-doors-nashville

# Skip the orchestrator invocation and only re-validate already-produced outputs
python tests/run_tests.py --case vortex-doors-nashville --validate-only
```

The runner exits non-zero if any assertion fails.

## Status

Scaffolding only. Fixture materials and the orchestrator-invocation glue (`invoke_orchestrator` in `run_tests.py`) are not yet wired up. The expected.json files exist but their values are placeholders pending confirmation against a known-good orchestrator run.

## What each fixture asserts

### vortex-doors-nashville (LBO + 2-page PPT)

- **Model** (xlsx, `_output/<template>.FILLED.xlsx`):
  - BS balances every period.
  - Sources = Uses on transaction summary.
  - Purchase Price = Entry Multiple × LTM EBITDA per prompt.
  - IRR and MoM match expected (within ±0.1pp / ±0.05x of the frozen value).
  - Sensitivity-table corners match within tolerance.
  - No `#REF`, `#DIV/0`, `#NAME`, `#VALUE`, `#N/A` cells.
- **Deck** (pptx, `_output/<case>.DECK.pptx`):
  - Exactly 2 slides.
  - Slide titles match expected.
  - Purchase Price and IRR figures on the deck equal the model's (cross-deliverable consistency).
  - No placeholder text.

### republic-services-gfl (2-slide overview + Excel case study)

- **Deck**: 2 slides, titles match, deal value and announcement date match the press release.
- **Model**: 5-year P&L matches expected revenue/EBITDA trajectory; NPV/IRR match within tolerance.
- The GFL background file did NOT contribute deck content (prompt scopes it as "for background only").

### edgewater-lbo (120-minute LBO from trial balance)

- Trial-balance pivot produces expected IS / BS line totals.
- Yellow-cell candidate-fill cells contain formulas (not hardcoded values).
- Sensitivity-table corners match.
- Cash-basis disclosure note is absent (Edgewater is accrual-basis; flag belongs only on the Vortex case).
- Model's `Sources = Uses` ties to the dollar.

### summit-bus-services-lbo (quarterly LBO, May 2026)

- **Model** (xlsx, `_output/Summit - Modeling Exercise - May 2026 - Protected_vF.FILLED.xlsx`):
  - Required sheets present and untouched: `Instructions`, `Model Test`, `Answer Key`, `Variance`.
  - Sources = Uses on `Model Test` (K54 = K50 = 3,074,822.22 ±$1).
  - Terminal closing-debt AE35 = 0.
  - Investor IRR (I84) = 25.41% (±0.1pp); Investor MOIC (I85) = 3.05x (±0.05x).
  - Project IRR (I73) = 18.50%; Project MOIC (I74) = 2.21x.
  - **Sensitivity tables N93:T99 and Y93:AE99 must be native Excel `DataTableFormula`, not hardcoded numerics.** This is the single material capability the v0.2.0 plugin upgrade adds.
  - No `#REF!`/`#DIV/0!`/`#NAME?`/`#VALUE!`/`#N/A` cells.
- Values pulled from `(Mac.Zabriskie)_Summit - Modeling Exercise - May 2026 - Protected_vF.xlsx` on 2026-05-22.

## How to add a new fixture

1. Create `tests/fixtures/<case-name>/` and drop the materials in.
2. Create `tests/expected/<case-name>/expected.json` with the structural contract (see existing files for the schema).
3. Add `<case-name>` to `CASES` in `run_tests.py`.
4. Run `python tests/run_tests.py --case <case-name>` once with the orchestrator and confirm the produced deliverable is correct, then freeze the figures in `expected.json` and commit.

## Limitations

- The runner shells out to `claude` and depends on `case-study-orchestrator` and the upstream `claude-for-financial-services` plugins being enabled in the test environment. Missing-plugin failures surface as preflight errors, not test failures.
- LLM nondeterminism means narrative slide content may vary between runs. Assertions are intentionally scoped to **structural** and **numerical** correctness — not prose match.
