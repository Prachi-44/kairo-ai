// Mirrors backend Pydantic models in ../schemas.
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

export interface SourceSymbol {
  kind: "function" | "class" | "method";
  name: string;
  qualified_name: string;
  file_path: string;
  line_start: number;
  line_end: number;
  is_public: boolean;
  has_docstring: boolean;
  arg_count: number | null;
}

export interface RepositoryProfile {
  repo_id: string;
  commit_sha: string;
  analyzed_at: string;
  language_file_counts: Record<string, number>;
  language_line_counts: Record<string, number>;
  python_packages: string[];
  python_symbols: SourceSymbol[];
  test_files: string[];
  module_paths: string[];
  directory_summary: Record<string, number>;
  dependencies: string[];
  parse_errors: string[];
  symbol_extraction_language: string | null;
}

export interface Opportunity {
  opportunity_id: string;
  repo_id: string;
  title: string;
  rationale: string;
  category: "new_feature" | "enhancement" | "api_extension";
  target_files: string[];
  source: "llm" | "manual";
  extension_point: string;
  existing_behavior_evidence: string;
  supporting_references: string[];
  related_tests: string[];
  feasibility_notes: string;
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
  base_commit: string;
  opportunity_id?: string | null;
  title: string;
  instruction: string;
  acceptance_criteria: string[];
  target_files: string[];
  generated_by: string;
  created_at: string;
  problem_statement: string;
  existing_behavior: string;
  required_new_behavior: string;
  detailed_requirements: string[];
  technical_constraints: string[];
  edge_cases: string[];
  negative_cases: string[];
  test_expectations: string[];
  complexity: "low" | "medium" | "high" | null;
  feasibility_result: string;
}

export interface CheckResult {
  check_id: string;
  passed: boolean;
  severity: "error" | "warning";
  message: string;
}

export interface QualityReport {
  task_id: string;
  checks: CheckResult[];
  passed: boolean;
  suggestions: string[];
  duplicate_of: string | null;
  scope: string;
}

export interface ReferenceSolution {
  task_id: string;
  patch: string;
  generated_by: string;
  summary: string;
  modified_files: string[];
  unrelated_files: string[];
}

export interface TestTraceabilityEntry {
  requirement: string;
  acceptance_criterion: string;
  test_names: string[];
  category: "feature" | "regression" | "edge_case" | "negative";
}

export interface GeneratedTests {
  task_id: string;
  files: Record<string, string>;
  run_command: string[];
  regression_command: string[];
  traceability: TestTraceabilityEntry[];
  generated_by: string;
}

export interface TaskPackage {
  spec: TaskSpec;
  solution: ReferenceSolution | null;
  tests: GeneratedTests | null;
  fault_patch: string | null;
  fault_description: string;
  environment_dockerfile: string | null;
  workdir: string | null;
}

export interface CommandEvidence {
  argv: string[];
  cwd: string;
  exit_code: number | null;
  stdout: string;
  stderr: string;
  started_at: string;
  duration_sec: number;
  timed_out: boolean;
  output_truncated: boolean;
}

export interface TestCaseOutcome {
  name: string;
  classname: string;
  status: "passed" | "failed" | "error" | "skipped";
  message: string;
  duration_sec: number;
}

export interface TestRunSummary {
  total: number;
  passed: number;
  failed: number;
  errors: number;
  skipped: number;
  classification: string;
  cases: TestCaseOutcome[];
  failure_messages: string[];
}

export interface NegativeValidationResult {
  task_id: string;
  fault_description: string;
  faulty_patch: string;
  tests_executed: number;
  exit_code: number | null;
  outcome_classification: string;
  failed_assertions: string[];
  fault_detected: boolean;
  command_evidence: CommandEvidence | null;
  evidence_id: string | null;
}

export interface ExecutionValidation {
  task_id: string;
  baseline: CommandEvidence | null;
  with_solution: CommandEvidence | null;
  regression: CommandEvidence | null;
  baseline_parsed: TestRunSummary | null;
  solution_parsed: TestRunSummary | null;
  regression_parsed: TestRunSummary | null;
  negative_validation: NegativeValidationResult | null;
  baseline_fails: boolean | null;
  solution_passes: boolean | null;
  regression_passes: boolean | null;
  execution_mode: string;
  passed: boolean;
  notes: string[];
  evidence_ids: string[];
}

export interface HarborValidation {
  task_id: string;
  spec_status: string;
  harbor_version_output: string | null;
  oracle_run: CommandEvidence | null;
  nop_run: CommandEvidence | null;
  passed: boolean | null;
  notes: string[];
}

export interface TaskDecision {
  task_id: string;
  decision: "accepted" | "rejected";
  notes: string;
  decided_at: string;
}

export interface ValidationReport {
  task_id: string;
  quality: QualityReport | null;
  execution: ExecutionValidation | null;
  harbor: HarborValidation | null;
  verdict: "passed" | "failed" | "incomplete";
  generated_at: string;
}

export interface EvidenceRecord {
  evidence_id: string;
  task_id: string;
  stage: string;
  kind: string;
  created_at: string;
  sha256: string;
  relative_path: string;
}

export interface EvidenceEntry {
  record: EvidenceRecord;
  verified: boolean;
}

export interface HarborPackageResult {
  task_id: string;
  task_dir: string;
  lint_ok: boolean;
  findings: Array<{ rule?: string; path?: string; message?: string }>;
}

export interface TaskDetail {
  spec: TaskSpec;
  quality: QualityReport | null;
  package: TaskPackage | null;
  execution: ExecutionValidation | null;
  harbor: HarborValidation | null;
  report: ValidationReport | null;
  decision: TaskDecision | null;
  harbor_dir: string | null;
  evidence: EvidenceEntry[];
}

export interface HarborStatus {
  spec_status: string;
  required_version_prefix: string;
  cli_available: boolean;
  cli_output: string;
  docker_available: boolean;
  docker_output: string;
}

export interface LLMStatus {
  configured: boolean;
  provider: string | null;
  model: string | null;
  message: string;
}

export interface Health {
  status: string;
  version: string;
  env: string;
}
