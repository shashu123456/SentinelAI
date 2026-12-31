"""Tests for the Python AST taint-lite SAST analysis."""

from __future__ import annotations

import os
import tempfile

from app.core.sast_engine.python_taint import (
    TAINT_RULES,
    TAINT_RULES_BY_ID,
    dedupe_taint_findings,
    scan_python_taint,
)
from app.core.sast_engine.scanner import SASTFinding, run_sast_scan

SAMPLES = os.path.join(os.path.dirname(__file__), "..", "..", "samples")
REPO_SAMPLES = os.path.abspath(SAMPLES)


def _write(code: str, suffix: str = ".py") -> str:
    fd, path = tempfile.mkstemp(suffix=suffix)
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        handle.write(code)
    return path


def _rule_ids(code: str) -> list[str]:
    path = _write(code)
    try:
        return [finding.rule_id for finding in scan_python_taint(path)]
    finally:
        os.unlink(path)


def test_taint_rules_are_well_formed():
    assert len(TAINT_RULES) == 6
    ids = [rule.rule_id for rule in TAINT_RULES]
    assert len(ids) == len(set(ids))
    for rule in TAINT_RULES:
        assert rule.cwe_id.startswith("CWE-")
        assert rule.severity in {"Critical", "High", "Medium", "Low", "Info"}
        assert rule.description
        assert rule.remediation
        assert 0 < rule.confidence <= 1
        assert TAINT_RULES_BY_ID[rule.rule_id] is rule


def test_command_injection_source_to_sink():
    code = (
        "import subprocess\n"
        "def handler(request):\n"
        "    cmd = request.args.get('cmd')\n"
        "    return subprocess.run(cmd, shell=True)\n"
    )
    assert _rule_ids(code) == ["TAINT-PY-001"]


def test_sql_injection_fstring_and_format():
    code = (
        "def handler(request, conn):\n"
        "    name = request.args.get('name')\n"
        "    conn.execute(f'SELECT * FROM t WHERE n = {name}')\n"
        "    query = 'SELECT * FROM t WHERE n = %s' % name\n"
        "    return conn.execute(query)\n"
    )
    assert _rule_ids(code) == ["TAINT-PY-002", "TAINT-PY-002"]


def test_ssrf_path_eval_and_template_sinks():
    code = (
        "import requests\n"
        "def handler(request):\n"
        "    u = request.args.get('u')\n"
        "    requests.get(u)\n"
        "    p = request.args.get('p')\n"
        "    open(p)\n"
        "    e = request.args.get('e')\n"
        "    eval(e)\n"
        "    t = request.args.get('t')\n"
        "    render_template_string(t)\n"
    )
    assert sorted(_rule_ids(code)) == [
        "TAINT-PY-003",
        "TAINT-PY-004",
        "TAINT-PY-005",
        "TAINT-PY-006",
    ]


def test_sources_input_argv_env_and_json_body():
    code = (
        "import os\n"
        "import sys\n"
        "import requests\n"
        "def handler(request):\n"
        "    a = input()\n"
        "    b = sys.argv[1]\n"
        "    c = os.environ['TARGET']\n"
        "    d = request.json()\n"
        "    requests.get(a)\n"
        "    requests.get(b)\n"
        "    requests.get(c)\n"
        "    requests.get(d)\n"
    )
    assert _rule_ids(code) == ["TAINT-PY-003"] * 4


def test_all_too_simple_assignments_propagate_taint():
    code = (
        "import requests\n"
        "def handler(request):\n"
        "    raw = request.args.get('url')\n"
        "    base = 'https://' + raw\n"
        "    target = base\n"
        "    return requests.get(target)\n"
    )
    findings_path = _write(code)
    try:
        findings = scan_python_taint(findings_path)
    finally:
        os.unlink(findings_path)
    assert len(findings) == 1
    assert findings[0].rule_id == "TAINT-PY-003"
    assert "request.args.get" in findings[0].description
    assert "requests.get()" in findings[0].description
    assert findings[0].line_number == 6
    assert "ast" in findings[0].tags


def test_sanitizers_suppress_findings():
    code = (
        "import shlex\n"
        "import subprocess\n"
        "import requests\n"
        "import sqlite3\n"
        "ALLOWED = {'home': 'https://example.com'}\n"
        "def handler(request):\n"
        "    n = int(request.args.get('n'))\n"
        "    subprocess.run(f'echo {n}', shell=True)\n"
        "    safe_cmd = shlex.quote(request.args.get('name'))\n"
        "    subprocess.run(f'echo {safe_cmd}', shell=True)\n"
        "    conn = sqlite3.connect('db')\n"
        "    name = request.args.get('name')\n"
        "    conn.execute('SELECT * FROM t WHERE n = ?', (name,))\n"
        "    key = request.args.get('key')\n"
        "    chosen = ALLOWED[key]\n"
        "    requests.get(chosen)\n"
    )
    assert _rule_ids(code) == []


