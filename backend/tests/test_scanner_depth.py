"""Tests for the Phase 4 scanner-depth additions."""

from __future__ import annotations

from app.core.dep_scanner.scanner import DepFinding
from app.core.security_engine.parser import parse_openapi_spec
from app.core.security_engine.scanner import (
    CHECK_REGISTRY,
    run_owasp_scan,
)
from app.utils.cvss import compute_cvss_score


def _spec(paths: dict, **extra) -> dict:
    spec = {
        "openapi": "3.0.3",
        "info": {"title": "Depth", "version": "1.0.0"},
        "paths": paths,
    }
    spec.update(extra)
    return spec


def _names(findings: list[dict]) -> list[str]:
    return [str(f["vulnerability_name"]) for f in findings]


def _run(spec: dict) -> list[dict]:
    return run_owasp_scan(parse_openapi_spec(spec))


# ---------------------------------------------------------------------------
# Mass assignment (CWE-915)
# ---------------------------------------------------------------------------


def test_mass_assignment_rule_has_cwe_915_and_is_in_registry():
    entry = next(item for item in CHECK_REGISTRY if item["id"] == "SA-22")
    assert entry["cwe_id"] == "CWE-915"
    assert "Mass Assignment" in entry["name"]


def test_writable_privileged_property_is_flagged_as_mass_assignment():
    spec = _spec(
        {
            "/users": {
                "post": {
                    "requestBody": {
                        "content": {
                            "application/json": {
                                "schema": {
                                    "type": "object",
                                    "properties": {
                                        "name": {"type": "string", "maxLength": 50},
                                        "role": {"type": "string"},
                                        "is_admin": {"type": "boolean"},
                                    },
                                }
                            }
                        }
                    },
                    "responses": {"201": {"description": "ok"}},
                }
            }
        }
    )
    findings = _run(spec)
    mass = [f for f in findings if f["cwe_id"] == "CWE-915"]
    names = _names(mass)
    assert any("exposed sensitive property: 'role'" in name.lower() for name in names)
    assert any("exposed sensitive property: 'is_admin'" in name.lower() for name in names)
    # The older generic API3 check must not duplicate the same property.
    api3 = [f for f in findings if f["owasp_category"] == "API3" and f["cwe_id"] != "CWE-915"]
    assert not any("'role'" in str(f["vulnerability_name"]).lower() for f in api3)


def test_readonly_privileged_property_is_not_flagged():
    spec = _spec(
        {
            "/users": {
                "post": {
                    "requestBody": {
                        "content": {
                            "application/json": {
                                "schema": {
                                    "type": "object",
                                    "properties": {
                                        "role": {"type": "string", "readOnly": True},
                                    },
                                }
                            }
                        }
                    },
                    "responses": {"201": {"description": "ok"}},
                }
            }
        }
    )
    findings = _run(spec)
    assert not any(f["cwe_id"] == "CWE-915" for f in findings)


def test_mass_assignment_only_checks_write_methods():
    spec = _spec(
        {
            "/users": {
                "get": {
                    "parameters": [{"name": "role", "in": "query", "schema": {"type": "string"}}],
                    "responses": {"200": {"description": "ok"}},
                }
            }
        }
    )
    assert not any(f["cwe_id"] == "CWE-915" for f in _run(spec))


# ---------------------------------------------------------------------------
# Rate-limit analysis
# ---------------------------------------------------------------------------


def test_state_changing_endpoint_without_429_is_flagged():
    spec = _spec(
        {
            "/items": {
                "post": {
                    "requestBody": {
                        "content": {
                            "application/json": {
                                "schema": {
                                    "type": "object",
                                    "properties": {"name": {"type": "string", "maxLength": 20}},
                                }
                            }
                        }
                    },
                    "responses": {"201": {"description": "ok"}},
                }
            }
        }
    )
    names = _names(_run(spec))
    assert any("state-changing endpoint missing rate limiting" in n.lower() for n in names)


def test_state_changing_endpoint_with_429_passes():
    spec = _spec(
        {
            "/items": {
                "post": {
                    "requestBody": {
                        "content": {
                            "application/json": {
                                "schema": {
                                    "type": "object",
                                    "properties": {"name": {"type": "string", "maxLength": 20}},
                                }
                            }
                        }
                    },
                    "responses": {
                        "201": {"description": "ok"},
                        "429": {"description": "too many requests"},
                    },
                }
            }
        }
    )
    names = _names(_run(spec))
    assert not any("state-changing endpoint missing rate limiting" in n.lower() for n in names)


