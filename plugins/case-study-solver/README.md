# case-study-solver

Accuracy-first orchestrator that solves corporate-development, investment-banking, private-equity, and equity-research case studies. Reads the materials, triages the deliverables, dispatches scoped worker subagents that delegate to Anthropic's financial-services plugins, and enforces a mandatory accuracy gate before delivering anything.

## When to use this plugin

You have:
- A case study prompt (PDF or pasted text) specifying what to produce.
- Supporting materials (source PDFs, model templates, raw-data dumps).
- A standard of quality where a private-equity or investment-banking professional reviewing the output would not find a broken formula, a balance-sheet imbalance, an inconsistent figure across slides, or a claim the source materials do not support.

Use this **instead of** invoking individual Anthropic-plugin skills one at a time. The orchestrator chooses the right skill for each step, enforces source grounding, runs the mandatory audits, and verifies cross-deliverable consistency.

## Architecture

Three workers, one orchestrator skill, one conditional review gate, one mandatory accuracy gate.

1. **`solve-case-study`** (orchestrator skill, model-invocable). Reads the materials, dispatches Wave 1, evaluates the brief, optionally gates on the user, dispatches Wave 2 in parallel, runs the accuracy gate, verifies outputs, presents deliverables.
2. **`source-extractor`** (Wave 1 subagent, read-only). Classifies files, extracts the deliverable spec, inventories sources with citations, captures assumptions with citations and gaps, surfaces ambiguities. Returns a structured brief.
3. **`model-builder`** (Wave 2 subagent, writer). Builds xlsx deliverables. Delegates to `financial-analysis:lbo-model`, `financial-analysis:3-statement-model`, `financial-analysis:dcf-model`, `financial-analysis:comps-analysis`, `financial-analysis:clean-data-xls`, `investment-banking:merger-model`, `investment-banking:datapack-builder`, or `document-skills:xlsx`. Mandatory `financial-analysis:audit-xls` plus manual tie-out checklist before return.
4. **`deck-builder`** (Wave 2 subagent, writer, parallel with model-builder). Builds pptx / docx deliverables. Delegates to `investment-banking:strip-profile`, `investment-banking:pitch-deck`, `investment-banking:cim-builder`, `private-equity:ic-memo`, `equity-research:earnings-analysis`, `equity-research:initiating-coverage`, `financial-analysis:competitive-analysis`, or `document-skills:pptx`. Mandatory `financial-analysis:ib-check-deck` plus manual slide-by-slide QC before return.

Each worker has a paired `*-method` knowledge skill preloaded via the `skills:` frontmatter field.

## Accuracy gate (mandatory before delivery)

After Wave 2 returns, the orchestrator runs every check below. Delivery does not happen until all pass.

1. **Audit completion**: `audit-xls` (models) and `ib-check-deck` (decks) ran and reported no unresolved findings.
2. **File integrity**: BS balances every period; cash on BS = ending cash on CF; sources = uses on LBOs; no error cells (`#REF`, `#DIV/0`, `#NAME`, `#VALUE`, `#N/A`); calculation cells contain formulas; deck slide count matches prompt exactly; no placeholder text remains.
3. **Source grounding**: every figure in every deliverable traces to the brief's assumption set; every qualitative claim traces to a source document.
4. **Cross-deliverable consistency**: model and deck cite identical values for shared figures.
5. **Format compliance**: slide count, page count, section list, cell convention match the prompt exactly.
6. **Scope compliance**: no content drawn from `background`-classified files; no external research beyond prompt allowance.
7. **Bias scan**: no industry-standard defaults; no editorial sentiment without source support; no selective quoting; no inferred intent.

If any check fails, the affected output returns to the responsible worker for correction. The check runs again. Delivery happens only when all seven pass.

## Bias-prevention rules

Apply to the orchestrator and every subagent:

- **No industry-standard defaults.** Missing values are flagged as gaps; the orchestrator decides whether to ask the user. Never picked from training data.
- **No favorable rounding.** Consistent precision per source or brief specification.
- **No selective quoting.** A quoted passage must represent the source's overall point.
- **No filler sentiment.** "Strong", "attractive", "premium", "compelling", "differentiated", "high-quality" used only if the source uses them.
- **No source paraphrase drift.** Hedges preserved. "The company believes its market position is strong" does not become "the company has a strong market position".
- **No inferred intent.** When the prompt is silent on a question, the answer is silence — not a guess at the prompt-writer's intent.

