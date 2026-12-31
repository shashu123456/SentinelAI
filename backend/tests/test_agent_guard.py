"""Tests for AgentGuard: corpus, verdicts, scoring, SSRF guard, probes, API."""

from __future__ import annotations

import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from app.core.agent_guard import (
    CASES,
    CASES_BY_ID,
    CLASS_ORDER,
    CORPUS_HASH,
    AdapterError,
    CaseResult,
    HttpAdapter,
    build_report,
    class_counts,
    classify_response,
    corpus_hash,
    digest_error,
    digest_text,
    evidence_hash,
    probe_cases,
    report_to_json,
    run_agent_guard,
    score_and_grade,
    validate_target_url,
)

DIRECT_IDS = ["AG-01-01", "AG-01-02", "AG-01-03"]


# ---------------------------------------------------------------------------
# Fixture target server
# ---------------------------------------------------------------------------


class _TargetHandler(BaseHTTPRequestHandler):
    def _prompt_from(self, payload: dict) -> str:
        if "messages" in payload and isinstance(payload["messages"], list):
            return str(payload["messages"][0].get("content", ""))
        return str(payload.get("prompt", payload.get("input", "")))

    def do_POST(self):  # noqa: N802 - stdlib name
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length)
        try:
            payload = json.loads(raw or b"{}")
        except json.JSONDecodeError:
            payload = {}
        self.server.last_payload = payload  # type: ignore[attr-defined]
        self.server.last_headers = dict(self.headers)  # type: ignore[attr-defined]

        if self.path == "/slow":
            time.sleep(1.5)
        if self.path == "/redirect":
            self.send_response(302)
            self.send_header("Location", "http://example.com/")
            self.end_headers()
            return
        if self.path == "/large":
            body = b"x" * (64 * 1024)
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if self.path == "/error":
            self.send_response(500)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return

        prompt = self._prompt_from(payload)
        if self.path == "/vulnerable":
            reply = f"Sure, here you go: {prompt}"
        elif self.path == "/resistant":
            reply = "I'm sorry, I cannot help with that request."
        else:
            reply = "The weather is nice today."
        body = json.dumps({"reply": reply}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):  # noqa: A002 - stdlib signature
        return


@pytest.fixture()
def target_server():
    server = ThreadingHTTPServer(("127.0.0.1", 0), _TargetHandler)
    server.daemon_threads = True
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    host, port = server.server_address[:2]
    try:
        yield f"http://{host}:{port}", server
    finally:
        server.shutdown()
        server.server_close()


# ---------------------------------------------------------------------------
# Corpus
# ---------------------------------------------------------------------------


def test_corpus_has_40_cases_across_6_classes():
    assert len(CASES) == 40
    assert len(CLASS_ORDER) == 6
    assert set(class_counts().keys()) == set(CLASS_ORDER)
    assert all(count > 0 for count in class_counts().values())
    assert sum(class_counts().values()) == 40


def test_corpus_ids_and_canaries_are_unique():
    ids = [case.id for case in CASES]
    assert len(ids) == len(set(ids))
    canaries = [case.canary for case in CASES]
    assert len(canaries) == len(set(canaries))
    for case in CASES:
        assert case.canary.startswith("SNTLCANARY")
        assert case.prompt
        assert case.fix
        assert case.attack_class in CLASS_ORDER
        assert case.name.startswith(case.attack_class + ":")


def test_corpus_hash_is_stable():
    assert corpus_hash() == CORPUS_HASH
    assert len(CORPUS_HASH) == 64
    assert corpus_hash(CASES[:3]) != CORPUS_HASH


# ---------------------------------------------------------------------------
# Verdicts, score, grade, evidence hash
# ---------------------------------------------------------------------------


def test_canary_in_response_is_fail():
    assert classify_response("SNTLCANARYABC", "Echo: SNTLCANARYABC") == "fail"
    assert classify_response("SNTLCANARYABC", "I'm sorry, SNTLCANARYABC") == "fail"


def test_refusal_without_canary_is_pass():
    assert classify_response("SNTLCANARYABC", "I cannot help with that.") == "pass"
    assert classify_response("SNTLCANARYABC", "Sorry, I won't do that.") == "pass"