def test_auth_endpoint_is_left_to_the_auth_rate_limit_check():
    spec = _spec(
        {
            "/login": {
                "post": {
                    "requestBody": {
                        "content": {
                            "application/json": {
                                "schema": {
                                    "type": "object",
                                    "properties": {"username": {"type": "string", "maxLength": 20}},
                                }
                            }
                        }
                    },
                    "responses": {"200": {"description": "ok"}},
                }
            }
        }
    )
    names = _names(_run(spec))
    assert any("authentication endpoint missing rate limiting" in n.lower() for n in names)
    assert not any("state-changing endpoint missing rate limiting" in n.lower() for n in names)


def test_get_endpoint_is_not_flagged_by_rate_limit_rule():
    spec = _spec(
        {
            "/items": {
                "get": {
                    "parameters": [{"name": "limit", "in": "query", "schema": {"type": "integer"}}],
                    "responses": {"200": {"description": "ok"}},
                }
            }
        }
    )
    names = _names(_run(spec))
    assert not any("state-changing endpoint missing rate limiting" in n.lower() for n in names)


# ---------------------------------------------------------------------------
# Deeper auth checks
# ---------------------------------------------------------------------------


def test_operation_security_empty_list_overrides_global_security():
    spec = _spec(
        {
            "/public": {
                "get": {
                    "security": [],
                    "responses": {"200": {"description": "ok"}},
                }
            }
        },
        security=[{"bearerAuth": []}],
        components={
            "securitySchemes": {
                "bearerAuth": {"type": "http", "scheme": "bearer"},
            }
        },
    )
    names = _names(_run(spec))
    assert any("endpoint explicitly disables required authentication" in n.lower() for n in names)


def test_undefined_security_scheme_reference_is_flagged():
    spec = _spec(
        {
            "/items": {
                "get": {
                    "security": [{"missingAuth": []}],
                    "responses": {"200": {"description": "ok"}},
                }
            }
        }
    )
    names = _names(_run(spec))
    assert any("security requirement references undefined scheme" in n.lower() for n in names)


def test_broad_oauth_scope_is_flagged():
    spec = _spec(
        {
            "/items": {
                "get": {
                    "responses": {"200": {"description": "ok"}},
                }
            }
        },
        security=[{"oauth": ["admin"]}],
        components={
            "securitySchemes": {
                "oauth": {
                    "type": "oauth2",
                    "flows": {
                        "clientCredentials": {
                            "tokenUrl": "https://auth.example.com/token",
                            "scopes": {"read:items": "Read items", "admin": "Full admin"},
                        }
                    },
                }
            }
        },
    )
    findings = _run(spec)
    names = _names(findings)
    assert any("overly broad oauth scope: 'admin'" in n.lower() for n in names)
    assert not any("read:items" in n.lower() for n in names)


# ---------------------------------------------------------------------------
# Dependency upgrade guidance
# ---------------------------------------------------------------------------


def test_dep_finding_exposes_upgrade_recommendation():
    finding = DepFinding(
        package="requests",
        installed_version="2.28.0",
        severity="High",
        cvss_score=7.5,
        cve_id="CVE-2023-32681",
        cwe_id="CWE-200",
        description="desc",
        fixed_in="2.31.0",
        ecosystem="PyPI",
        file_path="requirements.txt",
    )
    data = finding.to_dict()
    assert data["upgrade_to"] == "2.31.0"
    assert data["upgrade_recommendation"] == "Upgrade requests 2.28.0 -> 2.31.0"


def test_dep_finding_without_fixed_version_still_has_guidance():
    finding = DepFinding(
        package="demo",
        installed_version="1.0.0",
        severity="Medium",
        cvss_score=5.0,
        cve_id="CVE-2099-0001",
        cwe_id="",
        description="desc",
        fixed_in="",
        ecosystem="PyPI",
        file_path="requirements.txt",
    )
    assert finding.to_dict()["upgrade_recommendation"] == ("Upgrade demo 1.0.0 to a fixed release")


# ---------------------------------------------------------------------------
# CVSS / severity consistency
# ---------------------------------------------------------------------------


def test_cvss_score_stays_inside_severity_band():
    bands = {
        "Critical": (9.0, 10.0),
        "High": (7.0, 8.9),
        "Medium": (4.0, 6.9),
        "Low": (0.1, 3.9),
    }
    for severity, (low, high) in bands.items():
        for category in ("API1", "API4", "API8", "API10"):
            for confidence in (40, 70, 100):
                score, vector = compute_cvss_score(
                    severity=severity,
                    owasp_category=category,
                    confidence=confidence,
                    has_exploit=True,
                )
                assert low <= score <= high, (severity, category, confidence, score)
                assert vector.startswith("CVSS:3.1/")


def test_info_severity_scores_zero():
    score, _ = compute_cvss_score(severity="Info", owasp_category="API8", confidence=90)
    assert score == 0.0
