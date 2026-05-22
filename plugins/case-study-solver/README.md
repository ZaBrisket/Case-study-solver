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
3. **`model-builder`** (Wave 2 subagent, writer). Builds xlsx deliverables. Delegates to `financial-analysis:lbo-model`, `financial-analysis:3-statement-model`, `financial-analysis:dcf-model`, `financial-analysis:comps-analysis`, `financial-analysis:clean-data-xls`, `investment-banking:merger-model`, `investment-banking:datapack-builder`, or `anthropic-skills:xlsx`. Mandatory `financial-analysis:audit-xls` plus manual tie-out checklist before return.
4. **`deck-builder`** (Wave 2 subagent, writer, parallel with model-builder). Builds pptx / docx deliverables. Delegates to `investment-banking:strip-profile`, `investment-banking:pitch-deck`, `investment-banking:one-pager`, `private-equity:ic-memo`, `equity-research:earnings-analysis`, `equity-research:initiating-coverage`, `financial-analysis:competitive-analysis`, or `anthropic-skills:pptx`. Mandatory `financial-analysis:ib-check-deck` (or `check-deck`) plus manual slide-by-slide QC before return.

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

## Anthropic plugins this orchestrator relies on at runtime

Workers invoke skills from these plugins via the Skill tool:

- `financial-analysis` (modeling, audit, deck QC)
- `investment-banking` (decks, deal materials)
- `private-equity` (IC memos, value-creation, diligence)
- `equity-research` (initiating coverage, earnings, sector overviews)
- `finance` (rare in case studies)
- `data` (raw-data exploration)
- `design` (microcopy / critique passes, optional)
- `anthropic-skills:pdf`, `anthropic-skills:xlsx`, `anthropic-skills:pptx`, `anthropic-skills:docx`

The fallback for any modeling task is `anthropic-skills:xlsx`; for any deck task, `anthropic-skills:pptx`. Both are always available.

## License

MIT
