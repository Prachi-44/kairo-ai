import type {
  ApprovedRepository, Health, HarborStatus, PipelineRun, RepositoryProfile,
  RepositoryRecord, StageInfo, TaskSpec,
} from "./types";

export class ApiError extends Error {
  constructor(public status: number, public code: string, message: string) {
    super(message);
  }
}

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`/api${path}`, {
    headers: { "Content-Type": "application/json" },
    ...init,
  });
  if (!res.ok) {
    let code = "http_error";
    let message = res.statusText;
    try {
      const body = await res.json();
      code = body.error ?? code;
      message = body.message ?? message;
    } catch { /* non-JSON error body */ }
    throw new ApiError(res.status, code, message);
  }
  return res.json() as Promise<T>;
}

const post = <T,>(path: string, body: unknown = {}) =>
  call<T>(path, { method: "POST", body: JSON.stringify(body) });

export const api = {
  health: () => call<Health>("/health"),
  harbor: () => call<HarborStatus>("/harbor/status"),
  approved: () => call<ApprovedRepository[]>("/repositories/approved"),
  repository: (id: string) => call<RepositoryRecord>(`/repositories/${id}`),
  clone: (id: string) => post<RepositoryRecord>(`/repositories/${id}/clone`),
  analyze: (id: string) => post<RepositoryProfile>(`/repositories/${id}/analyze`),
  profile: (id: string) => call<RepositoryProfile>(`/repositories/${id}/profile`),
  stages: () => call<StageInfo[]>("/pipeline/stages"),
  runs: () => call<PipelineRun[]>("/pipeline/runs"),
  startRun: (repo_id: string) => post<PipelineRun>("/pipeline/runs", { repo_id }),
  tasks: () => call<TaskSpec[]>("/tasks"),
};
