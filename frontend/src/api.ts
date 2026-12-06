import type {
  ApprovedRepository,
  EvidenceEntry,
  HarborPackageResult,
  HarborStatus,
  Health,
  LLMStatus,
  Opportunity,
  PipelineRun,
  QualityReport,
  RepositoryProfile,
  RepositoryRecord,
  StageInfo,
  TaskDecision,
  TaskDetail,
  TaskSpec,
  ValidationReport,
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
  llmStatus: () => call<LLMStatus>("/llm/status"),
  harbor: () => call<HarborStatus>("/harbor/status"),
  approved: () => call<ApprovedRepository[]>("/repositories/approved"),
  repository: (id: string) => call<RepositoryRecord>(`/repositories/${id}`),
  clone: (id: string) => post<RepositoryRecord>(`/repositories/${id}/clone`),
  analyze: (id: string) => post<RepositoryProfile>(`/repositories/${id}/analyze`),
  profile: (id: string) => call<RepositoryProfile>(`/repositories/${id}/profile`),
  discover: (id: string, limit = 5) =>
    post<Opportunity[]>(`/repositories/${id}/discover`, { limit }),
  opportunities: (id: string) => call<Opportunity[]>(`/repositories/${id}/opportunities`),
  stages: () => call<StageInfo[]>("/pipeline/stages"),
  runs: () => call<PipelineRun[]>("/pipeline/runs"),
  startRun: (repo_id: string, max_tasks = 1) =>
    post<PipelineRun>("/pipeline/runs", { repo_id, max_tasks }),
  tasks: () => call<TaskSpec[]>("/tasks"),
  taskDetail: (taskId: string) => call<TaskDetail>(`/tasks/${encodeURIComponent(taskId)}`),
  generateTask: (repo_id: string, opportunity_id?: string) =>
    post<TaskDetail>("/tasks/generate", { repo_id, opportunity_id }),
  decideTask: (taskId: string, decision: "accepted" | "rejected", notes = "") =>
    post<TaskDecision>(`/tasks/${encodeURIComponent(taskId)}/decision`, { decision, notes }),
  rerunQuality: (taskId: string) =>
    post<QualityReport>(`/tasks/${encodeURIComponent(taskId)}/quality`),
  packageHarbor: (taskId: string) =>
    post<HarborPackageResult>(`/tasks/${encodeURIComponent(taskId)}/package-harbor`),
  validateTask: (taskId: string) =>
    post<ValidationReport>(`/tasks/${encodeURIComponent(taskId)}/validate`),
  taskEvidence: (taskId: string) =>
    call<EvidenceEntry[]>(`/tasks/${encodeURIComponent(taskId)}/evidence`),
  evidencePayload: (taskId: string, evidenceId: string) =>
    call<{ record: EvidenceEntry["record"]; payload: Record<string, unknown> }>(
      `/tasks/${encodeURIComponent(taskId)}/evidence/${encodeURIComponent(evidenceId)}`
    ),
  reports: () => call<ValidationReport[]>("/evidence/reports"),
  exportReportUrl: (taskId: string, format: "json" | "markdown") =>
    `/api/tasks/${encodeURIComponent(taskId)}/report/export?format=${format}`,
};