def test_parameterized_sql_is_not_flagged():
    code = (
        "def handler(request, conn):\n"
        "    name = request.args.get('name')\n"
        "    return conn.execute('SELECT * FROM t WHERE name = ?', (name,))\n"
    )
    assert _rule_ids(code) == []


def test_constant_template_is_not_flagged():
    code = "def handler():\n" "    return render_template_string('<p>Hello</p>')\n"
    assert _rule_ids(code) == []


def test_unsafe_flow_in_safe_named_function_is_branch_tolerant():
    code = (
        "import requests\n"
        "def handler(request):\n"
        "    if request.args.get('go'):\n"
        "        target = request.args.get('url')\n"
        "    else:\n"
        "        target = 'https://example.com'\n"
        "    return requests.get(target)\n"
    )
    assert _rule_ids(code) == ["TAINT-PY-003"]


def test_non_python_file_returns_nothing():
    path = _write("eval(input())\n", suffix=".txt")
    try:
        assert scan_python_taint(path) == []
    finally:
        os.unlink(path)


def test_syntax_error_returns_nothing():
    assert _rule_ids("def broken(:\n") == []


def test_dedupe_prefers_taint_finding_on_same_line_and_cwe():
    taint = [
        SASTFinding(
            rule_id="TAINT-PY-003",
            rule_name="Tainted SSRF",
            severity="High",
            cwe_id="CWE-918",
            owasp_category="API7",
            language="python",
            file_path="app.py",
            line_number=10,
            line_content="requests.get(target)",
            description="taint",
            remediation="fix",
            confidence=0.9,
            tags=["ast", "taint"],
        )
    ]
    regex = [
        SASTFinding(
            rule_id="SAST-PY-081",
            rule_name="SSRF",
            severity="High",
            cwe_id="CWE-918",
            owasp_category="API7",
            language="python",
            file_path="app.py",
            line_number=10,
            line_content="requests.get(target)",
            description="regex",
            remediation="fix",
            confidence=0.7,
            tags=[],
        ),
        SASTFinding(
            rule_id="SAST-PY-070",
            rule_name="HTTP URL",
            severity="Medium",
            cwe_id="CWE-319",
            owasp_category="API8",
            language="python",
            file_path="app.py",
            line_number=10,
            line_content="requests.get(target)",
            description="regex",
            remediation="fix",
            confidence=0.7,
            tags=[],
        ),
    ]
    merged = dedupe_taint_findings(regex, taint)
    ids = [finding.rule_id for finding in merged]
    assert "TAINT-PY-003" in ids
    assert "SAST-PY-081" not in ids
    assert "SAST-PY-070" in ids


def test_benchmark_fixtures_taint_and_safe():
    with open(os.path.join(REPO_SAMPLES, "taint_vulnerable.py"), encoding="utf-8") as handle:
        vulnerable = handle.read()
    with open(os.path.join(REPO_SAMPLES, "taint_safe.py"), encoding="utf-8") as handle:
        safe = handle.read()
    vulnerable_path = _write(vulnerable)
    safe_path = _write(safe)
    try:
        vulnerable_ids = {f.rule_id for f in scan_python_taint(vulnerable_path)}
        safe_ids = [f.rule_id for f in scan_python_taint(safe_path)]
    finally:
        os.unlink(vulnerable_path)
        os.unlink(safe_path)
    assert vulnerable_ids == {
        "TAINT-PY-001",
        "TAINT-PY-002",
        "TAINT-PY-003",
        "TAINT-PY-004",
        "TAINT-PY-005",
    }
    assert safe_ids == []


def test_run_sast_scan_integrates_taint_analysis():
    directory = tempfile.mkdtemp(prefix="taint_scan_")
    try:
        with open(os.path.join(directory, "handler.py"), "w", encoding="utf-8") as handle:
            handle.write(
                "import requests\n"
                "def handler(request):\n"
                "    target = request.args.get('url')\n"
                "    return requests.get(target)\n"
            )
        result = run_sast_scan(directory)
        ids = [finding.rule_id for finding in result.findings]
        assert "TAINT-PY-003" in ids
        # The duplicate regex SSRF hit on the same line is removed.
        assert "SAST-PY-081" not in ids
    finally:
        for name in os.listdir(directory):
            os.unlink(os.path.join(directory, name))
        os.rmdir(directory)
