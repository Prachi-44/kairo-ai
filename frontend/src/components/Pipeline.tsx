import { useState } from "react";
import { api } from "../api";
import { useLoad } from "../hooks";
import { Badge, Empty, ErrorNote } from "./Status";

export default function Pipeline() {
  const stages = useLoad(api.stages);
  const runs = useLoad(api.runs);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function start() {
    setBusy(true); setError(null);
    try { await api.startRun("click"); runs.reload(); }
    catch (e) { setError((e as Error).message); }
    finally { setBusy(false); }
  }

  return (
    <>
      <h1>Pipeline</h1>
      <p className="lead">
        Stages run in order and stop at the first one that cannot complete. A stopped run is a
        correct result, not a fault: it shows exactly what is still missing.
      </p>

      <section className="panel">
        <h2>Stages</h2>
        {stages.error && <ErrorNote message={stages.error} />}
        <table>
          <thead><tr><th>Stage</th><th>Status</th><th>Notes</th></tr></thead>
          <tbody>
            {stages.data?.map((s) => (
              <tr key={s.stage}>
                <td><strong>{s.stage.replace(/_/g, " ")}</strong><br /><span className="muted">{s.description}</span></td>
                <td><Badge kind={s.implementation} /></td>
                <td className="muted">{s.notes}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      <section className="panel">
        <h2>Runs</h2>
        <div className="actions">
          <button disabled={busy} onClick={start}>{busy ? "Running…" : "Run for pallets/click"}</button>
        </div>
        {error && <ErrorNote message={error} />}
        {runs.data?.length === 0 && <Empty>No runs yet.</Empty>}
        {runs.data?.map((run) => (
          <details key={run.run_id} className="run">
            <summary>{run.run_id} · {run.repo_id} · {new Date(run.created_at).toLocaleString()}</summary>
            <ul className="plain">
              {run.results.map((r) => (
                <li key={r.stage}>
                  <Badge kind={r.status} /> {r.stage.replace(/_/g, " ")}
                  {r.message && <span className="muted"> — {r.message}</span>}
                </li>
              ))}
            </ul>
          </details>
        ))}
      </section>
    </>
  );
}
