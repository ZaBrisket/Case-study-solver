---
name: deck-build-method
description: Method for building accurate, source-grounded presentation deliverables from a case-study brief. Plugin-skill decision tree, slide-count-compliance discipline, source citation conventions, deck QC checklist, and bias-prevention rules. Preloaded into the deck-builder subagent.
user-invocable: false
---

# Deck Build — Method

Preloaded into the `deck-builder` subagent. The QC checklist below is the spine of this skill; everything else is supporting context.

## Three rules that govern this skill

1. **Brief is the only source of values and claims.** Numbers come from the brief's assumption set. Qualitative claims restate source-doc language. No editorial framing, no inferred narrative.
2. **Slide count compliance is non-negotiable.** The prompt's slide count is the slide count. Period.
3. **Ib-check-deck (or check-deck) plus manual QC are both mandatory.** Programmatic check catches mechanical inconsistencies; manual QC catches editorial drift.

## Skill-selection decision tree

```
1. Is this a 1-4 slide target / transaction overview?
   YES → investment-banking:strip-profile

2. Is this a multi-slide pitch deck with a user-provided template?
   YES → investment-banking:pitch-deck

3. Is this a single-page company profile?
   YES → investment-banking:one-pager

4. Is this a two-slide transaction overview from source docs?
   YES → investment-banking:strip-profile (slide 1) + anthropic-skills:pptx (slide 2)

5. Is this an IC memo (text-heavy, multi-page)?
   YES → private-equity:ic-memo

6. Is this a CIM?
   YES → investment-banking:cim

7. Is this a teaser?
   YES → investment-banking:teaser

8. Is this an earnings update?
   YES → equity-research:earnings-analysis

9. Is this an initiating-coverage report?
   YES → equity-research:initiating-coverage

10. Is this a morning note?
    YES → equity-research:morning-note

11. Is this a sector overview?
    YES → equity-research:sector-overview

12. Is this a competitive landscape?
    YES → financial-analysis:competitive-analysis

13. Refreshing an existing deck with new numbers?
    YES → financial-analysis:deck-refresh

14. Atypical / no fit
    → anthropic-skills:pptx, build from brief's slide list
```

**Always end with**: `financial-analysis:ib-check-deck` (or `financial-analysis:check-deck` for non-IB-formal decks).

## Anthropic-plugin presentation skills — quick reference

- `investment-banking:strip-profile` — 1-4 slide single-company or single-transaction profile. Workhorse.
- `investment-banking:pitch-deck` — populate a user-provided template.
- `investment-banking:one-pager` — single-page branded profile.
- `investment-banking:cim` — sell-side confidential information memorandum.
- `investment-banking:teaser` — anonymous one-page.
- `investment-banking:buyer-list` — buyer universe (tabular).
- `investment-banking:process-letter` — sell-side bidder instructions.
- `investment-banking:datapack-builder` — normalize deal data before slide assembly.
- `private-equity:ic-memo` — IC memo, docx or pptx.
- `private-equity:dd-checklist` — diligence checklist (precursor to a watchouts slide).
- `private-equity:value-creation-plan` / `private-equity:value-creation` — synergy and 100-day-plan content.
- `private-equity:screen-deal` / `private-equity:deal-screening` — quick screen on an inbound deal.
- `equity-research:initiating-coverage` / `equity-research:initiate` — full initiation.
- `equity-research:earnings-analysis` / `equity-research:earnings` — earnings update.
- `equity-research:earnings-preview` — pre-earnings.
- `equity-research:morning-note` — short note.
- `equity-research:sector-overview` / `equity-research:sector` — sector primer.
- `equity-research:thesis-tracker` / `equity-research:thesis` — investment thesis.
- `financial-analysis:competitive-analysis` — competitive landscape deck.
- `financial-analysis:deck-refresh` — update existing deck with new numbers.
- `financial-analysis:ib-check-deck` — mandatory QC for IB-formal decks.
- `financial-analysis:check-deck` — lighter QC for internal / non-IB decks.
- `anthropic-skills:pptx` — fallback / custom layouts.
- `anthropic-skills:docx` — memo deliverables.
- `anthropic-skills:pdf` — extract specific source-doc facts.
- `design:ux-copy` / `design:ux-writing` — microcopy polish (optional).

## Deck patterns by deliverable type

### Two-slide transaction overview (Republic Services pattern)

- **Slide 1**: Target overview. Sections: company description, business segments, geographic footprint, customer/end-market mix, key financial metrics. Use `investment-banking:strip-profile` with `slide_count=1`.
- **Slide 2**: Transaction details. Sections: announcement date, deal value, financing, multiple paid, strategic rationale, synergy estimates (only if the source quantifies them), expected close, equity-research take. Build with `anthropic-skills:pptx` directly or first run `investment-banking:datapack-builder` to extract a clean deal-data table.

### Two-page opportunity overview (Vortex Doors pattern)

- **Page 1**: Business overview + Investment highlights.
  - Business overview: `investment-banking:strip-profile` for the company-profile half.
  - Investment highlights: bullets that enumerate facts from the brief and source-docs. No editorial framing. If the brief lacks support for a highlight, drop the bullet.
