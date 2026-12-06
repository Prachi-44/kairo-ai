"""What KAIRO believes about Harbor 0.25.x, and how well each belief is sourced.

STATUS: PROVISIONAL. Harbor 0.25.0 exists on PyPI. The facts below were read from
secondary and main-branch sources, NOT from the official v0.25.x documentation or a
v0.25.x source tag. Before relying on any of them, Antigravity must check each against
the official specification (see docs/HARBOR_INTEGRATION.md) and then flip
`SPEC_STATUS` to "verified" in the same commit that records the evidence.

Anything not listed here must not be generated.
"""

from __future__ import annotations

SPEC_STATUS = "provisional"
REQUIRED_VERSION_PREFIX = "0.25."

# Task folder layout (seen in NeMo Gym docs describing Harbor task folders, and in the
# IQuestLab/RepoFactory dataset README showing a Harbor 0.25-compatible task).
TASK_TOML = "task.toml"
INSTRUCTION_MD = "instruction.md"
ENVIRONMENT_DOCKERFILE = "environment/Dockerfile"
TESTS_ENTRYPOINT = "tests/test.sh"
SOLUTION_ENTRYPOINT = "solution/solve.sh"

# task.toml: schema_version "1.4" and a [task] table with `name` (harbor-framework/harbor
# main-branch adapter guide; NeMo Gym docs quote schema 1.4). Everything else (resources,
# timeouts, docker_image) is intentionally NOT generated; pass it via `extra_toml` after
# verifying field names.
TASK_TOML_SCHEMA_VERSION = "1.4"

# Verifier contract: test.sh writes a reward number to this path inside the sandbox
# (NeMo Gym docs). UNVERIFIED for Harbor itself.
VERIFIER_REWARD_PATH = "/logs/verifier/reward.txt"
# Harbor uploads tests/ to this path in the sandbox (NeMo Gym docs). UNVERIFIED.
VERIFIER_TESTS_MOUNT = "/tests"

# CLI invocations seen in the RepoFactory README. Output formats are NOT known.
CLI_VERSION_ARGS = ("--version",)
CLI_RUN_ORACLE = ("run", "--agent", "oracle", "--env", "docker")  # plus: --path <task_dir>
CLI_RUN_NOP = ("run", "--agent", "nop", "--env", "docker")  # plus: --path <task_dir>

SPEC_SOURCES = (
    "https://pypi.org/project/harbor/ (release 0.25.0 exists)",
    "https://docs.nvidia.com/nemo/gym/data/task-folders/task-folder-format (secondary)",
    "https://huggingface.co/datasets/IQuestLab/RepoFactory (task layout and CLI usage)",
    "https://raw.githubusercontent.com/harbor-framework/harbor/main/skills/create-adapter/SKILL.md "
    "(main branch, not a v0.25.x tag)",
)
