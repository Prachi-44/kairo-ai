"""Harbor 0.25.x contract verified against the installed `harbor==0.25.0` package.

CLI, task.toml schema (TaskConfig), task directory layout (TaskPaths), verifier reward
contract (Verifier), oracle/nop agents, and job/trial result models were inspected
directly in `harbor==0.25.0` (see docs/HARBOR_INTEGRATION.md).

SPEC_STATUS remains "provisional" until Docker Desktop is running on the host and a
live `harbor run --agent oracle` + `--agent nop` execution succeeds with recorded outputs.
"""

from __future__ import annotations

SPEC_STATUS = "provisional"
REQUIRED_VERSION_PREFIX = "0.25."

# Task folder layout verified in harbor/models/task/paths.py (v0.25.0)
TASK_TOML = "task.toml"
INSTRUCTION_MD = "instruction.md"
ENVIRONMENT_DOCKERFILE = "environment/Dockerfile"
TESTS_ENTRYPOINT = "tests/test.sh"
SOLUTION_ENTRYPOINT = "solution/solve.sh"

# task.toml verified in harbor/models/task/config.py (TaskConfig, v0.25.0)
TASK_TOML_SCHEMA_VERSION = "1.4"

# Verifier & Agent paths verified in harbor/models/trial/paths.py (EnvironmentPaths, v0.25.0)
VERIFIER_REWARD_PATH = "/logs/verifier/reward.txt"
VERIFIER_REWARD_JSON_PATH = "/logs/verifier/reward.json"
VERIFIER_TESTS_MOUNT = "/tests"
SOLUTION_MOUNT = "/solution"

# CLI invocations verified via `harbor --help`, `harbor run --help`, `harbor lint --help` (v0.25.0)
CLI_VERSION_ARGS = ("--version",)
CLI_LINT_ARGS = ("lint", "--json")
CLI_RUN_ORACLE = ("run", "--agent", "oracle", "--env", "docker", "--quiet", "--yes")
CLI_RUN_NOP = ("run", "--agent", "nop", "--env", "docker", "--quiet", "--yes")

SPEC_SOURCES = (
    "harbor==0.25.0 PyPI distribution (harbor --version -> 0.25.0)",
    "harbor/models/task/config.py (TaskConfig, VerifierConfig, AgentConfig, EnvironmentConfig)",
    "harbor/models/task/paths.py (TaskPaths layout and script discovery)",
    "harbor/models/trial/paths.py (EnvironmentPaths /logs/verifier/reward.{txt,json}, /tests, /solution)",
    "harbor/verifier/verifier.py (Verifier upload/exec/reward parsing)",
    "harbor/models/job/result.py & harbor/models/trial/result.py (JobResult & TrialResult)",
)
