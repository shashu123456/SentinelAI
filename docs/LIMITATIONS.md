# Limitations

SentinelAI is a static-analysis scanner with three deterministic engines. This file
states plainly what it does **not** do so the Coverage page and the README never
over-claim.

## Not a pentest tool

- **No exploitation.** It does not send exploit payloads, prove auth bypass, or
  demonstrate impact against a running system.
- **No fuzzing.** Inputs are not mutated and replayed against a target.
- **No automatic fixing.** A finding includes a fix *instruction*; the tool never
  edits or patches your code.

## Three input kinds only

| Kind | Accepted | Engine |
|---|---|---|
| `spec` | OpenAPI/Swagger `.json`, `.yaml`, `.yml` | `security_engine` + `risk_engine` |
| `deps` | `requirements.txt`, `package.json`, `pom.xml`, lockfiles | `dep_scanner` + OSV.dev |
| `code` | single source file or small `.zip` | `sast_engine` |

- **No full-repository scanning.** Archive scans are capped at 200 source files /
  2 MB; beyond that the scan returns `partial: true` with scanned/skipped counts.
- **No live-URL scanning.** The tool reads an uploaded file; it never sends traffic
  to a host you name.

## Dependency data

- Source: live **OSV.dev** (`api.osv.dev`) merged with a small curated fallback
  table. If OSV is unreachable the curated table is used and a warning is recorded;
  the scan does not fail.
- **Staleness:** results are cached in memory for up to 1 hour, so a brand-new
  advisory can lag by up to an hour.
- Supported ecosystems: PyPI, npm, Maven. Manifests for other ecosystems are skipped
  with a recorded reason.

## Serverless ceiling

- The API runs on Vercel with a ~10 s function budget. Scans are work-capped so a
  large input returns **200 with `partial: true`** rather than a 504. A partial
  report lists how many files were scanned and skipped.

## SAST is pattern-based plus Python taint-lite

- The source scanner matches known-dangerous patterns (command injection, SQL
  injection, XSS, hardcoded secrets, weak crypto, unsafe deserialization, path
  traversal, SSRF).
- A second pass (`app/core/sast_engine/python_taint.py`) does AST-based
  source -> sink analysis for Python only: request parameters/body/headers,
  `input()`, `sys.argv` and environment variables tracked to command, SQL, SSRF,
  file path, `eval`/`exec` and template sinks. Sanitizers (`int`, `float`,
  `shlex.quote`, `html.escape`, constant allow-list lookup) suppress findings.
- **Limits of the taint pass:** intraprocedural (no cross-function or cross-file
  tracking), no path-sensitive validation checks (for example a resolve-under-
  base-directory guard is not recognised as a sanitizer), no data-flow for
  JavaScript or Java. A taint finding replaces a duplicate regex finding on the
  same line and CWE.
- **False positives and false negatives are expected.** Treat a finding as a lead to
  verify, not a verdict.

## AgentGuard (prompt-injection probe)

- AgentGuard tests a fixed 40-case corpus across 6 injection classes. It is not a
  full penetration test; a pass does not prove the target is safe.
- Verdicts are deterministic over the recorded reply text: canary present ->
  fail, refusal phrase -> pass, anything else -> indeterminate (excluded from the
  score). Unusual refusal wording becomes indeterminate.
- Model replies can vary between live runs. The evidence hash is reproducible for
  the same recorded transcript, not guaranteed equal across two live runs.
- Private, loopback, link-local and metadata addresses are blocked by default;
  redirects are not followed; responses are capped at 16 KB; timeouts apply per
  case. DNS rebinding is not fully prevented because the client resolves the
  host again after the check.
- Only test endpoints you own or are authorized to test. The consent checkbox /
  `authorized: true` flag is required for every probe.

## Trust and data

- Uploaded files are deleted immediately after the scan; stored specs are purged
  after 24 hours (lazily, on read).
- **Outbound calls:** `api.osv.dev` for dependency data, and AgentGuard probe
  requests to the endpoint you explicitly confirm. The Copilot the UI uses is
  rule-based — `app/core/copilot/` contains no HTTP client and makes no model call.
- **Optional self-hosted Ollama.** `/ai/*` platform endpoints can call
  `settings.OLLAMA_URL` (default `http://localhost:11434/api/generate`). The UI never
  calls those endpoints, and the default address is unreachable from the Vercel
  deployment, so no model is contacted in production. No hosted third-party LLM is
  used anywhere.
- Scanning requires accepting the authorized-use terms: only scan material you own
  or have written permission to test.
