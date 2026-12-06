"""Per-task Dockerfile and container environment generation."""

from __future__ import annotations

from dataclasses import dataclass

from kairo.exceptions import ExecutionError
from kairo.models import ApprovedRepository, TaskSpec


@dataclass(frozen=True)
class EnvironmentSpec:
    dockerfile: str
    workdir: str
    test_command_prefix: tuple[str, ...]


class EnvironmentGenerator:
    """Generates reproducible, non-root Dockerfiles for approved repositories."""

    def generate(self, spec: TaskSpec, repo: ApprovedRepository) -> EnvironmentSpec:
        if repo.repo_id == "click":
            dockerfile = (
                "FROM python:3.12-slim\n"
                "ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_DISABLE_PIP_VERSION_CHECK=1\n"
                "RUN apt-get update && apt-get install -y --no-install-recommends git ca-certificates "
                "&& rm -rf /var/lib/apt/lists/*\n"
                "RUN pip install --no-cache-dir pytest==8.3.5\n"
                "RUN useradd -m -u 1000 kairo && mkdir -p /app && chown kairo:kairo /app\n"
                "WORKDIR /app\n"
                f"RUN git clone -- {repo.url} /app && git checkout --detach {spec.base_commit} "
                "&& pip install --no-cache-dir --no-deps -e . && chown -R kairo:kairo /app\n"
                "USER kairo\n"
            )
            return EnvironmentSpec(
                dockerfile=dockerfile,
                workdir="/app",
                test_command_prefix=("pytest", "-p", "no:cacheprovider", "-q"),
            )

        if repo.repo_id == "zod":
            dockerfile = (
                "FROM node:22-slim\n"
                "RUN apt-get update && apt-get install -y --no-install-recommends git ca-certificates "
                "&& rm -rf /var/lib/apt/lists/*\n"
                "RUN useradd -m -u 1000 kairo && mkdir -p /app && chown kairo:kairo /app\n"
                "WORKDIR /app\n"
                f"RUN git clone -- {repo.url} /app && git checkout --detach {spec.base_commit} "
                "&& chown -R kairo:kairo /app\n"
                "USER kairo\n"
            )
            return EnvironmentSpec(
                dockerfile=dockerfile,
                workdir="/app",
                test_command_prefix=("npm", "test"),
            )

        if repo.repo_id == "jsoncpp":
            dockerfile = (
                "FROM debian:bookworm-slim\n"
                "RUN apt-get update && apt-get install -y --no-install-recommends "
                "git ca-certificates cmake g++ ninja-build python3 && rm -rf /var/lib/apt/lists/*\n"
                "RUN useradd -m -u 1000 kairo && mkdir -p /app && chown kairo:kairo /app\n"
                "WORKDIR /app\n"
                f"RUN git clone -- {repo.url} /app && git checkout --detach {spec.base_commit} "
                "&& chown -R kairo:kairo /app\n"
                "USER kairo\n"
            )
            return EnvironmentSpec(
                dockerfile=dockerfile,
                workdir="/app",
                test_command_prefix=("ctest", "--output-on-failure"),
            )

        raise ExecutionError(f"Unsupported repository for environment generation: {repo.repo_id}")

    def generate_local_context_dockerfile(self, repo_id: str) -> str:
        """Dockerfile used by DockerTaskExecutor with a local checkout copy as build context."""
        if repo_id == "click":
            return (
                "FROM python:3.12-slim\n"
                "ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_DISABLE_PIP_VERSION_CHECK=1\n"
                "RUN apt-get update && apt-get install -y --no-install-recommends git "
                "&& rm -rf /var/lib/apt/lists/*\n"
                "RUN pip install --no-cache-dir pytest==8.3.5\n"
                "RUN useradd -m -u 1000 kairo && mkdir -p /app && chown kairo:kairo /app\n"
                "WORKDIR /app\n"
                "COPY --chown=kairo:kairo repo/ /app/\n"
                "RUN pip install --no-cache-dir --no-deps -e .\n"
                "USER kairo\n"
            )
        raise ExecutionError(f"Local-context Docker execution not yet supported for {repo_id}")
