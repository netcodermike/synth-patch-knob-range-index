"""Check the bundled demo and edge cases."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parent


def invoke(*arguments, success=True):
    result = subprocess.run(
        [sys.executable, "-X", "utf8", "app.py", *arguments, "--json"], cwd=ROOT,
        text=True, encoding="utf-8", capture_output=True, timeout=30,
    )
    if success:
        assert result.returncode == 0, result.stderr
        return json.loads(result.stdout)
    assert result.returncode == 2 and "error:" in result.stderr.lower(), result


def rejects(payload):
    with TemporaryDirectory() as directory:
        path = Path(directory) / "invalid.json"
        path.write_text(json.dumps(payload), encoding="utf-8")
        invoke(str(path), success=False)


report = invoke("sample.json")

first, second, third = report["patches"]
assert first["defaulted"] == ["Mix"]
assert first["change_from_default"] == {"Cutoff": -100, "Attack": 0.005}
assert second["issues"] == [{"parameter": "Attack", "kind": "step", "value": 0.027}]
assert [(row["parameter"], row["kind"]) for row in third["issues"]] == [
    ("Drift", "unknown"), ("Cutoff", "range"), ("Mix", "range")]
assert report["parameters"]["Cutoff"] == {"min_used": 900, "max_used": 1840, "span_pct": 11.75, "varies": True}
assert report["parameters"]["Attack"]["span_pct"] == 0.25
assert report["parameters"]["Mix"]["span_pct"] == 15
from app import audit

specs = {"A": {"min": 0, "max": 1, "default": 0.2, "step": 0.1}}
assert audit({"parameters": specs, "patches": []})["parameters"]["A"]["span_pct"] is None
rejects({"parameters": specs, "patches": [{"name": "Bad", "settings": {"A": True}}]})
rejects({"parameters": {"A": {**specs["A"], "default": 0.25}}, "patches": []})

print("Sample and edge cases passed.")
