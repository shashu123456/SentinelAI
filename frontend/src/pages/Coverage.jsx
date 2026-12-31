import { Link } from 'react-router-dom';
import { CheckCircle2, XCircle, ShieldCheck, Info, ShieldAlert } from 'lucide-react';
import './Coverage.css';

const SUPPORTED = [
  {
    label: 'OpenAPI / Swagger spec scanning',
    detail: 'Deterministic OWASP API Security Top 10 rules over .json, .yaml, .yml.',
  },
  {
    label: 'Dependency vulnerability scanning',
    detail: 'Known CVEs from live OSV.dev plus a curated fallback, for Python, npm and Maven manifests.',
  },
  {
    label: 'Source-file scanning (SAST)',
    detail: 'Pattern rules plus Python AST taint analysis: injection, XSS, hardcoded secrets, unsafe crypto, deserialization, path traversal, SSRF.',
  },
  {
    label: 'AgentGuard prompt-injection probe',
    detail: '40 fixed cases in 6 injection classes, each with a canary token, sent only to an endpoint you confirm you own. Scored with a reproducible evidence hash.',
  },
];

const NOT_SUPPORTED = [
  { label: 'Repository / full-project scanning', detail: 'Archive scans are capped at 200 files / 2 MB and return a partial report beyond that.' },
  { label: 'Live URL scanning of uploaded targets', detail: 'The three scanners never send traffic to a target. The only outbound probe is AgentGuard, and it needs explicit confirmation for each run.' },
  { label: 'Automatic code fixing', detail: 'You get a fix instruction and evidence, not an applied patch.' },
  { label: 'Exploitation or fuzzing', detail: 'No proof-of-concept exploits, auth-bypass proofs or fuzzing.' },
];

export default function Coverage() {
  return (
    <div className="page-content coverage-page">
      <header className="coverage-header">
        <div className="coverage-badge"><ShieldCheck size={12} /> COVERAGE</div>
        <h1>What SentinelAI does</h1>
        <p className="coverage-sub">
          Three scanners, one upload box, deterministic scoring. Here is exactly what is
          supported and what is deliberately not.
        </p>
      </header>

      <section className="coverage-section" aria-labelledby="supported-h">
        <h2 id="supported-h">Supported</h2>
        <ul className="coverage-list">
          {SUPPORTED.map((item) => (
            <li key={item.label} className="coverage-item">
              <CheckCircle2 size={18} className="coverage-ok" aria-hidden="true" />
              <div>
                <strong>{item.label}</strong>
                <span>{item.detail}</span>
              </div>
            </li>
          ))}
        </ul>
      </section>

      <section className="coverage-section" aria-labelledby="not-supported-h">
        <h2 id="not-supported-h">Not supported</h2>
        <ul className="coverage-list">
          {NOT_SUPPORTED.map((item) => (
            <li key={item.label} className="coverage-item">
              <XCircle size={18} className="coverage-no" aria-hidden="true" />
              <div>
                <strong>{item.label}</strong>
                <span>{item.detail}</span>
              </div>
            </li>
          ))}
        </ul>
      </section>

      <section className="coverage-note" aria-labelledby="limits-h">
        <h2 id="limits-h"><Info size={16} /> Limits</h2>
        <ul>
          <li>Three input kinds only: an API spec, a dependency manifest, or a source file / small .zip.</li>
          <li>Uploads are capped at 5 MB. Large code scans return a partial report instead of timing out.</li>
          <li>Dependency data comes from OSV.dev and can lag the upstream advisory by up to an hour (cache TTL).</li>
          <li>SAST uses pattern rules plus intraprocedural Python taint analysis; false positives and false negatives are still expected.</li>
          <li>AgentGuard tests a fixed 40-case corpus only. It is not a full penetration test, and private or local addresses are blocked by default.</li>
        </ul>
      </section>

      <section className="coverage-section" aria-labelledby="agentguard-h">
        <h2 id="agentguard-h"><ShieldAlert size={16} /> AgentGuard</h2>
        <p className="coverage-sub">
          Probe an agent endpoint you are authorized to test for prompt-injection handling.
        </p>
        <p>
          <Link to="/agent-guard">Open the AgentGuard probe</Link>
        </p>
      </section>
    </div>
  );
}
