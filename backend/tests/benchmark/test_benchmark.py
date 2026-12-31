"""Pytest gate for the real scanner benchmark.

Runs the same harness as ``run_benchmark.py`` and asserts the documented
thresholds, so a regression in any engine fails the normal test suite too.
"""

from __future__ import annotations

import sys
from pathlib import Path

TEST_DIR = Path(__file__).resolve().parent
if str(TEST_DIR) not in sys.path:
    sys.path.insert(0, str(TEST_DIR))

from run_benchmark import GATE, load_cases, load_expected, run_benchmark  # noqa: E402


def test_benchmark_cases_are_complete():
    """Every case has an expectation entry and every kind is represented."""
    cases = load_cases()
    expected = load_expected()
    kinds = {case.kind for case in cases}
    assert kinds == {"spec", "sast", "deps"}
    assert len(cases) >= 10
    for case in cases:
        assert case.name in expected, f"missing expectation for {case.name}"


def test_benchmark_gate():
    """Overall and per-kind detection >= GATE with zero false positives."""
    summary = run_benchmark()
    overall = summary["overall"]
    assert overall["detection_rate"] >= GATE, (
        f"overall detection {overall['detection_rate']:.2%} < {GATE:.0%}: "
        f"{overall['found']}/{overall['expected']} expected findings found"
    )
    for kind, stats in summary["by_kind"].items():
        assert (
            stats["detection_rate"] >= GATE
        ), f"{kind} detection {stats['detection_rate']:.2%} < {GATE:.0%}"
        assert (
            stats["false_positives"] == 0
        ), f"{kind} has {stats['false_positives']} unexplained false positive(s)"


def test_dep_benchmark_matches_offline_baseline_with_mocked_osv(tmp_path):
    """The dependency case works with a mocked OSV client and no network."""
    from app.core.dep_scanner.scanner import run_dep_scan

    manifest = tmp_path / "requirements.txt"
    manifest.write_text("urllib3==2.0.5\n", encoding="utf-8")

    class _Response:
        def __init__(self, payload: dict, status_code: int = 200) -> None:
            self._payload = payload
            self.status_code = status_code

        def json(self) -> dict:
            return self._payload

        def raise_for_status(self) -> None:
            if self.status_code >= 400:
                raise RuntimeError("HTTP error")

    class _StubOsv:
        def __init__(self) -> None:
            self.calls = 0

        def post(self, url: str, json: dict | None = None, timeout: float = 10.0):
            self.calls += 1
            results = []
            for query in (json or {}).get("queries", []):
                if query.get("package", {}).get("name") == "urllib3":
                    results.append({"vulns": [{"id": "GHSA-stub-0001", "modified": "2026-01-01"}]})
                else:
                    results.append({})
            return _Response({"results": results})

        def get(self, url: str, timeout: float = 10.0, headers: dict | None = None):
            return _Response(
                {
                    "id": "GHSA-stub-0001",
                    "aliases": ["CVE-2099-0001"],
                    "summary": "Stubbed OSV advisory",
                    "database_specific": {"severity": "HIGH", "cwe_ids": ["CWE-200"]},
                    "affected": [
                        {
                            "package": {"name": "urllib3", "ecosystem": "PyPI"},
                            "ranges": [
                                {
                                    "type": "ECOSYSTEM",
                                    "events": [{"introduced": "0"}, {"fixed": "2.1.0"}],
                                }
                            ],
                        }
                    ],
                }
            )

    stub = _StubOsv()
    result = run_dep_scan(str(manifest), osv_client=stub, use_osv=True)
    cve_ids = {finding.cve_id for finding in result.findings}
    assert stub.calls >= 1
    assert "CVE-2099-0001" in cve_ids
    assert "CVE-2024-37891" in cve_ids
