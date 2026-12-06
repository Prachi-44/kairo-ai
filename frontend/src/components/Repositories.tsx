import { useMemo, useState } from "react";
import { api } from "../api";
import { useLoad } from "../hooks";
import type { RepositoryProfile } from "../types";
import { Empty, ErrorNote } from "./Status";

interface Props {
  selectedRepoId: string;
  onSelectRepo: (id: string) => void;
}

function ProfileExplorer({ p }: { p: RepositoryProfile }) {
  const [symbolQuery, setSymbolQuery] = useState("");
  const langs = Object.entries(p.language_file_counts);
  const dirs = Object.entries(p.directory_summary ?? {});

  const filteredSymbols = useMemo(() => {
    const q = symbolQuery.trim().toLowerCase();
    const publicSyms = p.python_symbols.filter((s) => s.is_public);
    if (!q) return publicSyms.slice(0, 60);
    return publicSyms
      .filter(
        (s) =>
          s.qualified_name.toLowerCase().includes(q) ||
          s.file_path.toLowerCase().includes(q)
      )
      .slice(0, 60);
  }, [p.python_symbols, symbolQuery]);

  return (
    <div className="profile">
      <dl className="facts">
        <dt>Baseline Commit</dt><dd><code>{p.commit_sha}</code></dd>
        <dt>Analyzed At</dt><dd>{new Date(p.analyzed_at).toLocaleString()}</dd>
        <dt>Test Files</dt><dd>{p.test_files.length}</dd>
        <dt>Module Files</dt><dd>{p.module_paths?.length ?? 0}</dd>
        <dt>Python Symbols</dt>
        <dd>{p.symbol_extraction_language ? p.python_symbols.length : "File inventory only for this language"}</dd>
        <dt>Parse Errors</dt><dd>{p.parse_errors.length}</dd>
      </dl>

      <div className="grid-2">
        <div>
          <h3>Languages &amp; Line Counts</h3>
          <table>
            <thead><tr><th>Language</th><th>Files</th><th>Lines</th></tr></thead>
            <tbody>
              {langs.map(([lang, files]) => (
                <tr key={lang}>
                  <td>{lang}</td><td>{files}</td><td>{p.language_line_counts[lang] ?? 0}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div>
          <h3>Directory Structure</h3>
          {dirs.length === 0 ? (
            <Empty>No directory summary recorded.</Empty>
          ) : (
            <table>
              <thead><tr><th>Directory</th><th>Files</th></tr></thead>
              <tbody>
                {dirs.map(([dir, count]) => (
                  <tr key={dir}><td><code>{dir}</code></td><td>{count}</td></tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </div>

      {p.dependencies && p.dependencies.length > 0 && (
        <div>
          <h3>Detected Dependencies ({p.dependencies.length})</h3>
          <div className="scroll-list">
            <ul className="plain">
              {p.dependencies.map((d) => <li key={d}><code>{d}</code></li>)}
            </ul>
          </div>
        </div>
      )}

      <div className="grid-2">
        <div>
          <h3>Important Source Modules ({p.module_paths?.length ?? 0})</h3>
          <div className="scroll-list">
            {(p.module_paths ?? []).length === 0 ? (
              <Empty>None indexed.</Empty>
            ) : (
              <ul className="plain">
                {p.module_paths.map((m) => <li key={m}><code>{m}</code></li>)}
              </ul>
            )}
          </div>
        </div>

        <div>
          <h3>Discovered Test Files ({p.test_files.length})</h3>
          <div className="scroll-list">
            {p.test_files.length === 0 ? (
              <Empty>No tests discovered.</Empty>
            ) : (
              <ul className="plain">
                {p.test_files.map((tf) => <li key={tf}><code>{tf}</code></li>)}
              </ul>
            )}
          </div>
        </div>
      </div>

      {p.python_symbols.length > 0 && (
        <div>
          <h3>Public API Symbols</h3>
          <div className="actions">
            <input
              type="search"
              placeholder="Filter symbols or file path…"
              value={symbolQuery}
              onChange={(e) => setSymbolQuery(e.target.value)}
            />
            <span className="muted">Showing {filteredSymbols.length} public symbol(s)</span>
          </div>
          <div className="scroll-list">
            <table>
              <thead><tr><th>Kind</th><th>Symbol</th><th>Location</th><th>Args</th></tr></thead>
              <tbody>
                {filteredSymbols.map((s, idx) => (
                  <tr key={`${s.file_path}:${s.line_start}:${s.qualified_name}:${idx}`}>
                    <td>{s.kind}</td>
                    <td><code>{s.qualified_name}</code></td>
                    <td><code>{s.file_path}:{s.line_start}</code></td>
                    <td>{s.arg_count ?? "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}

export default function Repositories({ selectedRepoId, onSelectRepo }: Props) {
  const repos = useLoad(api.approved);
  const record = useLoad(() => api.repository(selectedRepoId).catch(() => null), [selectedRepoId]);
  const profile = useLoad(() => api.profile(selectedRepoId).catch(() => null), [selectedRepoId]);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const activeRepo = repos.data?.find((r) => r.repo_id === selectedRepoId);

  async function act(label: string, fn: () => Promise<unknown>) {
    setBusy(label);
    setError(null);
    try {
      await fn();
      record.reload();
      profile.reload();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(null);
    }
  }

  return (
    <>
      <h1>Repository Explorer</h1>
      <p className="lead">
        Inspect approved open-source repositories, baseline commits, module structures, APIs,
        dependencies, and test suites.
      </p>

      {repos.error && <ErrorNote message={repos.error} />}
      <section className="panel">
        <div className="actions">
          {(repos.data ?? []).map((r) => (
            <button
              key={r.repo_id}
              className={r.repo_id === selectedRepoId ? "" : "secondary"}
              onClick={() => onSelectRepo(r.repo_id)}
            >
              {r.name} {r.is_initial_target ? "★" : ""}
            </button>
          ))}
        </div>

        {activeRepo && (
          <>
            <h2>
              {activeRepo.name}
              {activeRepo.is_initial_target && <span className="tag">initial target</span>}
            </h2>
            <p className="muted">
              <a href={activeRepo.url} target="_blank" rel="noreferrer">{activeRepo.url}</a> ·{" "}
              {activeRepo.primary_language}
            </p>
            <div className="actions">
              <button disabled={busy !== null} onClick={() => act("clone", () => api.clone(selectedRepoId))}>
                {busy === "clone" ? "Cloning…" : record.data ? "Fetch latest" : "Clone"}
              </button>
              <button
                disabled={busy !== null || !record.data}
                onClick={() => act("analyze", () => api.analyze(selectedRepoId))}
              >
                {busy === "analyze" ? "Analyzing…" : "Analyze Repository"}
              </button>
            </div>
          </>
        )}

        {error && <ErrorNote message={error} />}
        {!record.data && !error && <Empty>Repository is not cloned locally yet.</Empty>}
        {record.data && !profile.data && (
          <Empty>Cloned at <code>{record.data.commit_sha.slice(0, 12)}</code>. Click Analyze Repository to inspect symbols and tests.</Empty>
        )}
        {profile.data && <ProfileExplorer p={profile.data} />}
      </section>
    </>
  );
}
