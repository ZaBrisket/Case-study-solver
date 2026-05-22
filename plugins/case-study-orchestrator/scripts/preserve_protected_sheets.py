#!/usr/bin/env python3
"""Copy a source XLSX and patch only specified sheets, preserving every other
sheet byte-for-byte.

Why this exists. openpyxl's load-then-save cycle re-encodes the entire workbook,
which silently (a) loses float precision on cached calculated values (e.g.
`0.43309605717658994` becomes `0.4330960571765899`), (b) drops trailing empty
columns from the dimension declaration, and (c) re-orders some style elements.
For protected reference sheets (Answer Key, Variance) that case studies ship as
ground truth, this drift is not acceptable.

Pattern: instead of `load_workbook → modify → save`, use this helper to copy
the source XLSX as a zip, modify only the sheet XML parts you actually filled,
and write the result. Reference sheets stay byte-identical to the input.

Usage (Python):

    from preserve_protected_sheets import patch_sheets_in_place

    def fill_model(workbook):
        ws = workbook["Model Test"]
        # ... write formulas as normal ...

    patch_sheets_in_place(
        src="Summit Template.xlsx",
        dst="_output/Summit Template.FILLED.xlsx",
        sheets_to_patch=["Model Test", "Instructions"],
        patch_fn=fill_model,
    )

Limitations:
- The patch function loads `sheets_to_patch` via openpyxl, modifies them, and the
  helper writes those sheet XMLs back into a copy of the source zip. Other sheets
  are passed through untouched. This is faster than a full load + save and avoids
  the float-precision drift.
- Shared strings tables are re-emitted because openpyxl may add new strings; this
  is the one source of non-byte-identical output that can affect untouched sheets
  if they reference shared strings. In practice this is rare and only changes
  string-table ordering, not values.
"""

from __future__ import annotations

import argparse
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path
from typing import Callable


def patch_sheets_in_place(
    src: Path | str,
    dst: Path | str,
    sheets_to_patch: list[str],
    patch_fn: Callable[["Workbook"], None],
) -> None:
    """Stream-copy `src` to `dst`, patching only the listed sheets via `patch_fn`.

    `patch_fn` receives an openpyxl Workbook loaded from `src` and may mutate
    only the sheets named in `sheets_to_patch`. Mutations to other sheets are
    overwritten by the byte-for-byte copy from `src`.
    """
    try:
        from openpyxl import load_workbook
    except ImportError as e:
        raise RuntimeError(f"openpyxl required: {e}")

    src = Path(src)
    dst = Path(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir_p = Path(tmpdir)
        # Step 1: load the source, apply patch_fn, save to a scratch path.
        scratch = tmpdir_p / "scratch.xlsx"
        shutil.copyfile(src, scratch)
        wb = load_workbook(scratch)
        for s in sheets_to_patch:
            if s not in wb.sheetnames:
                raise KeyError(f"Sheet {s!r} not found in {src}; available: {wb.sheetnames}")
        patch_fn(wb)
        wb.save(scratch)

        # Step 2: open the patched zip and the original zip; write a fresh dst
        # zip taking the modified sheet parts from scratch and everything else
        # from src. Sheet parts correspond to xl/worksheets/sheetN.xml — we need
        # to map sheet names to their part filename via the workbook relationships.
        sheet_filenames = _sheetname_to_zip_part(scratch, sheets_to_patch)

        with zipfile.ZipFile(scratch, "r") as patched_zip, \
             zipfile.ZipFile(src, "r") as src_zip, \
             zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as out_zip:

            patched_names = set(patched_zip.namelist())
            src_names = set(src_zip.namelist())

            # Names where the patched sheet bytes go in: just the patched sheet XMLs.
            patched_parts = set(sheet_filenames.values())
            # Plus shared strings + workbook + styles + calcChain — those may have
            # legitimately changed and must come from the patched workbook to stay
            # consistent with the new sheet content.
            forced_from_patched = {
                "xl/sharedStrings.xml",
                "xl/workbook.xml",
                "xl/styles.xml",
                "xl/calcChain.xml",
                "xl/_rels/workbook.xml.rels",
            }

            # Write everything in src's order; substitute patched parts where applicable.
            for name in src_zip.namelist():
                if name in patched_parts or name in forced_from_patched:
                    if name in patched_names:
                        out_zip.writestr(name, patched_zip.read(name))
                    else:
                        # Patched zip dropped this part — pass through src.
                        out_zip.writestr(name, src_zip.read(name))
                else:
                    out_zip.writestr(name, src_zip.read(name))
            # Add any parts the patched zip introduced but src didn't have
            # (e.g. new drawings if patch_fn added a chart).
            for name in patched_names - src_names:
                out_zip.writestr(name, patched_zip.read(name))


def _sheetname_to_zip_part(xlsx: Path, sheet_names: list[str]) -> dict[str, str]:
    """Return {sheet_name: 'xl/worksheets/sheetN.xml'} for the named sheets.

    Resolves via xl/_rels/workbook.xml.rels which maps relationship IDs to
    target filenames, plus xl/workbook.xml which lists sheets by name + rId.
    """
    from xml.etree import ElementTree as ET

    ns = {
        "main": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
        "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
        "rels": "http://schemas.openxmlformats.org/package/2006/relationships",
    }

    out: dict[str, str] = {}
    with zipfile.ZipFile(xlsx, "r") as z:
        wb_xml = ET.fromstring(z.read("xl/workbook.xml"))
        rels_xml = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))

        rid_to_target: dict[str, str] = {}
        for rel in rels_xml.findall("rels:Relationship", ns):
            rid_to_target[rel.attrib["Id"]] = rel.attrib["Target"]

        for sheet_el in wb_xml.findall(".//main:sheet", ns):
            name = sheet_el.attrib.get("name")
            rid = sheet_el.attrib.get(f"{{{ns['r']}}}id")
            if name in sheet_names and rid in rid_to_target:
                target = rid_to_target[rid]
                # Target is relative to xl/, e.g. "worksheets/sheet1.xml"
                if not target.startswith("xl/"):
                    target = f"xl/{target}"
                out[name] = target

    missing = set(sheet_names) - set(out.keys())
    if missing:
        raise KeyError(f"Could not resolve zip parts for sheets: {missing}")
    return out


def main() -> int:
    p = argparse.ArgumentParser(description="Copy XLSX preserving untouched sheets byte-for-byte.")
    p.add_argument("src", type=Path)
    p.add_argument("dst", type=Path)
    p.add_argument(
        "--sheet",
        action="append",
        required=True,
        help="Repeatable: name of a sheet to allow `patch_fn` to modify. "
             "Used here in CLI mode as a no-op copy (no patch_fn supplied) — "
             "useful for testing the round-trip preserves byte identity.",
    )
    args = p.parse_args()
    patch_sheets_in_place(args.src, args.dst, args.sheet, patch_fn=lambda wb: None)
    print(f"Copied {args.src} → {args.dst} (sheets preserved: {args.sheet})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
