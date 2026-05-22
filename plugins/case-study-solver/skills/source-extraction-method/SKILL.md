---
name: source-extraction-method
description: Method for reading case study materials and producing a structured, citation-grounded brief. Covers document classification, deliverable extraction, template inspection, raw-data inspection, assumption-set capture with citations, gap flagging, and ambiguity surfacing. Source-grounding rules and bias-prevention rules are absolute. Preloaded into the source-extractor subagent.
user-invocable: false
---

# Source Extraction — Method

Preloaded into the `source-extractor` subagent. Covers the field-by-field detail behind the high-level workflow in the agent prompt.

## Three rules that govern this whole skill

1. **No inference.** Every value in the brief has a citation (filename + section or page). If you cannot cite it, you do not include it. You flag it as a gap.
2. **No defaults.** Do not insert a "typical" tax rate, "standard" multiple, "reasonable" growth assumption, "industry-normal" margin, or any value from training data. Gaps stay as gaps; the orchestrator decides whether to ask the user.
3. **Preserve hedges.** Source-doc language like "the company believes", "approximately", "subject to", "estimated", "preliminary" is preserved verbatim or paraphrased without dropping the hedge.

## Document classification — the taxonomy

Every file falls into exactly one of five categories.

### `prompt`
The file that tells the candidate what to produce.

