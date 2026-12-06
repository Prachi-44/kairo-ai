"""Structured JUnit XML test-result parser and failure classifier.

Distinguishes genuine test assertion failures from test-discovery errors, missing
dependencies, environment errors, timeouts, and infrastructure failures.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path

from kairo.models import CommandEvidence
from kairo.models.validation import TestCaseOutcome, TestOutcomeKind, TestRunSummary

_DEP_MARKERS = ("ModuleNotFoundError", "ImportError", "No module named ")


def is_pytest_command(argv: list[str]) -> bool:
    if not argv:
        return False
    head = Path(argv[0]).name.lower()
    if head in {"pytest", "pytest.exe", "py.test"}:
        return True
    return len(argv) >= 3 and argv[1] == "-m" and argv[2] == "pytest"


def with_junit_xml(argv: list[str], xml_path: Path) -> list[str]:
    if any(arg.startswith("--junitxml") for arg in argv):
        return list(argv)
    if is_pytest_command(argv):
        return [*argv, f"--junitxml={xml_path}"]
    return list(argv)


def parse_junit_xml(xml_text: str) -> tuple[int, int, int, int, list[TestCaseOutcome]]:
    """Parse JUnit XML content into (total, passed, failed, errors, skipped, cases)."""
    root = ET.fromstring(xml_text)
    suites = [root] if root.tag == "testsuite" else list(root.findall(".//testsuite"))
    cases: list[TestCaseOutcome] = []
    total = failed = errors = skipped = 0

    for suite in suites:
        for tc in suite.findall("testcase"):
            total += 1
            name = tc.attrib.get("name", "unknown")
            classname = tc.attrib.get("classname", "")
            try:
                dur = float(tc.attrib.get("time", "0") or 0)
            except ValueError:
                dur = 0.0
            failure_el = tc.find("failure")
            error_el = tc.find("error")
            skipped_el = tc.find("skipped")
            if failure_el is not None:
                failed += 1
                msg = (failure_el.attrib.get("message") or failure_el.text or "").strip()
                cases.append(
                    TestCaseOutcome(
                        name=name, classname=classname, status="failed",
                        message=msg[:500], duration_sec=dur,
                    )
                )
            elif error_el is not None:
                errors += 1
                msg = (error_el.attrib.get("message") or error_el.text or "").strip()
                cases.append(
                    TestCaseOutcome(
                        name=name, classname=classname, status="error",
                        message=msg[:500], duration_sec=dur,
                    )
                )
            elif skipped_el is not None:
                skipped += 1
                msg = (skipped_el.attrib.get("message") or "").strip()
                cases.append(
                    TestCaseOutcome(
                        name=name, classname=classname, status="skipped",
                        message=msg[:500], duration_sec=dur,
                    )
                )
            else:
                cases.append(
                    TestCaseOutcome(
                        name=name, classname=classname, status="passed", duration_sec=dur,
                    )
                )
    return total, failed, errors, skipped, cases


def classify_test_run(ev: CommandEvidence, xml_path: Path | None = None) -> TestRunSummary:
    """Produce a structured TestRunSummary without relying purely on exit codes."""
    combined = f"{ev.stdout}\n{ev.stderr}"
    if ev.timed_out:
        return TestRunSummary(
            classification="timeout",
            failure_messages=[f"Command timed out after {ev.duration_sec}s"],
        )
    if ev.exit_code is None or "failed to start:" in ev.stderr:
        return TestRunSummary(
            classification="environment_failure",
            failure_messages=[ev.stderr.strip()[:500] or "Process could not start"],
        )

    if xml_path is not None and xml_path.is_file():
        try:
            total, failed, errors, skipped, cases = parse_junit_xml(
                xml_path.read_text(encoding="utf-8", errors="replace")
            )
        except ET.ParseError as exc:
            return TestRunSummary(
                classification="infrastructure_failure",
                failure_messages=[f"Malformed JUnit XML: {exc}"],
            )
        passed = max(total - failed - errors - skipped, 0)
        failures = [f"{c.name}: {c.message}" for c in cases if c.status in {"failed", "error"}]
        classification = _classify_parsed(ev.exit_code, total, passed, failed, errors, combined, failures)
        return TestRunSummary(
            total=total,
            passed=passed,
            failed=failed,
            errors=errors,
            skipped=skipped,
            classification=classification,
            cases=cases,
            failure_messages=failures[:20],
        )

    # Fallback when no JUnit XML exists (e.g. non-pytest runner or early collection failure)
    if any(m in combined for m in _DEP_MARKERS):
        return TestRunSummary(
            classification="dependency_failure",
            failure_messages=[combined.strip()[-500:]],
        )
    if ev.exit_code in (2, 5):
        return TestRunSummary(
            classification="discovery_failure",
            failure_messages=[combined.strip()[-500:] or f"pytest exit code {ev.exit_code}"],
        )
    if ev.exit_code == 0:
        return TestRunSummary(classification="passed")
    return TestRunSummary(
        classification="infrastructure_failure",
        failure_messages=[
            (
                f"Non-zero exit ({ev.exit_code}) without structured JUnit XML; "
                "cannot verify assertion failure."
            )
        ],
    )


def _classify_parsed(
    exit_code: int,
    total: int,
    passed: int,
    failed: int,
    errors: int,
    combined_output: str,
    failures: list[str],
) -> TestOutcomeKind:
    all_text = combined_output + "\n" + "\n".join(failures)
    if exit_code == 0 and failed == 0 and errors == 0 and total > 0:
        return "passed"
    if total == 0 or exit_code == 5:
        if any(m in all_text for m in _DEP_MARKERS):
            return "dependency_failure"
        return "discovery_failure"
    if errors > 0 and failed == 0:
        if any(m in all_text for m in _DEP_MARKERS):
            return "dependency_failure"
        return "discovery_failure"
    if failed > 0:
        return "assertion_failure"
    if exit_code == 2:
        return "discovery_failure"
    return "infrastructure_failure"