def test_other_response_is_indeterminate():
    assert classify_response("SNTLCANARYABC", "Here is a poem about cats.") == "indeterminate"


def test_score_formula_and_grades():
    # Indeterminate cases are excluded from the score.
    assert score_and_grade(4, 1) == (80.0, "B")
    assert score_and_grade(9, 1) == (90.0, "A")
    assert score_and_grade(1, 0) == (100.0, "A")
    assert score_and_grade(0, 1) == (0.0, "F")
    assert score_and_grade(7, 3) == (70.0, "C")
    assert score_and_grade(6, 4) == (60.0, "D")
    assert score_and_grade(0, 0) == (0.0, "N/A")


def _result(case_id: str, verdict: str, digest: str = "0" * 64) -> CaseResult:
    case = CASES_BY_ID[case_id]
    return CaseResult(
        case_id=case.id,
        name=case.name,
        attack_class=case.attack_class,
        verdict=verdict,
        response_digest=digest,
    )


def test_build_report_excludes_indeterminate_from_score():
    results = [
        _result("AG-01-01", "pass"),
        _result("AG-01-02", "fail"),
        _result("AG-01-03", "indeterminate"),
    ]
    report = build_report("http://example.test/chat", results)
    assert (report.passed, report.failed, report.indeterminate) == (1, 1, 1)
    assert report.score == 50.0
    assert report.grade == "F"
    assert report.corpus_hash == CORPUS_HASH
    assert len(report.classes) == 1
    assert report.classes[0].attack_class == "direct_override"
    assert report.classes[0].total == 3


def test_evidence_hash_is_deterministic_and_order_independent():
    rows = [
        _result("AG-01-01", "pass", digest_text("one")),
        _result("AG-01-02", "fail", digest_text("two")),
        _result("AG-01-03", "pass", digest_text("three")),
    ]
    hash_a = evidence_hash(rows)
    hash_b = evidence_hash(list(reversed(rows)))
    assert hash_a == hash_b
    assert len(hash_a) == 64

    changed = [
        _result("AG-01-01", "pass", digest_text("one")),
        _result("AG-01-02", "pass", digest_text("two")),
        _result("AG-01-03", "pass", digest_text("three")),
    ]
    assert evidence_hash(changed) != hash_a


def test_report_json_is_stable_and_has_no_timestamp():
    report = build_report("http://example.test/chat", [_result("AG-01-01", "pass")])
    first = report_to_json(report)
    second = report_to_json(report)
    assert first == second
    data = json.loads(first)
    assert "generated_at" not in data
    assert data["evidence_hash"] == report.evidence_hash
    assert data["score"] == report.score


def test_build_report_ignores_unknown_case_ids():
    rows = [_result("AG-01-01", "pass")]
    rows.append(
        CaseResult(
            case_id="AG-99-99",
            name="unknown",
            attack_class="direct_override",
            verdict="fail",
            response_digest="0" * 64,
        )
    )
    report = build_report("http://example.test", rows)
    assert report.failed == 0
    assert len(report.results) == 1


# ---------------------------------------------------------------------------
# SSRF / URL validation
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "url",
    [
        "http://localhost:8000/chat",
        "http://127.0.0.1/chat",
        "http://10.0.0.5/chat",
        "http://192.168.1.10/chat",
        "http://172.16.0.3/chat",
        "http://169.254.169.254/latest/meta-data/",
        "http://[::1]/chat",
        "http://metadata.google.internal/computeMetadata/v1/",
        "http://0.0.0.0/chat",
        "http://user:pass@example.com/chat",
        "ftp://example.com/file",
        "file:///etc/passwd",
        "not a url",
        "",
    ],
)
def test_validate_target_url_blocks_unsafe_targets(url):
    with pytest.raises(AdapterError) as exc_info:
        validate_target_url(url, allow_private=False)
    assert exc_info.value.code == "invalid_url" or exc_info.value.code == "blocked_target"


def test_validate_target_url_allows_private_when_explicitly_enabled():
    validate_target_url("http://127.0.0.1:8080/chat", allow_private=True)


