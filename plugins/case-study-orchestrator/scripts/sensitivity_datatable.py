#!/usr/bin/env python3
"""Author native Excel two-input data tables in a headless openpyxl flow.

Background. openpyxl writes formulas without cached values, and its public API
does not expose a clean "add a two-input data table" call. Hardcoding numeric
IRR grids works at first but the user has to replace them with live `DataTable`
formulas by hand to keep the model dynamic. The Summit case study post-mortem
showed this was the single material gap between the plugin's first deliverable
and what got sent to the hiring manager.

This helper writes the OOXML `<f t="dataTable" dt2D="1" r1="..." r2="...">`
element directly via openpyxl's internal `DataTableFormula` class. The result
opens in Excel as a native two-input data table that re-computes when its
inputs change.

Usage (Python):

    from openpyxl import load_workbook
    from sensitivity_datatable import write_two_input_datatable

    wb = load_workbook("model.xlsx")
    ws = wb["Model Test"]
    # Anchor formula at N92 must already point to the metric you're sensitizing
    # (e.g., `=I84` for Investor IRR).
    write_two_input_datatable(
        ws,
        table_range="N93:T99",       # the body of the table (excludes the row/col headers)
        row_input_cell="H58",        # the cell whose value varies along the row axis
        col_input_cell="H47",        # the cell whose value varies along the column axis
    )
    wb.save("model.xlsx")

Notes:
- `table_range` is the body of the table (the IRR/MOIC cells), not the header
  row/column. Header cells should already contain the axis values (e.g., entry
  multiples 8.0, 8.5, 9.0, ...; exit multiples down the rows).
- The cell immediately above `table_range`'s top-left (one row above, in the
  same first column) is the formula that points to the metric — e.g., N92
  contains `=I84`. openpyxl preserves this; you do not need to write it here.
- Range references can be on any sheet; the helper assumes the table and the
  input cells live on the same sheet for simplicity. Adjust if your template
  uses cross-sheet inputs.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path


def write_two_input_datatable(
    ws,
    table_range: str,
    row_input_cell: str,
    col_input_cell: str,
) -> None:
    """Write a native Excel two-input data table over `table_range` on worksheet `ws`.

    The cell immediately above `table_range`'s top-left (the anchor) must already
    contain a formula pointing to the metric being sensitized. This function does
    not write or modify the anchor.
    """
    try:
        from openpyxl.worksheet.formula import DataTableFormula
    except ImportError as e:
        raise RuntimeError(
            "openpyxl >= 3.0.5 required for DataTableFormula. "
            f"Underlying ImportError: {e}"
        )

    # Two-input data tables use t="dataTable" dt2D="1". r1 = row input, r2 = column input.
    formula = DataTableFormula(
        t="dataTable",
        ref=table_range,
        dt2D=True,
        dtr=False,  # not a one-input row-orientation table
        r1=row_input_cell,
        r2=col_input_cell,
        ca=True,  # always-calculate
    )

    # openpyxl stores array/data-table formulas at the top-left cell of the range.
    # Iterate the range and assign the formula object to the top-left cell only;
    # the other cells in the range render as part of the data table.
    top_left, _ = table_range.split(":")
    cell = ws[top_left]
    cell.value = formula


def write_one_input_datatable(
    ws,
    table_range: str,
    input_cell: str,
    orientation: str = "column",
) -> None:
    """Write a one-input data table.

    `orientation`:
      - "column": the input varies down the rows; the metric varies across the columns
        (one row of formulas, varying inputs down).
      - "row":    the input varies across the columns; the metric varies down the rows
        (one column of formulas, varying inputs across).
    """
    try:
        from openpyxl.worksheet.formula import DataTableFormula
    except ImportError as e:
        raise RuntimeError(
            "openpyxl >= 3.0.5 required for DataTableFormula. "
            f"Underlying ImportError: {e}"
        )

    dtr = orientation == "row"
    formula = DataTableFormula(
        t="dataTable",
        ref=table_range,
        dt2D=False,
        dtr=dtr,
        r1=input_cell,
        ca=True,
    )
    top_left, _ = table_range.split(":")
    ws[top_left].value = formula


def main() -> int:
    """CLI for headless invocation, useful for one-off scripting."""
    p = argparse.ArgumentParser(description="Author an Excel data table in a headless flow.")
    p.add_argument("xlsx", type=Path)
    p.add_argument("--sheet", required=True)
    p.add_argument("--range", required=True, help="Table range, e.g. N93:T99")
    p.add_argument("--row-input", help="Row input cell (two-input or one-input column-orientation)")
    p.add_argument("--col-input", help="Column input cell (two-input)")
    p.add_argument("--orientation", choices=("column", "row"), default="column",
                   help="One-input orientation; ignored when --col-input is set")
    args = p.parse_args()

    try:
        from openpyxl import load_workbook
    except ImportError:
        print("openpyxl required", file=sys.stderr)
        return 2

    wb = load_workbook(args.xlsx)
    ws = wb[args.sheet]
    if args.col_input:
        if not args.row_input:
            print("--row-input required with --col-input (two-input table)", file=sys.stderr)
            return 2
        write_two_input_datatable(ws, args.range, args.row_input, args.col_input)
    elif args.row_input:
        write_one_input_datatable(ws, args.range, args.row_input, args.orientation)
    else:
        print("Provide --row-input (one-input) or --row-input + --col-input (two-input)", file=sys.stderr)
        return 2
    wb.save(args.xlsx)
    print(f"Wrote data table at {args.sheet}!{args.range}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
