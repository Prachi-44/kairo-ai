import { api } from "../api";
import { useLoad } from "../hooks";
import { Badge, Empty, ErrorNote } from "./Status";

interface Props {
  selectedRepoId: string;
  onSelectRepo: (id: string) => void;
  onNavigate: (view: "repositories" | "factory" | "details" | "validation" | "evidence", taskId?: string) => void;
}

export default function Overview({ selectedRepoId, onSelectRepo, onNavigate }: Props) {
  const health = useLoad(api.health);
  const llm = useLoad(api.llmStatus);
  const harbor = useLoad(api.harbor);
  const stages = useLoad(api.stages);
  const repos = useLoad(api.approved);
  const repoRecord = useLoad(() => api.repository(selectedRepoId).catch(() => null), [selectedRepoId]);
  const tasks = useLoad(api.tasks);
  const runs = useLoad(api.runs);
  const reports = useLoad(api.reports);

  const validatedCount = reports.data?.filter((r) => r.verdict === "passed").length ?? 0;

  return (
    <>
      <h1>Overview</h1>
      <p className="lead">
        KAIRO — Repository-Aware AI Task Engineering &amp; Validation Platform. All counts, commits,
        and validation statuses below reflect real backend state.
      </p>

      <section className="panel">
        <h2>Active Repository</h2>
        <div className="actions">
          <label htmlFor="overview-repo">Repository:</label>
          <select
            id="overview-repo"
            value={selectedRepoId}
            onChange={(e) => onSelectRepo(e.target.value)}
          >
            {(repos.data ?? [{ repo_id: "click", name: "pallets/click" }]).map((r) => (
              <option key={r.repo_id} value={r.repo_id}>
                {r.name} ({r.repo_id})
              </option>
            ))}
          </select>
          <button className="secondary" onClick={() => onNavigate("repositories")}>
            Open Repository Explorer
          </button>
          <button onClick={() => onNavigate("factory")}>Open Task Factory</button>
        </div>
        <dl className="facts">
          <dt>Baseline commit</dt>
          <dd>
            {repoRecord.data ? (
              <code>{repoRecord.data.commit_sha}</code>
            ) : (
              <span className="muted">Not cloned yet</span>
            )}
          </dd>
          <dt>Backend</dt>
          <dd>
            {health.error ? (
              <ErrorNote message={health.error} />
            ) : health.data ? (
              `${health.data.status} · v${health.data.version} (${health.data.env})`
            ) : (
              "Loading…"
            )}
          </dd>
          <dt>LLM Adapter</dt>
          <dd>{llm.data ? llm.data.message : "Checking…"}</dd>
        </dl>
      </section>

      <div className="grid-3">
        <div className="stat-card">
          <div className="stat-label">Pipeline Stages</div>
          <div className="stat-value">
            {stages.data
              ? `${stages.data.filter((s) => s.implementation === "implemented").length} / ${stages.data.length}`
              : "—"}
          </div>
          <div className="muted">Implemented stages</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Generated Tasks</div>
          <div className="stat-value">{tasks.data ? tasks.data.length : "—"}</div>
          <div className="muted">Stored specifications</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Validated Tasks</div>
          <div className="stat-value">{reports.data ? validatedCount : "—"}</div>
          <div className="muted">Passed quality + execution + Harbor</div>
        </div>
      </div>

      <div className="grid-2">
        <section className="panel">
          <h2>Harbor v0.25.x &amp; Sandbox</h2>
          {harbor.error && <ErrorNote message={harbor.error} />}
          {harbor.data && (
            <>
              <dl className="facts">
                <dt>Required version</dt><dd>{harbor.data.required_version_prefix}x</dd>
                <dt>Harbor CLI</dt>
                <dd>{harbor.data.cli_available ? harbor.data.cli_output : "Not detected"}</dd>
                <dt>Specification</dt><dd><Badge kind={harbor.data.spec_status === "verified" ? "completed" : "scaffolded"} /> {harbor.data.spec_status}</dd>
                <dt>Docker daemon</dt>
                <dd>{harbor.data.docker_available ? "Running" : `Unavailable (${harbor.data.docker_output || "stopped"})`}</dd>
              </dl>
              {harbor.data.spec_status !== "verified" && (
                <p className="note">
                  CLI and task.toml schema are verified against harbor 0.25.0; spec status stays
                  provisional until Docker Desktop runs live oracle/nop validation.
                </p>
              )}
            </>
          )}
        </section>

        <section className="panel">
          <h2>Recent Pipeline Runs</h2>
          {runs.error && <ErrorNote message={runs.error} />}
          {runs.data && runs.data.length === 0 && <Empty>No pipeline runs recorded yet.</Empty>}
          {runs.data && runs.data.length > 0 && (
            <table>
              <thead><tr><th>Run</th><th>Repo</th><th>Last Stage</th></tr></thead>
              <tbody>
                {runs.data.slice(0, 6).map((run) => {
                  const last = [...run.results].reverse().find((r) => r.status !== "not_run") ?? run.results[0];
                  return (
                    <tr key={run.run_id}>
                      <td><code>{run.run_id}</code></td>
                      <td>{run.repo_id}</td>
                      <td>
                        {last ? (
                          <>
                            <Badge kind={last.status} /> {last.stage.replace(/_/g, " ")}
                          </>
                        ) : "—"}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          )}
        </section>
      </div>
    </>
  );
}
