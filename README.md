# Case Study Solver — Marketplace

A Claude Code / Cowork plugin marketplace that distributes one plugin: **case-study-solver**.

## What it is

An **accuracy-first** orchestrator that solves corporate-development, investment-banking, private-equity, and equity-research case studies. The user uploads case-study materials (prompt PDF, source documents, model templates, raw data), invokes the orchestrator, and the plugin produces the requested deliverables — model, deck, memo, or some combination — by dispatching three scoped worker subagents that delegate to Anthropic's financial-services plugins.

The defining design choice is **accuracy over feature breadth**. Every model gets a mandatory `financial-analysis:audit-xls` pass plus a manual tie-out checklist. Every deck gets `financial-analysis:ib-check-deck` plus a slide-by-slide consistency review. The orchestrator's quality gate verifies file integrity, cross-deliverable consistency, source grounding, format compliance, and scope compliance before delivery. A technically sound narrower deliverable beats a more ambitious deliverable with a formula error or a fabricated claim.

The plugin also enforces strict bias-prevention rules: no industry-standard defaults, no editorial framing, no selective quoting, no inferred intent. Every figure and every claim traces to a citation in the brief or a source document. Gaps are flagged and surfaced to the user; they are never filled with values from training data.

## Prerequisites

This plugin orchestrates skills from Anthropic-published plugins. Install these *before* installing case-study-solver:

```bash
claude plugin marketplace add anthropics/financial-services-plugins
claude plugin marketplace add anthropics/skills

claude plugin install financial-analysis@claude-for-financial-services
claude plugin install investment-banking@claude-for-financial-services
claude plugin install private-equity@claude-for-financial-services
claude plugin install equity-research@claude-for-financial-services
claude plugin install document-skills@anthropic-agent-skills
```

The orchestrator runs a preflight check on every run and warns about anything missing. Full dependency table and Cowork install steps are in [`plugins/case-study-solver/README.md`](./plugins/case-study-solver/README.md).

## Install

### Cowork (Desktop)

1. Push this repository to GitHub.
2. In the Cowork desktop app, open the **Customize** menu in the left sidebar.
3. **Browse plugins** → **Add marketplace from GitHub**.
4. Enter your repository (`owner/repo`).
5. Install the **case-study-solver** plugin from the marketplace.

### Claude Code (CLI)

```bash
claude plugin marketplace add owner/case-study-solver-marketplace
claude plugin install case-study-solver@case-study-solver-marketplace
```

Local development before publishing:

```bash
claude plugin marketplace add /path/to/this/repo
claude plugin install case-study-solver@case-study-solver-marketplace
```

One-shot test without installing:

```bash
claude --plugin-dir /path/to/this/repo/plugins/case-study-solver -p "Reply DONE."
```

## Usage

Invoke the orchestrator after installation:

```
/case-study-solver:solve-case-study
```

…or describe the work in natural language:

> Solve this case study — the materials are in this folder.

The orchestrator reads the materials, produces a structured brief, gates on the user only if the brief is ambiguous, dispatches the model-builder and/or deck-builder workers in parallel as needed, runs the mandatory accuracy gate, and presents the deliverables.

## Architecture

```
case-study-solver-marketplace/
├── .claude-plugin/marketplace.json
├── README.md
└── plugins/
    └── case-study-solver/
        ├── .claude-plugin/plugin.json
        ├── README.md
        ├── skills/
        │   ├── solve-case-study/         ← orchestrator (model-invocable)
        │   ├── source-extraction-method/ ← knowledge body, user-invocable: false
        │   ├── model-build-method/       ← knowledge body, user-invocable: false
        │   └── deck-build-method/        ← knowledge body, user-invocable: false
        └── agents/
            ├── source-extractor.md   ← Wave 1, read-only
            ├── model-builder.md      ← Wave 2, writer, mandatory audit-xls
            └── deck-builder.md       ← Wave 2, writer, mandatory ib-check-deck
```

## Accuracy guarantees

The plugin enforces these checks before any deliverable is presented to the user:

1. **Programmatic audit**: `financial-analysis:audit-xls` on every xlsx; `financial-analysis:ib-check-deck` on every pptx. No deliverable returns until the audit reports no unresolved findings.
2. **File integrity**: workbook balances every period (Assets = Liabilities + Equity); cash on BS ties to ending cash on CF; sources equal uses on LBOs; sensitivity-table corners compute correctly; no `#REF`, `#DIV/0`, `#NAME`, `#VALUE`, `#N/A` cells; calculation cells contain formulas, not hardcoded numbers. Deck slide count matches prompt exactly; no placeholder text remains.
3. **Source grounding**: every figure traces to the brief's assumption set; every qualitative claim traces to a source document. Owner-provided values are labeled as unverified throughout.
4. **Cross-deliverable consistency**: model and deck cite identical values for every shared figure (purchase price, returns, EBITDA, etc.).
5. **Format compliance**: slide count, page count, section list, and template cell conventions match the prompt exactly.
6. **Scope compliance**: no content drawn from `background`-classified files; no external research beyond the prompt's allowance.
7. **Bias scan**: no industry-standard defaults; no editorial sentiment without source support; no selective quoting; no inferred intent; no assumed-but-not-cited values.

## Tests

A regression harness lives in [`tests/`](./tests/). It runs the orchestrator against three known fixtures (Vortex / Republic Services / Edgewater) and validates the produced deliverables against frozen structural and numerical contracts (BS balance, sources-equal-uses tie, IRR/MoM within tolerance, slide count, slide titles, no error cells, etc.).

```bash
python tests/run_tests.py
```

Fixture materials are gitignored — the harness is structure-only until materials are added locally. See [`tests/README.md`](./tests/README.md) for the contract schema and how to add a new case.

## License

MIT
