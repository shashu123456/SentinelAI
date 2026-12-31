# SentinelAI

An OpenAPI, dependency, and source-file security scanner with deterministic rules. Upload one file — an API spec, a dependency manifest, or a source file — and get findings, a risk score, and a fix instruction for each.

[![CI](https://github.com/shashu123456/SentinelAI/actions/workflows/ci.yml/badge.svg)](https://github.com/shashu123456/SentinelAI/actions/workflows/ci.yml)
[![CodeQL](https://img.shields.io/badge/codeql-analysis-enabled-blue.svg)](https://github.com/shashu123456/SentinelAI/tree/main/docs)
[![Python](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/download/releases/3.11/)
[![License](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

## Preview

![SentinelAI landing page](docs/screenshots/landing.png)

A one-page recruiter walkthrough — live links, the 60-second demo path, screenshots,
architecture and the honest boundaries — is in
[docs/PROJECT-PREVIEW.md](docs/PROJECT-PREVIEW.md). The complete project reference,
including sample uploads, local setup and the three scanners, is in
[docs/PROJECT-DETAILS.md](docs/PROJECT-DETAILS.md).

## Try it

1. **Demo** — the landing page starts a read-only demo session with three seeded
   scans already in place
2. **Register** — or create your own account
3. **New scan** — one upload box: drop an OpenAPI spec, a dependency manifest, or
   source code / a project zip and the matching scanner runs
4. **Report** — view detected findings with severity, CWEs, and remediation hints

Live API: https://sentinelai-api.vercel.app  
Live Web: https://sentinelai-web.vercel.app

---

## Capabilities

| Check type | Input it reads | What actually runs |
|------------|----------------|--------------------|
| **OWASP API Security** | OpenAPI / Swagger spec (`.json`, `.yaml`, `.yml`) | 26 checks (SA-01–SA-26) over API1–API10, each mapped to a CWE. Includes a dedicated mass-assignment rule (CWE-915), spec-based rate-limit review, and auth depth checks (empty security override, undefined scheme, broad OAuth scope) |
| **SAST** | one source file, or a project `.zip` | 48 pattern rules: 23 Python, 14 JavaScript, 11 Java, plus 6 Python AST taint-lite rules (TAINT-PY-001–006) for source -> sink flows |
| **Dependency check** | manifest or lockfile (`requirements.txt`, `package.json`, `pom.xml`, lockfiles) | live **OSV.dev** advisories for PyPI, npm and Maven, merged with a small curated fallback table; findings include `upgrade_to` and an upgrade instruction |
| **AgentGuard** (optional probe) | agent endpoint URL + optional auth header | 40 fixed prompt-injection cases in 6 classes with a canary per case, deterministic verdicts, score/grade and evidence hash. Only for endpoints you are authorized to test |

Rule counts are the lengths of the registries in the codebase:
`ALL_RULES` is 48, `CHECK_REGISTRY` is 26, `TAINT_RULES` is 6, and the
AgentGuard corpus is 40 cases.

## What it does not do

- **No live-URL scanning by the three scanners.** They read an uploaded file and
  never send traffic to a host you name. The one outbound probe is **AgentGuard**:
  it sends test prompts only to an endpoint you confirm you are authorized to
  test, and it blocks private and local addresses by default.
- **No full-repository scanning.** Archive scans are capped at 200 source files /
  2 MB; beyond that the scan returns a partial report with scanned/skipped counts.
- **No automatic fixing.** A finding includes a fix *instruction*; nothing is
  patched for you.
- **No exploitation or fuzzing.** No proof-of-concept payloads, auth-bypass proofs
  or input mutation.
- **No hosted LLM.** The Copilot the UI uses is rule-based (`app/core/copilot/` has
  no HTTP client). Optional self-hosted Ollama support exists only on the `/ai/*`
  platform endpoints, which the UI never calls and which cannot reach a model from
  the serverless deployment's default `localhost` address.

Full detail: [docs/LIMITATIONS.md](docs/LIMITATIONS.md).

---

## Architecture

```mermaid
graph TD
  subgraph "Frontend (Vite + React)"
    UI -->|spec / deps / code| API
  end
  subgraph "Backend (FastAPI)"
    API -->|Scan orchestration| Engine
    Engine -->|SAST| PythonParser["Python parser"]
    Engine -->|OpenAPI analysis| SpecAnalyzer["Spec analyzer"]
    Engine -->|Dep scan| PackageIndex["Package index"]
    Engine -->|Report generation| ReportOutput["Markdown/HTML"]
  end
  subgraph "Data (Postgres in production; SQLite in dev/test)"
    Engine -->|Results| DB
  end
```

---

## Limits

- **Upload ceiling** — 5 MB per upload in the application. On Vercel the platform
  body limit can reject a request before that check runs, returning its own `413`.
- **Serverless budget** — the API runs on Vercel with a ~10 s function budget, so a
  large input returns `200` with `partial: true` instead of a gateway timeout.
- **Dependency freshness** — OSV results are cached in memory for up to 1 hour, so a
  brand-new advisory can lag by up to an hour. The only outbound call is
  `api.osv.dev`.
- **SAST is pattern-based plus Python taint-lite** — an intraprocedural AST
  pass (`python_taint.py`) tracks request/input sources to command, SQL, SSRF,
  path, code and template sinks with a small sanitizer list. It is Python only,
  does not follow calls across functions, and false positives and false negatives
  are still expected. Treat a finding as a lead, not a verdict.
- **Trust gate** — scanning requires accepting the authorized-use terms: only scan
  material you own or have written permission to test.

AgentGuard: probe an agent endpoint you own at `/agent-guard` in the app or with
`sentinel agent-guard <url>`; see [docs/AGENT-GUARD.md](docs/AGENT-GUARD.md).

Benchmark: the scanner benchmark passes with 42 of 42 expected findings (8
OpenAPI specs, 2 SAST fixture pairs, 1 dependency manifest), 0 false positives,
re-measured 2026-12-31. The gate is 0.90 overall and per class. Details:
[docs/BENCHMARK.md](docs/BENCHMARK.md).

CLI: `pip install tools/sentinel_cli` or use `scripts/sentinel`. A composite
GitHub Action is in `.github/actions/sentinel-scan/` — see
[docs/CLI.md](docs/CLI.md).

Deploy: see [docs/DEPLOYMENT-GUIDE.md](docs/DEPLOYMENT-GUIDE.md)  
Verification record for the current build: [docs/EVIDENCE-FINAL.md](docs/EVIDENCE-FINAL.md)

---

## Badges

- CI: [![CI](https://github.com/shashu123456/SentinelAI/actions/workflows/ci.yml/badge.svg)](https://github.com/shashu123456/SentinelAI/actions/workflows/ci.yml)
- CodeQL: [![CodeQL](https://img.shields.io/badge/codeql-analysis-enabled-blue.svg)](https://github.com/shashu123456/SentinelAI/tree/main/docs)
- Python: [![Python](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/release/python-3110/)
- License: [![License](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
