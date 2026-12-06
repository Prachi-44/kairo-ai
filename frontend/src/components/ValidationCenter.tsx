import { useState } from "react";
import { api } from "../api";
import { useLoad } from "../hooks";
import type { HarborPackageResult, TestRunSummary } from "../types";
import { Badge, Empty, ErrorNote } from "./Status";

interface Props {
  selectedTaskId: string | null;
  onSelectTaskId: (id: string) => void;
}

function SummaryRow({ label, s }: { label: string; s: TestRunSummary | null }) {
  if (!s) return <tr><td>{label}</td><td colSpan={4} className="muted">Not run</td></tr>;
  return (
    <tr>
      <td><strong>{label}</strong></td>
      <td><Badge kind={s.classification === "passed" ? "passed" : "failed"} /> <code>{s.classification}</code></td>
      <td>{s.passed} / {s.total}</td>
      <td>{s.failed} failed, {s.errors} errors</td>
      <td className="muted">{s.failure_messages[0] ?? "—"}</td>
    </tr>
  );
}

export default function ValidationCenter({ selectedTaskId, onSelectTaskId }: Props) {
  const harborStatus = useLoad(api.harbor);
  const tasks = useLoad(api.tasks);
  const activeId = selectedTaskId ?? tasks.data?.[0]?.task_id ?? null;
  const detail = useLoad(
    () => (activeId ? api.taskDetail(activeId) : Promise.resolve(null)),
    [activeId]
  );
  const [pkgRes, setPkgRes] = useState<HarborPackageResult | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function runAction(label: string, fn: () => Promise<void>) {
    setBusy(label);
    setError(null);
    try {
      await fn();
      detail.reload();
      harborStatus.reload();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(null);
    }
  }

  return (
    <>
      <h1>Validation Center</h1>
      <p className="lead">
        Package tasks for Harbor v0.25.x, run isolated container validation (baseline, reference,
        regression, and negative fault detection), and inspect real execution logs.
      </p>

      <section className="panel">
        <h2>Environment &amp; Harbor Status</h2>
        {harborStatus.data && (
          <dl className="facts">
            <dt>Harbor CLI</dt>
            <dd>{harborStatus.data.cli_available ? harborStatus.data.cli_output : "Not detected"}</dd>
            <dt>Spec status</dt>
            <dd><Badge kind={harborStatus.data.spec_status === "verified" ? "completed" : "scaffolded"} /> {harborStatus.data.spec_status}</dd>
            <dt>Docker daemon</dt>
            <dd>{harborStatus.data.docker_available ? "Running" : `Blocked (${harborStatus.data.docker_output || "stopped"})`}</dd>
          </dl>
        )}
      </section>

      <section className="panel">
        <h2>Task Validation Controls</h2>
        <div className="actions">
          <select value={activeId ?? ""} onChange={(e) => onSelectTaskId(e.target.value)}>
            {(tasks.data ?? []).map((t) => (
              <option key={t.task_id} value={t.task_id}>
                {t.title} ({t.task_id})
              </option>
            ))}
          </select>
          <button
            className="secondary"
            disabled={!activeId || busy !== null}
            onClick={() => activeId && runAction("package", async () => {
              setPkgRes(await api.packageHarbor(activeId));
            })}
          >
            {busy === "package" ? "Packaging…" : "Package & Lint Harbor Task"}
          </button>
          <button
            disabled={!activeId || busy !== null}
            onClick={() => activeId && runAction("validate", async () => {
              await api.validateTask(activeId);
            })}
          >
            {busy === "validate" ? "Validating…" : "Run Container + Harbor Validation"}
          </button>
        </div>
        {error && <ErrorNote message={error} />}
        {pkgRes && (
          <div className="note">
            Harbor package written to <code>{pkgRes.task_dir}</code> ·{" "}
            <Badge kind={pkgRes.lint_ok ? "passed" : "failed"} />{" "}
            {pkgRes.lint_ok ? "harbor lint passed" : `${pkgRes.findings.length} lint finding(s)`}
          </div>
        )}
      </section>

      {detail.data && (
        <>
          <section className="panel">
            <h2>Test Execution Summary</h2>
            {!detail.data.execution ? (
              <Empty>No container execution validation recorded for this task yet.</Empty>
            ) : (
              <>
                <dl className="facts">
                  <dt>Execution Mode</dt><dd><code>{detail.data.execution.execution_mode}</code></dd>
                  <dt>Baseline Fails</dt><dd><Badge kind={String(detail.data.execution.baseline_fails)} /></dd>
                  <dt>Solution Passes</dt><dd><Badge kind={String(detail.data.execution.solution_passes)} /></dd>
                  <dt>Regression Passes</dt>
                  <dd>
                    {detail.data.execution.regression_passes === null
                      ? "Not configured"
                      : <Badge kind={String(detail.data.execution.regression_passes)} />}
                  </dd>
                  <dt>Overall Execution</dt><dd><Badge kind={String(detail.data.execution.passed)} /></dd>
                </dl>
                <table>
                  <thead><tr><th>Run</th><th>Classification</th><th>Passed</th><th>Failures</th><th>Detail</th></tr></thead>
                  <tbody>
                    <SummaryRow label="Baseline (must fail)" s={detail.data.execution.baseline_parsed} />
                    <SummaryRow label="Reference Solution" s={detail.data.execution.solution_parsed} />
                    <SummaryRow label="Regression Suite" s={detail.data.execution.regression_parsed} />
                  </tbody>
                </table>
              </>
            )}
          </section>

          <section className="panel">
            <h2>Negative Validation (Fault Detection)</h2>
            {!detail.data.execution?.negative_validation ? (
              <Empty>No negative validation recorded yet.</Empty>
            ) : (
              <>
                <dl className="facts">
                  <dt>Fault Description</dt><dd>{detail.data.execution.negative_validation.fault_description}</dd>
                  <dt>Tests Executed</dt><dd>{detail.data.execution.negative_validation.tests_executed}</dd>
                  <dt>Exit Code</dt><dd><code>{String(detail.data.execution.negative_validation.exit_code)}</code></dd>
                  <dt>Outcome</dt><dd><code>{detail.data.execution.negative_validation.outcome_classification}</code></dd>
                  <dt>Fault Detected</dt>
                  <dd><Badge kind={String(detail.data.execution.negative_validation.fault_detected)} /></dd>
                </dl>
                {detail.data.execution.negative_validation.failed_assertions.length > 0 && (
                  <>
                    <h3>Detected Failed Assertions</h3>
                    <ul className="plain">
                      {detail.data.execution.negative_validation.failed_assertions.map((a, i) => (
                        <li key={i}><code>{a}</code></li>
                      ))}
                    </ul>
                  </>
                )}
              </>
            )}
          </section>

          <section className="panel">
            <h2>Harbor &amp; Execution Logs</h2>
            {detail.data.harbor_dir && (
              <p className="muted">Harbor directory: <code>{detail.data.harbor_dir}</code></p>
            )}
            {detail.data.harbor && (
              <ul className="plain">
                {detail.data.harbor.notes.map((n, i) => <li key={i}>• {n}</li>)}
              </ul>
            )}
            {detail.data.execution?.with_solution && (
              <>
                <h3>Reference Solution Execution Output (exit {String(detail.data.execution.with_solution.exit_code)})</h3>
                <pre className="codeblock">
                  {detail.data.execution.with_solution.stdout || detail.data.execution.with_solution.stderr || "(empty)"}
                </pre>
              </>
            )}
            {detail.data.execution?.negative_validation?.command_evidence && (
              <>
                <h3>Negative Validation Output (exit {String(detail.data.execution.negative_validation.command_evidence.exit_code)})</h3>
                <pre className="codeblock">
                  {detail.data.execution.negative_validation.command_evidence.stdout ||
                    detail.data.execution.negative_validation.command_evidence.stderr ||
                    "(empty)"}
                </pre>
              </>
            )}
          </section>
        </>
      )}
    </>
  );
}
