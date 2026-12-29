"""training/run-low-ram.py: wraps ai-toolkit's run.py. A stand-in toolkit here; torch and the real one are not in the test venv."""
import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "training" / "run-low-ram.py"


def run(cwd):
    return subprocess.run([sys.executable, str(SCRIPT), "x.yaml"], cwd=cwd, capture_output=True, text=True, timeout=60)


def make_toolkit(root, batch="TEXT_EMBED_CACHE_BATCH = 16"):
    (root / "toolkit" / "util").mkdir(parents=True)
    (root / "torch.py").write_text("class cuda:\n    is_available = staticmethod(lambda: False)\n")
    (root / "toolkit" / "dataloader_mixins.py").write_text(batch + "\n")
    (root / "toolkit" / "util" / "quantize.py").write_text(
        "def _has_quantizable_linear(block): return True\n"
        "def quantize(model, quantize_device=None): return model\n"
        "def quantize_module(module, qtype): return quantize(module)\n")
    (root / "run.py").write_text(
        "import sys\nimport toolkit.dataloader_mixins as d, toolkit.util.quantize as q\n"
        "def main(): print('args', sys.argv[1:], 'batch', d.TEXT_EMBED_CACHE_BATCH, q.quantize_module('model', 'qfloat8'))\n")
    return root


def test_runs_the_config_patched_and_reports_memory(tmp_path):
    r = run(make_toolkit(tmp_path))
    assert r.returncode == 0, r.stderr
    assert "args ['x.yaml'] batch 2 model" in r.stdout
    assert [l.split(":")[0] for l in r.stdout.splitlines() if l.startswith("[mem]")] == [
        "[mem] before converting str", "[mem] after converting str", "[mem] at the end"]


def test_refuses_outside_ai_toolkit(tmp_path):
    r = run(tmp_path)
    assert r.returncode != 0 and "ai-toolkit folder" in r.stderr


def test_stops_when_ai_toolkit_changed(tmp_path):
    r = run(make_toolkit(tmp_path, batch=""))
    assert r.returncode != 0 and "TEXT_EMBED_CACHE_BATCH" in r.stderr and "args" not in r.stdout
