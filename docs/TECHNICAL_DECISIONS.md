# Technical Decisions

## 1. Provider-Independent HTTP LLM Adapter (`kairo/llm/client.py`)
- Uses `httpx` directly against Gemini (`generateContent` with `x-goog-api-key` header),
  OpenAI / OpenAI-compatible (`chat/completions`), and Anthropic (`v1/messages`) REST APIs.
- Avoids heavy SDK lock-in while supporting retries on `429/5xx` and transport timeouts,
  structured token/latency usage tracking (`LLMUsage`), and strict `NotConfiguredLLMClient`
  setup guidance when environment variables are absent.

## 2. Structured JUnit XML Classification (`kairo/execution/junit.py`)
- Never infers an assertion failure from a non-zero exit code alone.
- Injects `--junitxml=...` for pytest runs and parses test cases to separate `assertion_failure`
  from `discovery_failure` (exit codes 2/5, 0 collected), `dependency_failure` (`ImportError` /
  `ModuleNotFoundError`), `environment_failure`, `timeout`, and `infrastructure_failure`.

## 3. Controlled Negative Validation (`kairo/execution/validator.py`, `docker_executor.py`)
- Validates every task against a separate isolated workspace/container running a controlled
  faulty implementation (`fault_patch` or derived incomplete hunk patch) without ever touching
  the reference solution.
- Requires `classification == "assertion_failure"` and `failed > 0` for `fault_detected=True`.

## 4. Container Isolation Boundary (`kairo/execution/docker_executor.py`)
- Task code runs inside ephemeral `--rm --network=none` containers as non-root `kairo`
  (`--cap-drop=ALL --security-opt=no-new-privileges:true --cpus=2 --memory=2g --pids-limit=256`).
- If Docker daemon is unavailable, `DockerTaskExecutor` raises `ExecutionError` and the
  orchestrator marks `EXECUTION` as `BLOCKED` rather than silently falling back to unsafe host
  execution.

## 5. Harbor 0.25.0 Verification & Honest `provisional` Status (`kairo/harbor/`)
- `harbor==0.25.0` source inspection revealed that `harbor lint` checks `[agent].user`,
  pinned Python dependencies in `environment/Dockerfile`, and `verifier.environment_mode`.
- Coding benchmarks that mutate `/app` require `verifier.environment_mode = "shared"` so
  `/tests/test.sh` evaluates the modified `/app` directory inside the same container.
- `HarborTaskWriter` emits LF (`\n`) line endings on Windows so Linux containers do not fail on
  CRLF shebangs.
- `SPEC_STATUS` remains `"provisional"` until Docker Desktop runs and live `oracle`/`nop`
  executions succeed.
