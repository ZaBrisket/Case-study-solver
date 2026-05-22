#!/usr/bin/env python3
"""Regression test runner for case-study-orchestrator.

Invokes the orchestrator against each fixture and validates the produced
deliverables against tests/expected/<case>/expected.json. The orchestrator
writes outputs to <fixture>/_output/, which the harness reads from.

Exits non-zero on any failure. See tests/README.md for the full contract.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
FIXTURES = ROOT / "fixtures"
EXPECTED = ROOT / "expected"

CASES = [
    "vortex-doors-nashville",
    "republic-services-gfl",
    "edgewater-lbo",
    "summit-bus-services-lbo",
]


def load_expected(case: str) -> dict[str, Any]:
    path = EXPECTED / case / "expected.json"
    if not path.exists():
        raise SystemExit(f"missing expected contract: {path}")
    return json.loads(path.read_text())


def fixture_ready(case: str) -> bool:
    """Returns True iff the fixture has at least one input file beyond .gitkeep."""
    fdir = FIXTURES / case
    if not fdir.exists():
        return False
    return any(p.name != ".gitkeep" and p.is_file() for p in fdir.iterdir())


def invoke_orchestrator(case: str, fixture_dir: Path) -> Path:
    """Shell out to `claude` with the plugin loaded; return the deliverables dir.

    NOT IMPLEMENTED — drop your invocation strategy here. Two reasonable shapes:

    1. Headless: `claude -p "Solve this case study at <fixture_dir>"` with
       --plugin-dir pointed at this repo. Parse the final assistant message for
       output file paths.
    2. SDK-driven: import the Claude Agent SDK and run a programmatic session.
    """
    raise NotImplementedError(
        "Wire up orchestrator invocation. See tests/README.md for guidance."
    )


def validate(case: str, deliverables_dir: Path, contract: dict[str, Any]) -> list[str]:
    """Returns a list of failure messages. Empty list = pass."""
    from lib.assertions import check_xlsx, check_pptx  # local import to keep startup cheap

    failures: list[str] = []
    for art in contract.get("artifacts", []):
        kind = art["kind"]
        rel = art["path"]
        target = deliverables_dir / rel
        if not target.exists():
            failures.append(f"{case}: missing artifact {rel}")
            continue
        if kind == "xlsx":
            failures += check_xlsx(target, art.get("checks", {}))
        elif kind == "pptx":
            failures += check_pptx(target, art.get("checks", {}))
        else:
            failures.append(f"{case}: unknown artifact kind {kind!r}")
    return failures


def run_case(case: str, validate_only: bool) -> tuple[str, list[str]]:
    """Returns (status, failures). status in {"PASS", "FAIL", "SKIP"}."""
    fdir = FIXTURES / case
    if not fixture_ready(case):
        return "SKIP", [f"{case}: no fixture materials in {fdir}"]
    contract = load_expected(case)
    if validate_only:
        deliverables_dir = fdir / "_output"
        if not deliverables_dir.exists():
            return "FAIL", [f"{case}: --validate-only set but no _output/ dir under fixture"]
    else:
        deliverables_dir = invoke_orchestrator(case, fdir)
    failures = validate(case, deliverables_dir, contract)
    return ("FAIL" if failures else "PASS", failures)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--case", choices=CASES, help="Run a single case")
    parser.add_argument(
        "--validate-only",
        action="store_true",
        help="Skip orchestrator invocation; re-validate pre-existing outputs",
    )
    args = parser.parse_args()

    cases = [args.case] if args.case else CASES
    fail_count = skip_count = pass_count = 0
    for c in cases:
        status, messages = run_case(c, args.validate_only)
        if status == "PASS":
            pass_count += 1
            print(f"PASS {c}")
        elif status == "SKIP":
            skip_count += 1
            for m in messages:
                print(f"SKIP {m}")
        else:
            fail_count += 1
            for m in messages:
                print(f"FAIL {m}")

    print(f"\n{pass_count} passed, {fail_count} failed, {skip_count} skipped.")
    return 1 if fail_count else 0


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))
    sys.exit(main())
