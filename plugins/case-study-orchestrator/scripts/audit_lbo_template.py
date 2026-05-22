#!/usr/bin/env python3
"""LBO templating audit — extends `financial-analysis:audit-xls` with checks
that the upstream skill does not perform.

Lifted from the Summit case-study post-mortem audit script and generalized.
The checks here are templating-convention checks: they catch defects that pass
a structural audit but break a real Excel model on any input change. Examples:
operating rows without hold-flag gating, one-time S&U items hardcoded to a
single column, debt amort without `MIN(amort, opening_balance)` cap, sensitivity
tables stored as numeric literals instead of native Excel data tables.

The bundled `case-modeler` agent invokes this before returning a deliverable.
Exit code is 0 on PASS, 1 on any CRITICAL finding. WARN findings print but
do not fail. Add new checks by extending the `CHECKS` list at the bottom.

Usage:
    python audit_lbo_template.py <filled.xlsx> \\
        --sheet "Model Test" \\
        --hold-flag-row 13 --acq-flag-row 12 --exit-flag-row 14 \\
        --time-grid K:BS --hold-cols L:AE \\
        --su-uses-cell K50 --su-sources-cell K54 \\
        --closing-debt-exit-cell AE35

Most flags have sensible defaults that match Summit / typical PE quarterly
LBO templates. Override as needed per case.
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

ERROR_TOKENS = ("#REF!", "#VALUE!", "#DIV/0!", "#N/A", "#NAME?", "#NUM!", "#NULL!")
# Allowlist of literal numbers that are legitimate inside formulas.
# - 0/1: flag fills, identity branches.
# - 2/4: quarterly grain, annualization factors.
# - 3/12: month-arithmetic inside EOMONTH / DATE / index chains.
# - 100/1000: percent / ks conversions.
# - 365: day-count conventions.
ALLOWED_HARDCODE_NUMS = {"0", "1", "2", "3", "4", "12", "100", "365", "1000"}


@dataclass
class Finding:
    severity: str  # "CRITICAL" | "WARN" | "INFO"
    location: str
    category: str
    detail: str


@dataclass
class AuditContext:
    path: Path
    sheet: str
    hold_flag_row: int
    acq_flag_row: int
    exit_flag_row: int
    time_grid: tuple[str, str]  # ("K", "BS")
    hold_cols: tuple[str, str]  # ("L", "AE")
    su_uses_cell: str
    su_sources_cell: str
    closing_debt_exit_cell: str
    findings: list[Finding] = field(default_factory=list)

    def add(self, severity: str, location: str, category: str, detail: str = "") -> None:
        self.findings.append(Finding(severity, location, category, detail))


def _col_letter_to_idx(col: str) -> int:
    n = 0
    for ch in col:
        n = n * 26 + (ord(ch.upper()) - ord("A") + 1)
    return n


def _col_idx_to_letter(idx: int) -> str:
    from openpyxl.utils import get_column_letter

    return get_column_letter(idx)


def check_error_cells(ctx: AuditContext, ws_values) -> None:
    for row in ws_values.iter_rows():
        for cell in row:
            v = cell.value
            if isinstance(v, str) and any(tok in v for tok in ERROR_TOKENS):
                ctx.add("CRITICAL", cell.coordinate, "Formula error", f"value={v!r}")


def check_sources_equal_uses(ctx: AuditContext, ws_values) -> None:
    uses = ws_values[ctx.su_uses_cell].value
    sources = ws_values[ctx.su_sources_cell].value
    if uses is None or sources is None:
        ctx.add(
            "WARN",
            f"{ctx.su_uses_cell}/{ctx.su_sources_cell}",
            "S=U cached values missing",
            "openpyxl read None — open in Excel/LibreOffice to recalc, then re-run",
        )
        return
    try:
        delta = abs(float(uses) - float(sources))
    except (TypeError, ValueError):
        ctx.add("CRITICAL", f"{ctx.su_uses_cell}/{ctx.su_sources_cell}", "S=U non-numeric")
        return
    if delta > 1.0:
        ctx.add(
            "CRITICAL",
            f"{ctx.su_uses_cell}/{ctx.su_sources_cell}",
            "Sources != Uses",
            f"delta={delta}",
        )


def check_terminal_debt(ctx: AuditContext, ws_values) -> None:
    v = ws_values[ctx.closing_debt_exit_cell].value
    if v is None:
        ctx.add(
            "WARN",
            ctx.closing_debt_exit_cell,
            "Terminal closing-debt cached value missing",
            "openpyxl read None — open in Excel/LibreOffice to recalc",
        )
        return
    try:
        if abs(float(v)) > 1.0:
            ctx.add(
                "CRITICAL",
                ctx.closing_debt_exit_cell,
                "Debt not retired at exit",
                f"value={v}",
            )
    except (TypeError, ValueError):
        ctx.add("CRITICAL", ctx.closing_debt_exit_cell, "Terminal debt non-numeric")


def check_hold_flag_gating(ctx: AuditContext, ws_formulas) -> None:
    """Every operating row in the hold range should multiply by *<col>$<hold-flag-row>.

    Heuristic: iterate every cell across the hold-cols range; for any formula cell,
    if the formula does not reference the hold flag row AND does not reference one
    of the other flag rows (acq/exit), flag it. Permissive — we only flag rows
    that look like operating rows (have formulas across multiple cols).

    Known false positives: rows that depend on a gated upstream row (e.g.,
    `L143 = L142` where L142 already has the gate) will fire because the heuristic
    does not trace dependencies. Findings are emitted as WARN, not CRITICAL —
    the modeler should review each row, not treat the count as a defect count.
    """
    col_start = _col_letter_to_idx(ctx.hold_cols[0])
    col_end = _col_letter_to_idx(ctx.hold_cols[1])
    flag_row = ctx.hold_flag_row
    acq_row = ctx.acq_flag_row
    exit_row = ctx.exit_flag_row

    flag_refs = (f"${flag_row}", f"${acq_row}", f"${exit_row}")
    suspect_rows: dict[int, int] = {}

    for row in ws_formulas.iter_rows(min_col=col_start, max_col=col_end):
        formulas_in_row = [c for c in row if isinstance(c.value, str) and c.value.startswith("=")]
        if len(formulas_in_row) < 3:
            continue
        # Skip the flag rows themselves.
        r = formulas_in_row[0].row
        if r in (flag_row, acq_row, exit_row):
            continue
        ungated = [c for c in formulas_in_row if not any(f in c.value for f in flag_refs)]
        if len(ungated) >= 3:
            suspect_rows[r] = suspect_rows.get(r, 0) + len(ungated)

    for r, count in sorted(suspect_rows.items()):
        ctx.add(
            "WARN",
            f"row {r}",
            "Operating row may lack flag-row gating",
            f"{count} formulas across hold cols without *${flag_row}/*${acq_row}/*${exit_row}",
        )


def check_hold_flag_sum(ctx: AuditContext, ws_values, declared_periods: int | None) -> None:
    if declared_periods is None:
        return
    col_start = _col_letter_to_idx(ctx.time_grid[0])
    col_end = _col_letter_to_idx(ctx.time_grid[1])
    total = 0
    fire_cols: list[str] = []
    for c in range(col_start, col_end + 1):
        v = ws_values.cell(row=ctx.hold_flag_row, column=c).value
        if v == 1:
            fire_cols.append(_col_idx_to_letter(c))
            total += 1
        elif isinstance(v, (int, float)):
            total += v
    if total != declared_periods:
        ctx.add(
            "CRITICAL",
            f"row {ctx.hold_flag_row}",
            f"Hold flag sum {total} != declared {declared_periods}",
            f"fires={fire_cols}",
        )


def check_acq_exit_flag_uniqueness(ctx: AuditContext, ws_values) -> None:
    col_start = _col_letter_to_idx(ctx.time_grid[0])
    col_end = _col_letter_to_idx(ctx.time_grid[1])
    acq_cols = [
        _col_idx_to_letter(c)
        for c in range(col_start, col_end + 1)
        if ws_values.cell(row=ctx.acq_flag_row, column=c).value == 1
    ]
    exit_cols = [
        _col_idx_to_letter(c)
        for c in range(col_start, col_end + 1)
        if ws_values.cell(row=ctx.exit_flag_row, column=c).value == 1
    ]
    if len(acq_cols) != 1:
        ctx.add(
            "CRITICAL",
            f"row {ctx.acq_flag_row}",
            "Acq flag should fire in exactly one column",
            f"fires={acq_cols}",
        )
    if len(exit_cols) != 1:
        ctx.add(
            "CRITICAL",
            f"row {ctx.exit_flag_row}",
            "Exit flag should fire in exactly one column",
            f"fires={exit_cols}",
        )


def check_hardcoded_numbers_in_formulas(ctx: AuditContext, ws_formulas) -> None:
    col_start = _col_letter_to_idx(ctx.time_grid[0])
    col_end = _col_letter_to_idx(ctx.time_grid[1])
    suspicious: list[tuple[str, str, str]] = []
    num_pattern = re.compile(r"(?<![A-Z\$\d\.])(\d+(?:\.\d+)?)")
    for row in ws_formulas.iter_rows(min_col=col_start, max_col=col_end):
        for cell in row:
            v = cell.value
            if not (isinstance(v, str) and v.startswith("=")):
                continue
            for m in num_pattern.finditer(v):
                num = m.group(1)
                if num in ALLOWED_HARDCODE_NUMS:
                    continue
                suspicious.append((cell.coordinate, v, num))
    if suspicious:
        for coord, formula, num in suspicious[:25]:
            ctx.add(
                "WARN",
                coord,
                "Hardcoded number in formula",
                f"value {num!r} in {formula}",
            )
        if len(suspicious) > 25:
            ctx.add("INFO", "", "Truncated hardcode list", f"+{len(suspicious)-25} more")


def check_sensitivity_table_format(ctx: AuditContext, wb, sens_specs: list[dict[str, str]]) -> None:
    """For each declared sensitivity range, confirm it is a native Excel data table
    (DataTableFormula) rather than a hardcoded numeric grid."""
    if not sens_specs:
        return
    ws = wb[ctx.sheet]
    for spec in sens_specs:
        rng = spec["range"]  # e.g. "N93:T99"
        # openpyxl exposes data_tables via ws.data_tables (Worksheet attribute)
        # but the API is internal — checking for DataTableFormula on cells in range
        # is the most reliable cross-version approach.
        try:
            from openpyxl.worksheet.formula import DataTableFormula  # noqa: F401
        except ImportError:
            ctx.add("INFO", rng, "DataTableFormula class unavailable", "skipping check")
            return
        found = False
        try:
            top_left, bottom_right = rng.split(":")
            for row in ws[top_left + ":" + bottom_right]:
                for cell in row:
                    if cell.value is not None and type(cell.value).__name__ == "DataTableFormula":
                        found = True
                        break
                if found:
                    break
        except Exception as e:
            ctx.add("WARN", rng, "Could not inspect sensitivity range", str(e))
            continue
        if not found:
            ctx.add(
                "CRITICAL",
                rng,
                "Sensitivity table is not a native Excel data table",
                "Found hardcoded numerics or formulas where DataTableFormula expected. "
                "Use plugins/case-study-orchestrator/scripts/sensitivity_datatable.py.",
            )


def check_assumption_labels(ctx: AuditContext, wb) -> None:
    """Confirm in-workbook assumption labels exist — either as cell comments
    or as a tab named Assumptions / Assumption / Notes."""
    has_assumption_tab = any(
        s.lower() in ("assumptions", "assumption", "notes") for s in wb.sheetnames
    )
    comment_count = 0
    for ws in wb.worksheets:
        for row in ws.iter_rows():
            for cell in row:
                if cell.comment is not None:
                    comment_count += 1
    if not has_assumption_tab and comment_count == 0:
        ctx.add(
            "WARN",
            "workbook",
            "No in-workbook assumption labels found",
            "Per case-modeler.md §5, every blue-cell input and judgment call must "
            "carry an in-workbook source label as an Excel comment or in an "
            "Assumptions tab. Chat-message labels alone do not satisfy.",
        )


def run_audit(ctx: AuditContext, sens_specs: list[dict[str, str]], declared_hold_periods: int | None) -> int:
    try:
        from openpyxl import load_workbook
    except ImportError:
        print("ERROR: openpyxl not installed (pip install openpyxl)", file=sys.stderr)
        return 2

    wb_formulas = load_workbook(ctx.path, data_only=False)
    wb_values = load_workbook(ctx.path, data_only=True)

    if ctx.sheet not in wb_formulas.sheetnames:
        ctx.add("CRITICAL", ctx.sheet, "Required sheet missing", f"sheets={wb_formulas.sheetnames}")
        _print_findings(ctx)
        return 1

    ws_formulas = wb_formulas[ctx.sheet]
    ws_values = wb_values[ctx.sheet]

    check_error_cells(ctx, ws_values)
    check_sources_equal_uses(ctx, ws_values)
    check_terminal_debt(ctx, ws_values)
    check_hold_flag_gating(ctx, ws_formulas)
    check_hold_flag_sum(ctx, ws_values, declared_hold_periods)
    check_acq_exit_flag_uniqueness(ctx, ws_values)
    check_hardcoded_numbers_in_formulas(ctx, ws_formulas)
    check_sensitivity_table_format(ctx, wb_formulas, sens_specs)
    check_assumption_labels(ctx, wb_formulas)

    return _print_findings(ctx)


def _print_findings(ctx: AuditContext) -> int:
    crit = [f for f in ctx.findings if f.severity == "CRITICAL"]
    warn = [f for f in ctx.findings if f.severity == "WARN"]
    info = [f for f in ctx.findings if f.severity == "INFO"]

    print(f"=== LBO templating audit: {ctx.path.name} ===")
    print(f"Findings: {len(crit)} CRITICAL, {len(warn)} WARN, {len(info)} INFO")
    for f in ctx.findings:
        print(f"[{f.severity}] {f.location}: {f.category} — {f.detail}")
    return 1 if crit else 0


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("path", type=Path, help="Filled .xlsx to audit")
    p.add_argument("--sheet", default="Model Test")
    p.add_argument("--hold-flag-row", type=int, default=13)
    p.add_argument("--acq-flag-row", type=int, default=12)
    p.add_argument("--exit-flag-row", type=int, default=14)
    p.add_argument("--time-grid", default="K:BS", help="Time-grid column range, e.g. K:BS")
    p.add_argument("--hold-cols", default="L:AE", help="Hold-period column range, e.g. L:AE")
    p.add_argument("--su-uses-cell", default="K50")
    p.add_argument("--su-sources-cell", default="K54")
    p.add_argument("--closing-debt-exit-cell", default="AE35")
    p.add_argument("--declared-hold-periods", type=int, default=None,
                   help="If set, audit confirms hold-flag sum equals this number.")
    p.add_argument("--sensitivity-range", action="append", default=[],
                   help="Repeatable: a sensitivity range that MUST be a native Excel data table. "
                        'E.g. --sensitivity-range "N93:T99"')
    args = p.parse_args()

    if not args.path.exists():
        print(f"ERROR: file not found: {args.path}", file=sys.stderr)
        return 2

    tg_start, tg_end = args.time_grid.split(":")
    hc_start, hc_end = args.hold_cols.split(":")
    ctx = AuditContext(
        path=args.path,
        sheet=args.sheet,
        hold_flag_row=args.hold_flag_row,
        acq_flag_row=args.acq_flag_row,
        exit_flag_row=args.exit_flag_row,
        time_grid=(tg_start, tg_end),
        hold_cols=(hc_start, hc_end),
        su_uses_cell=args.su_uses_cell,
        su_sources_cell=args.su_sources_cell,
        closing_debt_exit_cell=args.closing_debt_exit_cell,
    )
    sens_specs = [{"range": r} for r in args.sensitivity_range]
    return run_audit(ctx, sens_specs, args.declared_hold_periods)


if __name__ == "__main__":
    sys.exit(main())