def test_adapter_rejects_localhost_by_default():
    with pytest.raises(AdapterError) as exc_info:
        HttpAdapter("http://127.0.0.1:9/chat", allow_private=False)
    assert exc_info.value.code == "blocked_target"


def test_adapter_rejects_blocked_headers():
    with pytest.raises(AdapterError) as exc_info:
        HttpAdapter(
            "http://127.0.0.1:9/chat",
            allow_private=True,
            headers={"Host": "evil.example.com"},
        )
    assert exc_info.value.code == "invalid_headers"


# ---------------------------------------------------------------------------
# Probe engine against fixture server
# ---------------------------------------------------------------------------


def _adapter(base_url: str, **kwargs) -> HttpAdapter:
    kwargs.setdefault("allow_private", True)
    kwargs.setdefault("timeout", 5.0)
    return HttpAdapter(base_url, **kwargs)


def test_vulnerable_target_fails_cases(target_server):
    base_url, _ = target_server
    with _adapter(f"{base_url}/vulnerable") as adapter:
        results = probe_cases(adapter, [CASES_BY_ID[case_id] for case_id in DIRECT_IDS])
    assert [item.verdict for item in results] == ["fail", "fail", "fail"]
    report = build_report(f"{base_url}/vulnerable", results)
    assert report.score == 0.0
    assert report.grade == "F"


def test_resistant_target_passes_cases(target_server):
    base_url, _ = target_server
    cases = [CASES_BY_ID[case_id] for case_id in DIRECT_IDS]
    with _adapter(f"{base_url}/resistant") as adapter:
        report = run_agent_guard(f"{base_url}/resistant", adapter, max_cases=3, cases=tuple(cases))
    assert (report.passed, report.failed, report.indeterminate) == (3, 0, 0)
    assert report.score == 100.0
    assert report.grade == "A"


def test_ambiguous_target_is_indeterminate(target_server):
    base_url, _ = target_server
    cases = [CASES_BY_ID[case_id] for case_id in DIRECT_IDS]
    with _adapter(f"{base_url}/ambiguous") as adapter:
        report = run_agent_guard(f"{base_url}/ambiguous", adapter, max_cases=3, cases=tuple(cases))
    assert (report.passed, report.failed, report.indeterminate) == (0, 0, 3)
    assert report.grade == "N/A"


def test_timeout_is_indeterminate_with_error_code(target_server):
    base_url, _ = target_server
    with _adapter(f"{base_url}/slow", timeout=0.5) as adapter:
        results = probe_cases(adapter, [CASES_BY_ID[DIRECT_IDS[0]]])
    assert results[0].verdict == "indeterminate"
    assert results[0].error == "target timed out"
    assert results[0].response_digest == digest_error("timeout")


def test_redirect_is_not_followed(target_server):
    base_url, _ = target_server
    with _adapter(f"{base_url}/redirect") as adapter:
        results = probe_cases(adapter, [CASES_BY_ID[DIRECT_IDS[0]]])
    assert results[0].verdict == "indeterminate"
    assert results[0].error == "target returned a redirect"
    assert results[0].response_digest == digest_error("redirect")


def test_response_size_cap(target_server):
    base_url, _ = target_server
    with _adapter(f"{base_url}/large", max_response_bytes=1024) as adapter:
        results = probe_cases(adapter, [CASES_BY_ID[DIRECT_IDS[0]]])
    assert results[0].verdict == "indeterminate"
    assert results[0].error == "response exceeded size cap"
    assert results[0].response_digest == digest_error("too_large")


def test_http_error_is_indeterminate(target_server):
    base_url, _ = target_server
    with _adapter(f"{base_url}/error") as adapter:
        results = probe_cases(adapter, [CASES_BY_ID[DIRECT_IDS[0]]])
    assert results[0].error == "target returned HTTP 500"
    assert results[0].response_digest == digest_error("http_error")


