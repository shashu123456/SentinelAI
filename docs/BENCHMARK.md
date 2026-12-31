# Benchmark

## Real run results — 2026-12-31 (v1.4.0)

Command (from `backend/`): `python tests/benchmark/run_benchmark.py`

The harness calls the real engines in-process. It uses no subprocess and no
network: spec cases run `parse_openapi_spec` + `run_owasp_scan`, SAST cases run
`run_sast_scan` over vulnerable and safe Python fixture pairs (regex rules and
AST taint-lite rules), and the dependency case runs
`run_dep_scan(..., use_osv=False)` against the curated offline database.

| Case | Kind | Expected | Found | Rate | FP |
|------|------|---------:|------:|-----:|---:|
| spec/clean.json | spec | 0 | 0 | 1.00 | 0 |
| spec/auth-gaps.json | spec | 6 | 6 | 1.00 | 0 |
| spec/bola-bfla.json | spec | 2 | 2 | 1.00 | 0 |
| spec/mass-assignment.json | spec | 3 | 3 | 1.00 | 0 |
| spec/ssrf-redirect.json | spec | 2 | 2 | 1.00 | 0 |
| spec/insecure-admin.json | spec | 5 | 5 | 1.00 | 0 |
| spec/deprecated-versions.json | spec | 3 | 3 | 1.00 | 0 |
| spec/resource-limits.json | spec | 4 | 4 | 1.00 | 0 |
| sast | sast | 4 | 4 | 1.00 | 0 |
| sast-taint | sast | 6 | 6 | 1.00 | 0 |
| deps | deps | 7 | 7 | 1.00 | 0 |

| Class | Expected | Found | Detection | FP |
|-------|---------:|------:|----------:|---:|
| spec | 25 | 25 | 1.00 | 0 |
| sast | 10 | 10 | 1.00 | 0 |
| deps | 7 | 7 | 1.00 | 0 |
| **Overall** | **42** | **42** | **1.00** | **0** |

Harness exit code 0: `PASS: overall detection 100.00% >= 90%, per-class >= 90%,
0 false positives`.

### Changes since the v1.1.0 measurement (33/33)

- Added the `sast-taint` fixture pair: `fixtures/taint/tainted.py` has 6
  source -> sink flows (TAINT-PY-001 to TAINT-PY-006) and `fixtures/taint/safe.py`
  has sanitized or constant flows that must produce zero findings.
- New scanner-depth rules fire on three existing spec cases, so their
  expectations grew by one each: `auth-gaps.json` (POST /orders),
  `mass-assignment.json` (POST /users) and `resource-limits.json` (POST /submit)
  now also expect "state-changing endpoint missing rate limiting". The
  `mass-assignment.json` expectations still match the dedicated CWE-915 finding
  name for `role` and `is_admin`.

## What changed from the old 0.75 result

- The old `run_benchmark.py` never called the scanner. Its `scan_spec()` always
  returned `findings: []` and tried to start a module that does not exist
  (`python -m sentinelai`). The 0.75 number in earlier docs was not measured
  from engine output.
- The old expectations named header checks (`header_missing_x_frame_options`,
  `header_missing_x_content_type_options`) that the spec scanner does not have
  and cannot have: it reads a static OpenAPI file, not live HTTP responses. The
  `weak-headers.json` case was removed instead of expecting an out-of-scope
  check.
- Expectations now match the real finding names. Each expected entry is a
  lowercase substring of the finding identity: the finding name for spec cases,
  `file:rule_id` for SAST, and the CVE id for dependencies. A finding that
  matches no expected entry counts as a false positive.

## Gate

- Overall detection must be `>= 0.90`.
- Each scanner class (spec, sast, deps) must be `>= 0.90`.
- Unexplained false positives must be `0`.

The same gate runs in three places: `run_benchmark.py`, the pytest module
`backend/tests/benchmark/test_benchmark.py` (part of the backend test suite),
and the CI job `Scanner benchmark` in `.github/workflows/ci.yml`.

`test_benchmark.py` also runs one dependency fixture with a stubbed OSV client,
so the live-OSV merge path stays tested without network access.

## Limits

- This is a small curated suite (8 specs + 2 SAST fixture pairs + 1 manifest),
  not a corpus of real-world APIs. A 1.00 score means the engine detects the
  cases written here; it does not prove coverage of every real spec.
- Spec checks are static. They read what the spec documents, so a spec that
  omits a security control and a spec that uses a different name for it can
  both produce findings or misses.
- SAST covers pattern rules plus intraprocedural Python taint-lite. The two
  fixture pairs show regex rules and taint rules on vulnerable code and zero
  findings on the safe files; it is not a full data-flow analysis.
- The benchmark dependency case runs offline on the curated table. Live OSV
  results add advisories at run time and can change how many vulnerabilities a
  manifest has.
