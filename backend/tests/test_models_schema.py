import json
import subprocess
import sys
from pathlib import Path

from kairo.models import CommandEvidence, TaskPackage, ValidationReport

SCRIPT = Path(__file__).parent.parent / "scripts" / "export_schemas.py"


def test_core_models_produce_json_schema():
    for model in (TaskPackage, ValidationReport, CommandEvidence):
        assert "properties" in model.model_json_schema()


def test_export_script_writes_files(tmp_path):
    subprocess.run([sys.executable, str(SCRIPT), str(tmp_path)], check=True)
    names = {p.name for p in tmp_path.glob("*.schema.json")}
    assert {"task_spec.schema.json", "validation_report.schema.json",
            "command_evidence.schema.json"} <= names
    json.loads((tmp_path / "task_spec.schema.json").read_text())
