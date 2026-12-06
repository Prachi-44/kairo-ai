"""Export JSON Schemas for the core data contracts. Pydantic models are the single source
of truth; the files this writes are generated artifacts, never edited by hand.

Usage: python scripts/export_schemas.py [output_dir]   (default: ../schemas)
"""

import json
import sys
from pathlib import Path

from kairo.models import (
    CommandEvidence,
    EvidenceRecord,
    ExecutionValidation,
    GeneratedTests,
    HarborValidation,
    QualityReport,
    ReferenceSolution,
    RepositoryProfile,
    TaskPackage,
    TaskSpec,
    ValidationReport,
)

MODELS = {
    "task_spec": TaskSpec,
    "reference_solution": ReferenceSolution,
    "generated_tests": GeneratedTests,
    "task_package": TaskPackage,
    "repository_profile": RepositoryProfile,
    "quality_report": QualityReport,
    "execution_validation": ExecutionValidation,
    "harbor_validation": HarborValidation,
    "validation_report": ValidationReport,
    "command_evidence": CommandEvidence,
    "evidence_record": EvidenceRecord,
}


def main() -> None:
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent.parent.parent / "schemas"
    out.mkdir(parents=True, exist_ok=True)
    for name, model in MODELS.items():
        (out / f"{name}.schema.json").write_text(
            json.dumps(model.model_json_schema(), indent=2) + "\n", encoding="utf-8"
        )
    print(f"wrote {len(MODELS)} schemas to {out}")


if __name__ == "__main__":
    main()
