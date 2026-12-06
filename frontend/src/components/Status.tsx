import type { ReactNode } from "react";

const LABEL: Record<string, string> = {
  implemented: "Implemented",
  scaffolded: "Scaffolded",
  not_implemented: "Not implemented",
  completed: "Completed",
  failed: "Failed",
  blocked: "Blocked",
  not_run: "Not run",
  passed: "Passed",
  incomplete: "Incomplete",
  accepted: "Accepted",
  rejected: "Rejected",
  true: "Pass",
  false: "Fail",
};

export function Badge({ kind }: { kind: string }) {
  const norm = kind.toLowerCase();
  return <span className={`badge badge-${norm}`}>{LABEL[norm] ?? kind}</span>;
}

export function Empty({ children }: { children: ReactNode }) {
  return <p className="empty">{children}</p>;
}

export function ErrorNote({ message }: { message: string }) {
  return <p className="error" role="alert">{message}</p>;
}
