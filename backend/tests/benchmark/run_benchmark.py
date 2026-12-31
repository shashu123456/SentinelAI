"""Benchmark harness for the three SentinelAI scanners.

Runs the real engines (no subprocess, no network) over committed fixtures and
compares the findings with ``expected_findings.json``:

* spec cases  -> ``parse_openapi_spec`` + ``run_owasp_scan`` (8 OpenAPI specs)
* SAST case   -> ``run_sast_scan`` over a vulnerable + a safe Python file
* deps case   -> ``run_dep_scan(..., use_osv=False)`` (offline curated database)

Each expected entry is a lowercase substring of the finding identity
(``vulnerability_name`` for spec, ``file:rule_id`` for SAST, ``cve_id`` for
deps). A finding that matches no expected entry is a false positive.

Asserts overall detection >= 0.90 and per-scanner-class detection >= 0.90 with
zero unexplained false positives.
"""

from __future__ import annotations

import json
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent
BACKEND_ROOT = HERE.parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.core.dep_scanner.scanner import run_dep_scan  # noqa: E402
from app.core.sast_engine.scanner import run_sast_scan  # noqa: E402
from app.core.security_engine.parser import parse_openapi_spec  # noqa: E402
from app.core.security_engine.scanner import run_owasp_scan  # noqa: E402

EXPECTED_PATH = HERE / "expected_findings.json"
GATE = 0.90

SPEC_CASES = (
    "clean.json",
    "auth-gaps.json",
    "bola-bfla.json",
    "mass-assignment.json",
    "ssrf-redirect.json",
    "insecure-admin.json",
    "deprecated-versions.json",
    "resource-limits.json",
)
SAST_FIXTURE = HERE / "fixtures" / "sast"
TAINT_FIXTURE = HERE / "fixtures" / "taint"
DEPS_FIXTURE = HERE / "fixtures" / "requirements-vulnerable.txt"


@dataclass(frozen=True)
class Case:
    name: str
    kind: str
    target: Path
    collect: Callable[[Path], list[str]]


@dataclass(frozen=True)
class CaseResult:
    name: str
    kind: str
    expected: int
    found: int
    false_positives: int
    elapsed_s: float

    @property
    def detection_rate(self) -> float:
        return self.found / self.expected if self.expected else 1.0


def load_expected() -> dict[str, list[str]]:
    with open(EXPECTED_PATH, encoding="utf-8") as handle:
        return dict(json.load(handle))


def spec_finding_keys(path: Path) -> list[str]:
    """Run the real spec engine and return one key per finding."""
    spec = json.loads(path.read_text(encoding="utf-8"))
    parsed = parse_openapi_spec(spec)
    return [str(f["vulnerability_name"]).lower() for f in run_owasp_scan(parsed)]


def sast_finding_keys(path: Path) -> list[str]:
    """Run the real SAST engine and return ``file:rule_id`` keys."""
    result = run_sast_scan(str(path))
    return [f"{Path(f.file_path).name}:{f.rule_id}" for f in result.findings]


def deps_finding_keys(path: Path) -> list[str]:
    """Run the real dependency engine offline and return CVE keys."""
    result = run_dep_scan(str(path), use_osv=False)
    return [str(f.cve_id) for f in result.findings]


def load_cases() -> list[Case]:
    cases = [Case(f"spec/{name}", "spec", HERE / name, spec_finding_keys) for name in SPEC_CASES]
    cases.append(Case("sast", "sast", SAST_FIXTURE, sast_finding_keys))
    cases.append(Case("sast-taint", "sast", TAINT_FIXTURE, sast_finding_keys))
    cases.append(Case("deps", "deps", DEPS_FIXTURE, deps_finding_keys))
    return cases


def run_case(case: Case, expected_entries: list[str]) -> CaseResult:
    start = time.perf_counter()
    keys = case.collect(case.target)
    elapsed = round(time.perf_counter() - start, 4)

    normalized = [entry.lower() for entry in expected_entries]
    lowered_keys = [key.lower() for key in keys]
    matched = [entry for entry in normalized if any(entry in key for key in lowered_keys)]
    unexpected = [key for key in lowered_keys if not any(entry in key for entry in normalized)]
    return CaseResult(
        name=case.name,
        kind=case.kind,
        expected=len(normalized),
        found=len(matched),
        false_positives=len(unexpected),
        elapsed_s=elapsed,
    )


def run_benchmark() -> dict:
    """Run every case and return rows plus overall and per-kind summaries."""
    expected = load_expected()
    rows = [run_case(case, expected.get(case.name, [])) for case in load_cases()]

    by_kind: dict[str, dict[str, float | int]] = {}
    for kind in ("spec", "sast", "deps"):
        kind_rows = [r for r in rows if r.kind == kind]
        exp = sum(r.expected for r in kind_rows)
        got = sum(r.found for r in kind_rows)
        fps = sum(r.false_positives for r in kind_rows)
        by_kind[kind] = {
            "expected": exp,
            "found": got,
            "false_positives": fps,
            "detection_rate": got / exp if exp else 1.0,
        }

    total_expected = sum(r.expected for r in rows)
    total_found = sum(r.found for r in rows)
    total_fp = sum(r.false_positives for r in rows)
    return {
        "rows": rows,
        "by_kind": by_kind,
        "overall": {
            "expected": total_expected,
            "found": total_found,
            "false_positives": total_fp,
            "detection_rate": total_found / total_expected if total_expected else 1.0,
        },
    }


def _print_report(summary: dict) -> None:
    header = (
        f"{'Case':<30} {'Kind':<5} {'Expected':>9} {'Found':>6} {'Rate':>6} {'FP':>4} "
        f"{'Elapsed':>9}"
    )
    print(header)
    print("-" * len(header))
    for row in summary["rows"]:
        print(
            f"{row.name:<30} {row.kind:<5} {row.expected:>9} {row.found:>6} "
            f"{row.detection_rate:>6.2f} {row.false_positives:>4} {row.elapsed_s:>9}"
        )
    print("-" * len(header))
    for kind, stats in summary["by_kind"].items():
        print(
            f"{('BY KIND: ' + kind):<30} {kind:<5} {stats['expected']:>9} "
            f"{stats['found']:>6} {stats['detection_rate']:>6.2f} "
            f"{stats['false_positives']:>4}"
        )
    overall = summary["overall"]
    print("-" * len(header))
    print(
        f"{'OVERALL':<30} {'-':<5} {overall['expected']:>9} {overall['found']:>6} "
        f"{overall['detection_rate']:>6.2f} {overall['false_positives']:>4}"
    )
    print()


def main() -> int:
    summary = run_benchmark()
    _print_report(summary)

    failures = []
    if summary["overall"]["detection_rate"] < GATE:
        failures.append(
            f"overall detection {summary['overall']['detection_rate']:.2%} < {GATE:.0%}"
        )
    for kind, stats in summary["by_kind"].items():
        if stats["detection_rate"] < GATE:
            failures.append(f"{kind} detection {stats['detection_rate']:.2%} < {GATE:.0%}")
    if summary["overall"]["false_positives"] != 0:
        failures.append(f"{summary['overall']['false_positives']} unexplained false positive(s)")

    if failures:
        print("FAIL: " + "; ".join(failures))
        return 1

    print(
        f"PASS: overall detection {summary['overall']['detection_rate']:.2%} >= {GATE:.0%}, "
        f"per-class >= {GATE:.0%}, 0 false positives"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
