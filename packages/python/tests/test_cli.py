import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

FIXTURE = Path(__file__).resolve().parents[3] / "fixtures" / "cli.json"
CASES = json.loads(FIXTURE.read_text(encoding="utf-8"))["cases"]


@pytest.mark.parametrize("case", CASES, ids=[case["id"] for case in CASES])
def test_cli(case: dict[str, Any]) -> None:
    result = subprocess.run(
        [sys.executable, "-m", "safechunk", *case["args"]],
        input=case["stdin"].encode("utf-8"),
        capture_output=True,
    )
    assert result.returncode == (2 if case.get("error") else 0), result.stderr
    assert result.stdout.decode("utf-8") == case.get("stdout", "")
    assert bool(result.stderr) == bool(case.get("error"))