## Tested case study patterns

Designed against three real case studies:

- **Vortex Doors — Nashville Entry Door** (corp-dev tuck-in): LBO model with returns sensitivities + 2-page opportunity overview PPT.
- **Republic Services — GFL/WCA Transaction**: 2-slide transaction overview from press release / presentation / transcript / equity research, AND a separate Excel Case Study (5-year P&L with bonus NPV/IRR).
- **Edgewater LBO Model Test**: 120-minute LBO build from a trial-balance dump with structured assumptions and required sensitivity tables.

Unseen case study patterns the orchestrator should handle without modification:
- DCF on a public-company target.
- Comps analysis with peer multiples.
- Merger / accretion-dilution model.
- Equity research initiation or earnings update.
- Sector overview / market map.
- CIM, teaser, IC memo.

## Prerequisites — upstream plugins this orchestrator depends on

The orchestrator does not bundle these; it dispatches to them at runtime via the Skill tool. **Install them before invoking `solve-case-study`** — the orchestrator runs a preflight check on first run and will warn about anything missing. Without them, the workers silently fall back to lower-fidelity primitives and the accuracy guarantees collapse.

| Plugin | Marketplace | What it provides | Required? |
| :-- | :-- | :-- | :-- |
| `financial-analysis` | `anthropics/financial-services-plugins` | LBO/DCF/3-statement/comps modeling, `audit-xls`, `ib-check-deck` | **Required** |
| `investment-banking` | `anthropics/financial-services-plugins` | `strip-profile`, `pitch-deck`, `cim-builder`, `teaser`, `merger-model`, `datapack-builder`, `buyer-list`, `process-letter` | **Required** for most deck builds |
| `private-equity` | `anthropics/financial-services-plugins` | `ic-memo`, `value-creation-plan`, `dd-checklist`, `returns-analysis`, `unit-economics`, `deal-screening` | Required for IC/PE deliverables |
| `equity-research` | `anthropics/financial-services-plugins` | `initiating-coverage`, `earnings-analysis`, `earnings-preview`, `morning-note`, `sector-overview`, `thesis-tracker` | Required for ER deliverables |
| `document-skills` | `anthropics/skills` | `pptx`, `docx`, `xlsx`, `pdf` primitives | **Required** as final fallback |

**Install commands** (Claude Code CLI):

```bash
claude plugin marketplace add anthropics/financial-services-plugins
claude plugin marketplace add anthropics/skills

claude plugin install financial-analysis@claude-for-financial-services
claude plugin install investment-banking@claude-for-financial-services
claude plugin install private-equity@claude-for-financial-services
claude plugin install equity-research@claude-for-financial-services
claude plugin install document-skills@anthropic-agent-skills
```

In Cowork (Desktop), add the same two marketplaces via **Customize → Browse plugins → Add marketplace from GitHub** and install each plugin from the marketplace UI.

> Why we don't declare these as `dependencies` in `plugin.json`: Claude Code blocks auto-installing dependencies from a different marketplace than the one hosting this plugin unless the **upstream** marketplace lists ours in `allowCrossMarketplaceDependenciesOn`. Since this is a third-party marketplace and the upstream ones are Anthropic's, that allowlist is not under our control. Documented prerequisites + an orchestrator preflight check are the workable substitute.

### Fallback chain (if a specialized skill is unavailable)

- Modeling: `financial-analysis:<specialized>` → `document-skills:xlsx` → `financial-analysis:xlsx-author`
- Decks: `investment-banking:<specialized>` / `private-equity:<specialized>` / `equity-research:<specialized>` → `document-skills:pptx` → `financial-analysis:pptx-author`

The two `*-author` fallbacks ship inside `financial-analysis` itself, so installing `financial-analysis` alone guarantees a working (lower-fidelity) build path.

### Validating the plugin

To lint this plugin's manifests locally:

```bash
claude plugin validate ./plugins/case-study-solver
```

## License

MIT