- **Page 2**: Synergy opportunities + Diligence watchouts.
  - Synergies: `private-equity:value-creation-plan` can seed themes (cross-sell, route density, procurement, fleet rationalization, customer overlap). Each theme on the slide is one the source materials and the brief support. Themes the brief does not support are dropped.
  - Diligence watchouts: from the brief's GAPS section, plus `private-equity:dd-checklist` items the brief flags as relevant. Each watchout has a clear "why" tied to a brief or source-doc reference.

### Multi-page IC memo

- `private-equity:ic-memo`. Output is docx or pptx.
- Sections: Exec Summary, Investment Thesis, Business Overview, Market, Financials, Valuation, Returns, Risks, Recommendation.
- Each section's content traces to brief / source / model. No invented narrative.

### Earnings update

- `equity-research:earnings-analysis`. Multi-page docx.
- Sections: beat/miss table, operating metrics, updated estimates, revised thesis, risks/catalysts.

### Sector overview

- `equity-research:sector-overview`.
- Sections: market sizing, growth drivers, competitive landscape, leading players, valuation framework, outlook.

## Slide-count compliance

The most-failed test. Match exactly.

- "Two slides" → 2.
- "1-2 slides" → range; default to 2 for a transaction overview, 1 for a strip profile of a single small target.
- "Two-page PPT" with multiple content sections → 2 slides, pack content sections appropriately.
- If the prompt's count and content sections genuinely don't fit (e.g., "1 slide" covering 6 sections), escalate to the orchestrator as a format-content conflict. Do not silently expand.

## Source citation conventions

Every fact has a source.

- **Numbers**: cite inline ("Source: GFL Press Release, 10/1/20") or in a footnote at the bottom of the slide.
- **Qualitative claims**: same — inline citation or footnote.
- **Owner-provided values**: "Per management" or "Per owner" inline; footnote: "Owner-provided; unverified". This label travels onto every slide that uses the value.
- **Quoted passages**: in quotation marks with citation. Preserve hedges verbatim.

## Mandatory deck QC checklist

Walk this before returning. Both ib-check-deck and manual checks are required.

### Per slide

- [ ] **Slide title** matches the corresponding section name in the prompt verbatim.
- [ ] **Every number** appears in the brief's assumption set or is computed from values that do.
- [ ] **Every qualitative claim** restates source-doc language (direct quote or close paraphrase preserving hedges).
- [ ] **Owner-provided values labeled** ("Per management" or "Per owner") with unverified-status footnote.
- [ ] **Unit conventions consistent** on the slide ($mm vs $000's; %; x).
- [ ] **Decimal precision consistent** on the slide for the same metric.
- [ ] **No characterization** the source does not state or directly support.
- [ ] **No filler sentiment** ("strong", "attractive", "premium", "compelling", "differentiated", "high-quality") unless the source uses those words.
- [ ] **Footnote sources** at the bottom, small font.
- [ ] **No placeholder text** ("Lorem ipsum", "TBD", "Sample", "Insert text here").

### Across slides

- [ ] **Same metric, same value** on every slide that mentions it.
- [ ] **Unit conventions consistent** across slides.
- [ ] **Decimal precision consistent** across slides for the same metric.
- [ ] **Typeface, accent color, spacing consistent** across slides.

### Format compliance

- [ ] **Slide count** matches the brief exactly.
- [ ] **Section list** matches the brief exactly, in order, with the brief's section names.
- [ ] **Orientation and page size** match the prompt (default portrait letter for two-page PPTs; default widescreen 16:9 for standard pitch decks).

### Bias scan

- [ ] **No editorial framing.** Drop bullets that characterize the target without source support.
- [ ] **No selective quoting.** Re-read each quoted passage; confirm it represents the source's overall point.
- [ ] **No inferred intent.** Sections the prompt did not enumerate are not invented.
- [ ] **No fabricated specifics.** "Synergy estimate of $X" only if the source quantifies the synergy.
- [ ] **No invented diligence items.** Diligence watchouts come from brief gaps, source materials, or the prompt's stated concerns.

### Background-source exclusion

- [ ] **No content** drawn from files the brief classified as `background`.

### Programmatic QC

- [ ] **`financial-analysis:ib-check-deck`** (or `check-deck`) runs. Resolve every finding. Findings that trace to a brief gap → drop the unsupported claim; do not invent support.

### Final verification

- [ ] **File opens without error** in python-pptx after the QC.
- [ ] **Slide count correct.**
- [ ] **All slide titles correct.**
- [ ] **No leftover placeholder text** in the final file (grep slide text for "Lorem", "TBD", "Sample text", "Insert").

## Things to never do

- Produce a slide count different from the prompt's specification.
- Invent a numerical claim, a specific synergy dollar value, a diligence item the brief does not flag.
- Editorialize. The source describes, you describe; the source does not promote, you do not promote.
- Selectively quote past the source's hedges.
- Read the model-builder's xlsx for figures (brief is the source).
- Draw content from a `background`-classified file.
- Skip ib-check-deck.
- Use placeholder text in the final file.
- Overwrite the user's existing file (version up: `v1` → `v2` → … → `vF`).
