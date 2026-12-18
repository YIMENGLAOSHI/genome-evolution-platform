import json
import sys

from genome_evolution.workflows.provenance_runner import run_external_tool


def test_tool_runner_records_command_and_input_hash(tmp_path):
    inp = tmp_path / "input.txt"
    inp.write_text("fixture\n")
    out = tmp_path / "run"
    result = run_external_tool(
        [sys.executable, "-c", "print('hello')"],
        run_dir=out,
        input_files=[inp],
        software_id="python",
        software_version=sys.version.split()[0],
    )
    assert result["exit_code"] == 0
    assert result["shell_used"] is False
    assert result["inputs"][0]["sha256"]
    saved = json.loads((out / "run_manifest.json").read_text())
    assert saved["stdout_sha256"]
    assert (out / "stdout.txt").read_text().strip() == "hello"


def test_tool_runner_refuses_missing_input(tmp_path):
    try:
        run_external_tool(
            [sys.executable, "-c", "pass"],
            run_dir=tmp_path / "bad",
            input_files=[tmp_path / "missing"],
        )
    except FileNotFoundError:
        pass
    else:
        raise AssertionError("missing input should fail")
