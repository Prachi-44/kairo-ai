import { useState } from "react";
import Overview from "./components/Overview";
import Pipeline from "./components/Pipeline";
import Repositories from "./components/Repositories";
import Tasks from "./components/Tasks";

const VIEWS = {
  overview: { label: "Overview", el: <Overview /> },
  repositories: { label: "Repositories", el: <Repositories /> },
  pipeline: { label: "Pipeline", el: <Pipeline /> },
  tasks: { label: "Tasks", el: <Tasks /> },
} as const;
type ViewKey = keyof typeof VIEWS;

export default function App() {
  const [view, setView] = useState<ViewKey>("overview");
  return (
    <div className="shell">
      <aside className="rail">
        <div className="brand">
          <span className="brand-name">KAIRO</span>
          <span className="brand-sub">Repository-aware task engineering</span>
        </div>
        <nav aria-label="Primary">
          {(Object.keys(VIEWS) as ViewKey[]).map((k) => (
            <button key={k} className={k === view ? "nav active" : "nav"}
                    aria-current={k === view ? "page" : undefined} onClick={() => setView(k)}>
              {VIEWS[k].label}
            </button>
          ))}
        </nav>
      </aside>
      <main className="content">{VIEWS[view].el}</main>
    </div>
  );
}
