import { useState } from "react";
import { api } from "../api";
import { useLoad } from "../hooks";
import type { RepositoryProfile } from "../types";
import { Empty, ErrorNote } from "./Status";

function ProfileView({ p }: { p: RepositoryProfile }) {
  const langs = Object.entries(p.language_file_counts);
  return (
    <div className="profile">
      <dl className="facts">
        <dt>Commit</dt><dd><code>{p.commit_sha.slice(0, 12)}</code></dd>
        <dt>Test files</dt><dd>{p.test_files.length}</dd>
        <dt>Python symbols</dt>
        <dd>{p.symbol_extraction_language ? p.python_symbols.length : "not extracted for this language"}</dd>
        <dt>Parse errors</dt><dd>{p.parse_errors.length}</dd>
      </dl>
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
  );
}

function RepoCard({ id, name, url, language, initial }: {
  id: string; name: string; url: string; language: string; initial: boolean;
}) {
  const record = useLoad(() => api.repository(id), [id]);
  const profile = useLoad(() => api.profile(id), [id]);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function act(label: string, fn: () => Promise<unknown>) {
    setBusy(label); setError(null);
    try { await fn(); record.reload(); profile.reload(); }
    catch (e) { setError((e as Error).message); }
    finally { setBusy(null); }
  }

  return (
    <section className="panel">
      <h2>{name} {initial && <span className="tag">initial target</span>}</h2>
      <p className="muted"><a href={url} target="_blank" rel="noreferrer">{url}</a> · {language}</p>
      <div className="actions">
        <button disabled={busy !== null} onClick={() => act("clone", () => api.clone(id))}>
          {busy === "clone" ? "Cloning…" : record.data ? "Fetch latest" : "Clone"}
        </button>
        <button disabled={busy !== null || !record.data} onClick={() => act("analyze", () => api.analyze(id))}>
          {busy === "analyze" ? "Analyzing…" : "Analyze"}
        </button>
      </div>
      {error && <ErrorNote message={error} />}
      {!record.data && !error && <Empty>Not cloned yet.</Empty>}
      {profile.data && <ProfileView p={profile.data} />}
    </section>
  );
}

export default function Repositories() {
  const repos = useLoad(api.approved);
  return (
    <>
      <h1>Repositories</h1>
      <p className="lead">Only these three repositories are approved for task generation.</p>
      {repos.error && <ErrorNote message={repos.error} />}
      {repos.data?.map((r) => (
        <RepoCard key={r.repo_id} id={r.repo_id} name={r.name} url={r.url}
                  language={r.primary_language} initial={r.is_initial_target} />
      ))}
    </>
  );
}