Signals:
- Names: "Case Study Prompt", "Transaction Case Study", "Excel Case Study", "Instructions", "Test", "Assessment".
- Content: imperative sentences directed at the reader ("Prepare a PowerPoint", "Build an LBO model"). Section headers like "Instructions", "Materials Provided", "Assumptions".
- A partly-built model template may contain instructions inside the workbook (Edgewater's xlsx puts Instructions and Assumptions in column C, rows 6-27 of the Model sheet). Such content is both `prompt` and `template`. List both classifications in the brief.

### `source-doc`
Substantive content the candidate draws on.

Signals:
- Press releases, investor presentations, earnings call transcripts, equity research notes, P&Ls, balance sheets, financial statements, market overviews.
- Factual, third-person, dated; not imperative; not addressed to the candidate.

Worker relevance:
- Financial PDFs → model-builder.
- Narrative PDFs (press release, transcript, presentation, equity research) → deck-builder.
- Some sources are useful to both.

### `template`
A partly-built xlsx (rarely pptx).

Signals:
- Names: "Model", "LBO Model", "Template", "vBlank", "vSEND".
- Content: section headers like "Sources & Uses", "Transaction Summary", "Returns", "Sensitivities"; named ranges; formulas in some cells; empty or shaded cells in others.

### `raw-data`
A flat data dump requiring processing before modeling.

Signals:
- Trial balances (one row per account-year), transaction logs, raw account listings.
- Tabular, no narrative, often unsorted.

### `background`
Context-only content the prompt explicitly excludes from deliverables.

Signals:
- The prompt says so. Republic Services' prompt: "this is only provided to give an overview of GFL and does not need to be included in the presentation".

## Deliverable extraction

Capture every deliverable the prompt enumerates. Be precise — quote prompt language where the prompt is specific.

### Excel / model
- **Model type** (LBO, 3-statement, DCF, comps, simple P&L, merger, sensitivity-only). Identify from the prompt's language and the template's structure.
- **Build mode** (fill template, build from scratch, complete the schedules below). Quote the prompt's instruction.
- **Required schedules** (every section the prompt enumerates).
- **Required sensitivities** (dimensions × dimensions, with the prompt's wording).
- **Headline outputs** (numbers the candidate must produce — purchase price, IRR, MoM, NPV, etc.).
- **Format conventions** (cell coloring, units, period count).

### PowerPoint / deck
- **Slide count** exactly as stated. "Two slides" = 2. "1-2 slides" = range, flag.
- **Slide titles / section list** verbatim if the prompt enumerates.
- **Content sub-bullets** when the prompt nests them.
- **Format constraints** (page size, orientation, layout, audience).

### Memo / write-up
- **Length** (page or word count, or qualitative).
- **Section list**.
- **Audience** (IC, partners, client, LP).

### Combined
Capture each separately. Each becomes its own line in the Deliverables section of the brief.

## Template inspection

For each `template` file, inspect programmatically:

```python
from openpyxl import load_workbook
wb = load_workbook(path, data_only=False)
for sheet_name in wb.sheetnames:
    ws = wb[sheet_name]
    # capture: sheet name, dimensions (max_row, max_col),
    # section headers (bold cells in label column),
    # cells with fill color (yellow = candidate-fill; blue = input; greenLink = link),
    # named ranges,
    # cells with existing formulas (do not modify these — they are scaffolding)
```

Capture in the brief:
- **Sheet names** and dimensions.
- **Section headers** (each major schedule).
- **Cell convention** with evidence (e.g., "yellow fill on cells C32:C36 = candidate-fill calculation cells; blue fill on cells I32:I36 = input values per prompt R20C3").
- **Pre-built scaffolding** (which cells have formulas, which are empty).
- **Embedded instructions or assumption blocks** (treat them as `prompt`).

When the cell convention is not stated in the prompt, infer it from the template's existing formatting and note your inference: "Inferred convention from template formatting: yellow = candidate-fill (no examples), blue = input (cells I32:I33 contain values 0 and 4). Verify with user if downstream uncertainty."

## Raw-data inspection

For each `raw-data` file:

1. Read enough rows to identify the schema.
2. Count rows by category (unique years, accounts, etc.).
3. Flag data-quality issues: sign-convention inconsistency, missing values, floating-point artifacts (preserve the artifact; do not round at extraction), duplicates, mixed types.
4. Recommend a cleanup approach to model-builder: e.g., "Pivot trial balance to IS lines by year and BS lines by year using SUMIFS on the Account and Year columns. Standard account-to-line mapping below." (Provide a draft mapping.)

## Assumption-set capture

Every assumption falls in one of four buckets. The brief contains all four (some may be empty).

### Explicit (from prompt)
A value the prompt states.
- Format: **value | source = prompt section/paragraph | type**.
- Example: "Purchase multiple: 10.0x LTM EBITDA | prompt R17C3 (Assumptions section) | entry multiple".

### Owner-provided (unverified)
A fact attributed to a named person.
- Format: **value | source = prompt, attributed to <person> | type | label: owner-provided**.
- Example: "FY 2025 revenue mix: 50% service/repair, 40% retrofit, 10% new construction | prompt paragraph 3, attributed to John Smith | revenue mix | owner-provided".
- The "owner-provided" label travels downstream.

### Derived from source
A value extractable from a source-doc.
- Format: **value | source = <filename>, <section or page> | type**.
- Example: "LTM EBITDA: $X | <financials-PDF>, P&L page 1 | input value".

### GAPS
A value the model or deck needs but the prompt/source does not provide.
- Format: **gap description | required for: <model or deck task>**.
- Example: "Tax rate: NOT STATED in prompt or source-doc | required for LBO model returns calc".
- Gaps are NOT filled with defaults. The orchestrator decides whether to ask the user.

## Constraint enumeration

Beyond deliverables and assumptions, capture:

- **Format**: slide count, page count, sections.
- **Scope (in)**: quote prompt language.
- **Scope (out)**: quote prompt language.
- **Time limit**: if stated, with verbatim quote.
- **Accounting basis** (cash-basis, hard-close frequency).
- **External research**: allowed / not allowed, with citation.

## Ambiguity surfacing

Every interpretive choice that requires user judgment gets a bullet in the Ambiguities section. Examples (not exhaustive):

- Prompt enumerates four content sections but specifies "two-page PPT".
- Two distinct prompts in one folder.
- Owner-provided figure does not reconcile to the financials.
- Template has shaded cells in a section the prompt does not mention.
- Source-docs disagree on a key figure.
- Cell-color convention unstated and inferred.

Not ambiguities (do not over-surface):
- Prompt is verbose but clear.
- Unit conversion is mechanical.
- Section type is conventional (e.g., "business overview" has a known structure).

## Bias-prevention checklist (apply before returning the brief)

Before returning, re-read the brief and confirm:

- [ ] Every value has a citation. No exceptions.
- [ ] No "industry-standard" defaults inserted to fill gaps.
- [ ] No characterizations the source did not make (no "strong", "attractive", "premium", "leading" unless the source uses those words).
- [ ] Hedges preserved verbatim or in paraphrase.
- [ ] Owner-provided values labeled as such.
- [ ] Gaps listed explicitly, not silently filled.
- [ ] Background-classified files flagged as "do not draw content from".

If any check fails, fix before returning.

## Output schema reminder

The agent prompt specifies the exact markdown schema. Use the section names verbatim:

- `# Case Study Brief`
- `## Case identifier`
- `## Deliverables`
- `## Source inventory`
- `## Assumption set` (with Explicit / Owner-provided / Derived / GAPS sub-buckets)
- `## Constraints`
- `## Worker dispatch recommendation`
- `## Ambiguities`
- `## Notes`

Consistency lets the orchestrator parse and the Wave 2 workers consume without case-by-case glue.
