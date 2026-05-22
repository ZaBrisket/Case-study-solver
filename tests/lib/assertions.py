"""Structural and numerical assertions for produced deliverables.

Each check_* function takes the target file and a dict of named checks from
the case's expected.json, and returns a list of failure strings (empty = pass).

Numerical tolerances default to:
  - IRR / multiples / rates: ±0.001 absolute (i.e., ±0.1pp)
  - MoM / multiples in x: ±0.05 absolute
  - Dollar amounts: ±$1 (sources-equal-uses tie must be exact)

Override per-check by passing a `tolerance` field on the check.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

ERROR_TOKENS = ("#REF", "#DIV/0", "#NAME", "#VALUE", "#N/A")


def _approx(actual: float, expected: float, tol: float) -> bool:
    return abs(actual - expected) <= tol


def check_xlsx(path: Path, checks: dict[str, Any]) -> list[str]:
    try:
        from openpyxl import load_workbook
    except ImportError:
        return [f"{path.name}: openpyxl not installed (pip install openpyxl)"]

    failures: list[str] = []
    wb_formulas = load_workbook(path, data_only=False)
    wb_values = load_workbook(path, data_only=True)

    # No error cells anywhere.
    if checks.get("no_error_cells", True):
        for sheet in wb_values.sheetnames:
            for row in wb_values[sheet].iter_rows(values_only=True):
                for v in row:
                    if isinstance(v, str) and any(tok in v for tok in ERROR_TOKENS):
                        failures.append(f"{path.name}:{sheet}: error cell containing {v!r}")
                        break

    # Sheet existence.
    for sheet in checks.get("required_sheets", []):
        if sheet not in wb_values.sheetnames:
            failures.append(f"{path.name}: missing required sheet {sheet!r}")

    # Named-cell value assertions: {"sheet": "...", "cell": "B17", "value": 850000000, "tolerance": 1}.
    for spec in checks.get("cells", []):
        sheet = spec["sheet"]
        cell = spec["cell"]
        expected = spec["value"]
        tol = spec.get("tolerance", 1.0)
        actual = wb_values[sheet][cell].value
        if actual is None:
            failures.append(f"{path.name}:{sheet}!{cell}: empty, expected {expected}")
            continue
        try:
            if not _approx(float(actual), float(expected), tol):
                failures.append(
                    f"{path.name}:{sheet}!{cell}: {actual} != {expected} (tol {tol})"
                )
        except (TypeError, ValueError):
            failures.append(f"{path.name}:{sheet}!{cell}: non-numeric value {actual!r}")

    # BS balance: pairs of (assets_cell, le_cell) per period.
    for pair in checks.get("bs_balance", []):
        sheet = pair["sheet"]
        a = wb_values[sheet][pair["assets"]].value
        le = wb_values[sheet][pair["liab_equity"]].value
        try:
            if not _approx(float(a), float(le), 1.0):
                failures.append(
                    f"{path.name}:{sheet}: BS break {a} != {le} at {pair['assets']}/{pair['liab_equity']}"
                )
        except (TypeError, ValueError):
            failures.append(f"{path.name}:{sheet}: BS cells non-numeric")

    # Sources = Uses: single pair.
    su = checks.get("sources_equal_uses")
    if su:
        sheet = su["sheet"]
        s = wb_values[sheet][su["sources"]].value
        u = wb_values[sheet][su["uses"]].value
        try:
            if abs(float(s) - float(u)) > 1.0:
                failures.append(f"{path.name}:{sheet}: Sources {s} != Uses {u}")
        except (TypeError, ValueError):
            failures.append(f"{path.name}:{sheet}: S/U cells non-numeric")

    # Calculation cells must contain formulas, not literals.
    for ref in checks.get("must_be_formula", []):
        sheet = ref["sheet"]
        cell = ref["cell"]
        v = wb_formulas[sheet][cell].value
        if not (isinstance(v, str) and v.startswith("=")):
            failures.append(f"{path.name}:{sheet}!{cell}: not a formula (got {v!r})")

    # Sensitivity ranges must be native Excel data tables, not hardcoded numerics.
    # Spec: {"sheet": "...", "range": "N93:T99"}.
    for ref in checks.get("must_be_datatable", []):
        sheet = ref["sheet"]
        rng = ref["range"]
        ws = wb_formulas[sheet]
        found = False
        try:
            top_left, _ = rng.split(":")
            for row in ws[rng]:
                for c in row:
                    if c.value is not None and type(c.value).__name__ == "DataTableFormula":
                        found = True
                        break
                if found:
                    break
        except Exception as e:
            failures.append(f"{path.name}:{sheet}!{rng}: could not inspect range ({e})")
            continue
        if not found:
            failures.append(
                f"{path.name}:{sheet}!{rng}: range is not a native Excel DataTableFormula "
                f"(use plugins/case-study-orchestrator/scripts/sensitivity_datatable.py)"
            )

    return failures


def check_pptx(path: Path, checks: dict[str, Any]) -> list[str]:
    try:
        from pptx import Presentation
    except ImportError:
        return [f"{path.name}: python-pptx not installed (pip install python-pptx)"]

    failures: list[str] = []
    prs = Presentation(path)

    expected_count = checks.get("slide_count")
    if expected_count is not None and len(prs.slides) != expected_count:
        failures.append(
            f"{path.name}: slide count {len(prs.slides)} != {expected_count}"
        )

    expected_titles = checks.get("slide_titles", [])
    for i, expected_title in enumerate(expected_titles):
        if i >= len(prs.slides):
            failures.append(f"{path.name}: missing slide {i + 1}")
            continue
        slide = prs.slides[i]
        actual_title = None
        for shape in slide.shapes:
            if shape.has_text_frame and shape.text_frame.text.strip():
                actual_title = shape.text_frame.text.strip().splitlines()[0]
                break
        if actual_title != expected_title:
            failures.append(
                f"{path.name}: slide {i + 1} title {actual_title!r} != {expected_title!r}"
            )

    # Placeholder-text scan.
    if checks.get("no_placeholder_text", True):
        forbidden = ("Lorem ipsum", "TBD", "Sample text", "Insert text here", "Click to add")
        for i, slide in enumerate(prs.slides, start=1):
            for shape in slide.shapes:
                if not shape.has_text_frame:
                    continue
                text = shape.text_frame.text
                for token in forbidden:
                    if token in text:
                        failures.append(f"{path.name}: slide {i} contains placeholder {token!r}")

    # Required substrings on specific slides (e.g., a specific dollar value).
    for spec in checks.get("required_text", []):
        slide_idx = spec["slide"] - 1
        token = spec["contains"]
        if slide_idx >= len(prs.slides):
            failures.append(f"{path.name}: required_text references slide {spec['slide']} but only {len(prs.slides)} present")
            continue
        slide_text = "\n".join(
            s.text_frame.text for s in prs.slides[slide_idx].shapes if s.has_text_frame
        )
        if token not in slide_text:
            failures.append(f"{path.name}: slide {spec['slide']} missing required text {token!r}")

    return failures
