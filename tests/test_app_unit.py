"""The viewer app's plain-TypeScript unit tests (app/src/lib/*.test.ts, #100), run with node's own test runner.

Needs a Node that strips TypeScript types (22.18+): skipped without one, unless IMAGEGEN_REQUIRE_APP=1 (CI).
"""
import os
import shutil
import subprocess
from pathlib import Path

import pytest

APP = Path(__file__).resolve().parent.parent / "app"


def _node_ok() -> bool:
    node = shutil.which("node")
    if not node:
        return False
    v = subprocess.run([node, "-p", "process.versions.node"], capture_output=True, text=True).stdout.strip()
    parts = [int(x) for x in v.split(".")[:2]] if v else [0, 0]
    return parts >= [22, 18]


def test_app_unit_tests():
    if not _node_ok():
        if os.environ.get("IMAGEGEN_REQUIRE_APP") == "1":
            pytest.fail("node 22.18+ needed for the app's unit tests")
        pytest.skip("node 22.18+ not found")
    r = subprocess.run(["node", "--test", "src/lib/filter.test.ts"], cwd=APP, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
