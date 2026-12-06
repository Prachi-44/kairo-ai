import { useState } from "react";
import EvidenceCenter from "./components/EvidenceCenter";
import Overview from "./components/Overview";
import Repositories from "./components/Repositories";
import TaskDetails from "./components/TaskDetails";
import TaskFactory from "./components/TaskFactory";
import ValidationCenter from "./components/ValidationCenter";

type ViewKey = "overview" | "repositories" | "factory" | "details" | "validation" | "evidence";

const NAV_ITEMS: Array<{ key: ViewKey; label: string }> = [
  { key: "overview", label: "Overview" },
  { key: "repositories", label: "Repository Explorer" },
  { key: "factory", label: "Task Factory" },
  { key: "details", label: "Task Details" },
  { key: "validation", label: "Validation Center" },
  { key: "evidence", label: "Evidence Center" },
];

export default function App() {
  const [view, setView] = useState<ViewKey>("overview");
  const [selectedRepoId, setSelectedRepoId] = useState<string>("click");
  const [selectedTaskId, setSelectedTaskId] = useState<string | null>(null);

  function openTask(taskId: string, targetView: "details" | "validation" | "evidence") {
    setSelectedTaskId(taskId);
    setView(targetView);
  }

  return (
    <div className="shell">
      <aside className="rail">
        <div className="brand">
          <span className="brand-name">KAIRO</span>
          <span className="brand-sub">Repository-Aware AI Task Engineering &amp; Validation Platform</span>
        </div>
        <nav aria-label="Primary">
          {NAV_ITEMS.map((item) => (
            <button
              key={item.key}
              className={item.key === view ? "nav active" : "nav"}
              aria-current={item.key === view ? "page" : undefined}
              onClick={() => setView(item.key)}
            >
              {item.label}
            </button>
          ))}
        </nav>
      </aside>
      <main className="content">
        {view === "overview" && (
          <Overview
            selectedRepoId={selectedRepoId}
            onSelectRepo={setSelectedRepoId}
            onNavigate={(nextView, tid) => {
              if (tid) setSelectedTaskId(tid);
              setView(nextView);
            }}
          />
        )}
        {view === "repositories" && (
          <Repositories selectedRepoId={selectedRepoId} onSelectRepo={setSelectedRepoId} />
        )}
        {view === "factory" && (
          <TaskFactory selectedRepoId={selectedRepoId} onSelectTask={openTask} />
        )}
        {view === "details" && (
          <TaskDetails
            selectedTaskId={selectedTaskId}
            onSelectTaskId={setSelectedTaskId}
            onNavigate={(nextView) => setView(nextView)}
          />
        )}
        {view === "validation" && (
          <ValidationCenter selectedTaskId={selectedTaskId} onSelectTaskId={setSelectedTaskId} />
        )}
        {view === "evidence" && (
          <EvidenceCenter selectedTaskId={selectedTaskId} onSelectTaskId={setSelectedTaskId} />
        )}
      </main>
    </div>
  );
}
