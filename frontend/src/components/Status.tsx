import type { ReactNode } from "react";
import type { Implementation, StageResult } from "../types";

const LABEL: Record<string, string> = {
  implemented: "Implemented",
  scaffolded: "Scaffolded",
  not_implemented: "Not implemented",
  completed: "Completed",
  failed: "Failed",
  blocked: "Blocked",
  not_run: "Not run",
};

export function Badge({ kind }: { kind: Implementation | StageResult["status"] }) {
  return <span className={`badge badge-${kind}`}>{LABEL[kind] ?? kind}</span>;
}

export function Empty({ children }: { children: ReactNode }) {
  return <p className="empty">{children}</p>;
}

export function ErrorNote({ message }: { message: string }) {
  return <p className="error" role="alert">{message}</p>;
}
