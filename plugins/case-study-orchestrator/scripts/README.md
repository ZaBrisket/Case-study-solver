# Plugin-bundled helpers

These scripts are invoked by the `case-modeler` agent. They live here so each
case run doesn't have to scaffold ad-hoc Python.

## audit_lbo_template.py

Extends `financial-analysis:audit-xls` with LBO templating-convention checks
that the upstream skill does not perform — hold-flag gating, S=U numeric tie,
terminal closing-debt, acq/exit flag uniqueness, sensitivity-table format,
in-workbook assumption labels. Lifted from the Summit case post-mortem.

```bash
python audit_lbo_template.py path/to/Model.FILLED.xlsx \
    --sheet "Model Test" \
    --declared-hold-periods 20 \
    --sensitivity-range "N93:T99" \
    --sensitivity-range "Y93:AE99"
```

Exit code 0 on PASS, 1 on any CRITICAL finding.

## sensitivity_datatable.py

Authors native Excel two-input data tables (`DataTableFormula`) in a headless
openpyxl flow. Use this instead of hardcoding numeric IRR grids — the user
should not have to replace your sensitivity tables by hand.

```python
from sensitivity_datatable import write_two_input_datatable
write_two_input_datatable(ws, "N93:T99", row_input_cell="H58", col_input_cell="H47")
```

## preserve_protected_sheets.py

Copies an XLSX to a destination path while patching only specified sheets via
openpyxl. Reference sheets (Answer Key, Variance) stay byte-identical to the
source, avoiding float-precision drift that a normal openpyxl load/save would
introduce.

```python
from preserve_protected_sheets import patch_sheets_in_place
patch_sheets_in_place(
    src="Template.xlsx",
    dst="_output/Template.FILLED.xlsx",
    sheets_to_patch=["Model Test"],
    patch_fn=fill_model,
)
```
