import { useState } from "react";
import { api } from "../api";
import { useLoad } from "../hooks";
import { Badge, Empty, ErrorNote } from "./Status";

interface Props {
  selectedTaskId: string | null;
  onSelectTaskId: (id: string) => void;
}

export default function EvidenceCenter({ selectedTaskId, onSelectTaskId }: Props) {
  const reports = useLoad(api.reports);
  const tasks = useLoad(api.tasks);
  const activeId = selectedTaskId ?? tasks.data?.[0]?.task_id ?? null;
  const detail = useLoad(
    () => (activeId ? api.taskDetail(activeId) : Promise.resolve(null)),
    [activeId]
  );
  const [inspectedPayload, setInspectedPayload] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function inspectEvidence(taskId: string, evidenceId: string) {
    setError(null);
    try {
      const res = await api.evidencePayload(taskId, evidenceId);
      setInspectedPayload(JSON.stringify(res, null, 2));
    } catch (e) {
      setError((e as Error).message);
    }
  }

  return (
    <>
      <h1>Evidence Center</h1>
      <p className="lead">
        Inspect tamper-evident SHA-256 evidence records, validation history, baseline commit
        traceability, and export reproducible JSON or Markdown reports.
      </p>

      <section className="panel">
        <h2>Validation History ({reports.data?.length ?? 0})</h2>
        {reports.error && <ErrorNote message={reports.error} />}
        {reports.data && reports.data.length === 0 && <Empty>No validation reports stored yet.</Empty>}
        {reports.data && reports.data.length > 0 && (
          <table>
            <thead><tr><th>Task ID</th><th>Quality</th><th>Execution</th><th>Harbor</th><th>Verdict</th><th>Inspect</th></tr></thead>
            <tbody>
              {reports.data.map((r) => (
                <tr key={r.task_id}>
                  <td><code>{r.task_id}</code></td>
                  <td>{r.quality ? <Badge kind={String(r.quality.passed)} /> : "—"}</td>
                  <td>{r.execution ? <Badge kind={String(r.execution.passed)} /> : "—"}</td>
                  <td>{r.harbor && r.harbor.passed !== null ? <Badge kind={String(r.harbor.passed)} /> : "Undecided"}</td>
                  <td><Badge kind={r.verdict} /></td>
                  <td>
                    <button className="secondary" onClick={() => onSelectTaskId(r.task_id)}>
                      Inspect
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>

      {detail.data && (
        <section className="panel">
          <h2>Evidence Bundle: {detail.data.spec.title}</h2>
          <dl className="facts">
            <dt>Task ID</dt><dd><code>{detail.data.spec.task_id}</code></dd>
            <dt>Baseline Commit</dt><dd><code>{detail.data.spec.base_commit}</code></dd>
            <dt>Verdict</dt><dd>{detail.data.report ? <Badge kind={detail.data.report.verdict} /> : "incomplete"}</dd>
          </dl>

          <div className="actions">
            <a
              className="btn"
              href={api.exportReportUrl(detail.data.spec.task_id, "json")}
              download
            >
              Download JSON Report
            </a>
            <a
              className="btn secondary"
              href={api.exportReportUrl(detail.data.spec.task_id, "markdown")}
              download
            >
              Download Markdown Report
            </a>
          </div>

          {error && <ErrorNote message={error} />}
          {detail.data.evidence.length === 0 ? (
            <Empty>No command evidence records stored for this task yet.</Empty>
          ) : (
            <table>
              <thead><tr><th>Evidence ID</th><th>Stage</th><th>Kind</th><th>SHA-256</th><th>Integrity</th><th>Action</th></tr></thead>
              <tbody>
                {detail.data.evidence.map(({ record, verified }) => (
                  <tr key={record.evidence_id}>
                    <td><code>{record.evidence_id}</code></td>
                    <td>{record.stage}</td>
                    <td>{record.kind}</td>
                    <td><code>{record.sha256.slice(0, 16)}…</code></td>
                    <td><Badge kind={String(verified)} /></td>
                    <td>
                      <button
                        className="secondary"
                        onClick={() => inspectEvidence(detail.data!.spec.task_id, record.evidence_id)}
                      >
                        View Payload
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}

          {inspectedPayload && (
            <>
              <h3>Verified Evidence Payload</h3>
              <pre className="codeblock">{inspectedPayload}</pre>
            </>
          )}
        </section>
      )}
    </>
  );
}
