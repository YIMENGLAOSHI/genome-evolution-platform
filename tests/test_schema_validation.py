import json
from pathlib import Path

from jsonschema import Draft202012Validator

from genome_evolution.ingestion.normalize import normalize_gene_record

ROOT = Path(__file__).resolve().parents[1]


def test_all_schemas_are_valid_draft_2020_12():
    schemas = list((ROOT / "schemas").glob("*.schema.json"))
    records = set(
        json.loads((ROOT / "schemas/SCHEMA_VERSIONS.json").read_text(encoding="utf-8"))["records"]
    )
    assert {path.name for path in schemas} == records
    for path in schemas:
        Draft202012Validator.check_schema(json.loads(path.read_text(encoding="utf-8")))


def test_normalized_gene_fixtures_validate_against_schema():
    schema = json.loads((ROOT / "schemas/gene_instance.schema.json").read_text(encoding="utf-8"))
    validator = Draft202012Validator(schema)
    lines = (ROOT / "examples/genes.synthetic.jsonl").read_text(encoding="utf-8").splitlines()
    assert lines
    for line in lines:
        normalized = normalize_gene_record(json.loads(line))
        validator.validate(normalized)


def test_cli_schema_validates_normalized_gene_jsonl(tmp_path):
    import subprocess
    import sys

    raw = (ROOT / "examples/genes.synthetic.jsonl").read_text(encoding="utf-8").splitlines()
    normalized = []
    from genome_evolution.ingestion.normalize import normalize_gene_record

    for line in raw:
        normalized.append(json.dumps(normalize_gene_record(json.loads(line))))
    path = tmp_path / "genes.jsonl"
    path.write_text("\n".join(normalized) + "\n", encoding="utf-8")
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "genome_evolution.cli",
            "validate-jsonl",
            str(path),
            "--schema",
            str(ROOT / "schemas/gene_instance.schema.json"),
        ],
        cwd=ROOT,
        env={**__import__("os").environ, "PYTHONPATH": str(ROOT / "src")},
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
    assert '"valid": true' in result.stdout
