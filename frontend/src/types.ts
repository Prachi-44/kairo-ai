// Mirrors backend Pydantic models. Regenerate from ../schemas if the backend changes.
export type Implementation = "implemented" | "scaffolded" | "not_implemented";

export interface ApprovedRepository {
  repo_id: string;
  name: string;
  url: string;
  primary_language: string;
  is_initial_target: boolean;
}
export interface RepositoryRecord {
  repo_id: string;
  url: string;
  local_path: string;
  commit_sha: string;
  cloned_at: string;
}
export interface RepositoryProfile {
  repo_id: string;
  commit_sha: string;
  analyzed_at: string;
  language_file_counts: Record<string, number>;
  language_line_counts: Record<string, number>;
  python_symbols: unknown[];
  test_files: string[];
  parse_errors: string[];
  symbol_extraction_language: string | null;
}
export interface StageInfo {
  stage: string;
  description: string;
  implementation: Implementation;
  notes: string;
}
export interface StageResult {
  stage: string;
  status: "completed" | "failed" | "blocked" | "not_implemented" | "not_run";
  message: string;
}
export interface PipelineRun {
  run_id: string;
  repo_id: string;
  created_at: string;
  results: StageResult[];
  task_ids: string[];
}
export interface TaskSpec {
  task_id: string;
  repo_id: string;
  title: string;
  base_commit: string;
  generated_by: string;
}
export interface HarborStatus {
  spec_status: string;
  required_version_prefix: string;
  cli_available: boolean;
  cli_output: string;
}
export interface Health {
  status: string;
  version: string;
  env: string;
}
