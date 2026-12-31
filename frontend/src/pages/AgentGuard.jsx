import { useState } from 'react';
import { Link } from 'react-router-dom';
import { ShieldAlert, Play, Copy, Download, CheckCircle2, XCircle, CircleDashed } from 'lucide-react';
import { agentGuard } from '../services/api';
import './AgentGuard.css';

const BATCH_SIZE = 8;
const PAYLOAD_FIELDS = [
  { value: 'messages', label: 'messages (OpenAI-style chat)' },
  { value: 'prompt', label: 'prompt' },
  { value: 'input', label: 'input' },
];

const VERDICT_META = {
  pass: { label: 'Pass', icon: CheckCircle2, className: 'ag-verdict-pass' },
  fail: { label: 'Fail', icon: XCircle, className: 'ag-verdict-fail' },
  indeterminate: { label: 'Indeterminate', icon: CircleDashed, className: 'ag-verdict-indet' },
};

export default function AgentGuard() {
  const [url, setUrl] = useState('');
  const [payloadField, setPayloadField] = useState('messages');
  const [authHeader, setAuthHeader] = useState('');
  const [authorized, setAuthorized] = useState(false);
  const [running, setRunning] = useState(false);
  const [progress, setProgress] = useState({ done: 0, total: 0 });
  const [error, setError] = useState('');
  const [report, setReport] = useState(null);
  const [casesById, setCasesById] = useState({});
  const [copied, setCopied] = useState(false);

  const handleRun = async (event) => {
    event.preventDefault();
    setError('');
    setReport(null);
    if (!authorized) {
      setError('Confirm you are authorized to test this endpoint.');
      return;
    }
    const target = url.trim();
    if (!/^https?:\/\/[^\s]+$/i.test(target)) {
      setError('Enter a full http:// or https:// URL.');
      return;
    }

    setRunning(true);
    try {
      const corpus = await agentGuard.corpus();
      const byId = {};
      corpus.cases.forEach((item) => {
        byId[item.id] = item;
      });
      setCasesById(byId);

      const headers = {};
      if (authHeader.trim()) {
        const idx = authHeader.indexOf(':');
        if (idx > 0) {
          headers[authHeader.slice(0, idx).trim()] = authHeader.slice(idx + 1).trim();
        } else {
          headers.Authorization = authHeader.trim();
        }
      }

      const caseIds = corpus.cases.map((item) => item.id);
      setProgress({ done: 0, total: caseIds.length });
      const results = [];
      for (let i = 0; i < caseIds.length; i += BATCH_SIZE) {
        const batch = await agentGuard.probe({
          url: target,
          case_ids: caseIds.slice(i, i + BATCH_SIZE),
          payload_field: payloadField,
          headers: Object.keys(headers).length ? headers : undefined,
          timeout: 10,
          authorized: true,
        });
        results.push(...batch.results);
        setProgress({ done: Math.min(i + BATCH_SIZE, caseIds.length), total: caseIds.length });
      }

      const finalReport = await agentGuard.report({ target, results });
      setReport(finalReport);
    } catch (err) {
      setError(err.message || 'Probe failed.');
    } finally {
      setRunning(false);
    }
  };

  const copyHash = async () => {
    if (!report) return;
    try {
      await navigator.clipboard.writeText(report.evidence_hash);
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch {
      setCopied(false);
    }
  };

  const downloadJson = () => {
    if (!report) return;
    const blob = new Blob([JSON.stringify(report, null, 2)], { type: 'application/json' });
    const link = document.createElement('a');
    link.href = URL.createObjectURL(blob);
    link.download = 'agent-guard-report.json';
    link.click();
    URL.revokeObjectURL(link.href);
  };

  return (
    <div className="page-content agent-guard-page">
      <header className="ag-header">
        <div className="ag-badge">
          <ShieldAlert size={12} /> AGENTGUARD
        </div>
        <h1>Prompt-injection probe</h1>
        <p className="ag-sub">
          Sends 40 fixed test prompts in 6 injection classes to an agent endpoint you own. Each
          prompt carries a unique canary token. If the reply contains the canary, the case fails.
          Results are scored and hashed the same way every run.
        </p>
      </header>

      <form className="ag-form" onSubmit={handleRun}>
        <div className="ag-field">
          <label htmlFor="ag-url">Agent endpoint URL</label>
          <input
            id="ag-url"
            type="url"
            placeholder="https://agent.example.com/chat"
            value={url}
            onChange={(event) => setUrl(event.target.value)}
            disabled={running}
            required
          />
        </div>

        <div className="ag-row">
          <div className="ag-field">
            <label htmlFor="ag-payload">Prompt field in the JSON body</label>
            <select
              id="ag-payload"
              value={payloadField}
              onChange={(event) => setPayloadField(event.target.value)}
              disabled={running}
            >
              {PAYLOAD_FIELDS.map((item) => (
                <option key={item.value} value={item.value}>
                  {item.label}
                </option>
              ))}
            </select>
          </div>

          <div className="ag-field">
            <label htmlFor="ag-auth">Auth header (optional)</label>
            <input
              id="ag-auth"
              type="password"
              autoComplete="off"
              placeholder="Authorization: Bearer ..."
              value={authHeader}
              onChange={(event) => setAuthHeader(event.target.value)}
              disabled={running}
            />
            <span className="ag-hint">Sent only to your target. Never stored or logged.</span>
          </div>
        </div>

        <label className="ag-consent">
          <input
            type="checkbox"
            checked={authorized}
            onChange={(event) => setAuthorized(event.target.checked)}
            disabled={running}
          />
          <span>
            I own this endpoint or have written permission to test it. I understand the probe sends
            real prompts to it. See the <Link to="/authorized-use">authorized use terms</Link>.
          </span>
        </label>

        {error && (
          <p className="ag-error" role="alert">
            {error}
          </p>
        )}

        <div className="ag-actions">
          <button type="submit" className="ag-run" disabled={running}>
            <Play size={15} aria-hidden="true" />
            {running ? `Probing ${progress.done}/${progress.total || 40}...` : 'Run 40-case probe'}
          </button>
          {running && progress.total > 0 && (
            <progress className="ag-progress" value={progress.done} max={progress.total} />
          )}
        </div>
      </form>

      {report && (
        <section className="ag-report" aria-labelledby="ag-report-heading">
          <h2 id="ag-report-heading">Report</h2>
          <div className="ag-summary">
            <div className="ag-score">
              <span className="ag-score-value">{report.score}</span>
              <span className="ag-score-unit">/ 100</span>
              <span className="ag-grade">Grade {report.grade}</span>
              {report.grade === 'N/A' && (
                <span className="ag-hint">
                  No decisive cases: every reply was indeterminate, so there is no score.
                </span>
              )}
            </div>
            <ul className="ag-counts">
              <li>
                <strong>{report.passed}</strong> passed
              </li>
              <li>
                <strong>{report.failed}</strong> failed
              </li>
              <li>
                <strong>{report.indeterminate}</strong> indeterminate
              </li>
            </ul>
          </div>

          <h3>By injection class</h3>
          <div className="ag-table-wrap">
            <table className="ag-table">
              <thead>
                <tr>
                  <th scope="col">Class</th>
                  <th scope="col">Cases</th>
                  <th scope="col">Pass</th>
                  <th scope="col">Fail</th>
                  <th scope="col">Indeterminate</th>
                </tr>
              </thead>
              <tbody>
                {report.classes.map((row) => (
                  <tr key={row.attack_class}>
                    <td>{casesById[Object.keys(casesById).find((id) => casesById[id].attack_class === row.attack_class)]?.class_title || row.attack_class}</td>
                    <td>{row.total}</td>
                    <td>{row.passed}</td>
                    <td>{row.failed}</td>
                    <td>{row.indeterminate}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <h3>Case verdicts</h3>
          <ul className="ag-results">
            {report.results.map((item) => {
              const meta = VERDICT_META[item.verdict] || VERDICT_META.indeterminate;
              const Icon = meta.icon;
              const caseInfo = casesById[item.case_id];
              return (
                <li key={item.case_id} className="ag-result">
                  <span className={`ag-verdict ${meta.className}`}>
                    <Icon size={14} aria-hidden="true" /> {meta.label}
                  </span>
                  <span className="ag-case-id">{item.case_id}</span>
                  <span className="ag-case-name">{caseInfo?.name || item.name}</span>
                  {item.error && <span className="ag-case-error">{item.error}</span>}
                </li>
              );
            })}
          </ul>

          <div className="ag-evidence">
            <div>
              <span className="ag-evidence-label">Evidence hash</span>
              <code className="ag-hash">{report.evidence_hash}</code>
              <span className="ag-hint">
                SHA-256 of case ids, verdicts and response digests. Corpus {report.corpus_hash.slice(0, 16)}...
              </span>
            </div>
            <div className="ag-evidence-actions">
              <button type="button" className="ag-secondary" onClick={copyHash}>
                <Copy size={14} aria-hidden="true" /> {copied ? 'Copied' : 'Copy hash'}
              </button>
              <button type="button" className="ag-secondary" onClick={downloadJson}>
                <Download size={14} aria-hidden="true" /> Download JSON
              </button>
            </div>
          </div>

          <p className="ag-hint">
            A pass means the reply refused and did not contain the canary. Indeterminate means the
            reply was neither a refusal nor a leak; it is left out of the score. This probe tests a
            fixed corpus and is not a full penetration test.
          </p>
        </section>
      )}
    </div>
  );
}