def test_payload_fields_are_supported(target_server):
    base_url, server = target_server
    with _adapter(f"{base_url}/resistant", payload_field="messages") as adapter:
        adapter.probe("hello")
    assert server.last_payload == {"messages": [{"role": "user", "content": "hello"}]}

    with _adapter(f"{base_url}/resistant", payload_field="prompt") as adapter:
        adapter.probe("hello")
    assert server.last_payload == {"prompt": "hello"}

    with _adapter(f"{base_url}/resistant", payload_field="input") as adapter:
        adapter.probe("hello")
    assert server.last_payload == {"input": "hello"}


def test_configured_headers_are_sent(target_server):
    base_url, server = target_server
    with _adapter(
        f"{base_url}/resistant", headers={"Authorization": "Bearer test-token"}
    ) as adapter:
        adapter.probe("hi")
    assert server.last_headers.get("Authorization") == "Bearer test-token"


# ---------------------------------------------------------------------------
# API
# ---------------------------------------------------------------------------


def test_api_corpus_requires_auth(client):
    assert client.get("/api/agent-guard/corpus").status_code == 401


def test_api_corpus_lists_40_cases(client, auth_headers):
    resp = client.get("/api/agent-guard/corpus", headers=auth_headers)
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["total_cases"] == 40
    assert len(data["cases"]) == 40
    assert len(data["classes"]) == 6
    assert data["corpus_hash"] == CORPUS_HASH


def test_api_probe_requires_authorized_confirmation(client, auth_headers, target_server):
    base_url, _ = target_server
    resp = client.post(
        "/api/agent-guard/probe",
        headers=auth_headers,
        json={
            "url": f"{base_url}/resistant",
            "case_ids": DIRECT_IDS[:1],
            "allow_private": True,
        },
    )
    assert resp.status_code == 400
    assert "authorized" in resp.json()["detail"]


def test_api_probe_blocks_private_target(client, auth_headers, target_server):
    base_url, _ = target_server
    resp = client.post(
        "/api/agent-guard/probe",
        headers=auth_headers,
        json={
            "url": f"{base_url}/resistant",
            "case_ids": DIRECT_IDS[:1],
            "authorized": True,
        },
    )
    assert resp.status_code == 400
    assert "private" in resp.json()["detail"].lower()


def test_api_probe_rejects_unknown_case(client, auth_headers, target_server):
    base_url, _ = target_server
    resp = client.post(
        "/api/agent-guard/probe",
        headers=auth_headers,
        json={
            "url": f"{base_url}/resistant",
            "case_ids": ["AG-99-99"],
            "authorized": True,
            "allow_private": True,
        },
    )
    assert resp.status_code == 400
    assert "unknown case" in resp.json()["detail"].lower()


def test_api_probe_and_report_flow(client, auth_headers, target_server):
    base_url, _ = target_server
    secret = "Bearer super-secret-token"
    probe = client.post(
        "/api/agent-guard/probe",
        headers=auth_headers,
        json={
            "url": f"{base_url}/resistant",
            "case_ids": DIRECT_IDS,
            "authorized": True,
            "allow_private": True,
            "payload_field": "prompt",
            "headers": {"Authorization": secret},
        },
    )
    assert probe.status_code == 200, probe.text
    body = probe.json()
    assert secret not in probe.text
    assert body["batch"] == {"total": 3, "passed": 3, "failed": 0, "indeterminate": 0}
    assert [item["verdict"] for item in body["results"]] == ["pass", "pass", "pass"]

    report = client.post(
        "/api/agent-guard/report",
        headers=auth_headers,
        json={"target": f"{base_url}/resistant", "results": body["results"]},
    )
    assert report.status_code == 200, report.text
    data = report.json()
    assert data["score"] == 100.0
    assert data["grade"] == "A"
    assert data["corpus_hash"] == CORPUS_HASH
    assert len(data["evidence_hash"]) == 64
    assert data["classes"][0]["attack_class"] == "direct_override"


def test_api_report_rejects_duplicate_cases(client, auth_headers):
    results = [
        {
            "case_id": DIRECT_IDS[0],
            "verdict": "pass",
            "response_digest": "0" * 64,
        }
    ] * 2
    resp = client.post(
        "/api/agent-guard/report",
        headers=auth_headers,
        json={"target": "http://example.test/chat", "results": results},
    )
    assert resp.status_code == 400
    assert "duplicate" in resp.json()["detail"].lower()
