"""training/setup-ai-toolkit.sh (#134) with a stand-in ComfyUI venv (a fake `torch`) and a fake git: nothing is
downloaded, and the original venv must never change."""
import os
import subprocess
import sys

import pytest

from conftest import REPO
from shell_helpers import run_script

SCRIPT = str(REPO / "training" / "setup-ai-toolkit.sh")
FAKE_TORCH = '''__version__ = "2.9.1+rocm7.2.0.fake"
class version:
    hip = "7.2.0"
class cuda:
    @staticmethod
    def is_available():
        return %s
'''
FAKE_GIT = '''#!/bin/sh
echo "git $*" >> "$STUB_LOG"
case "$1" in
  clone) mkdir -p "$3/.git"; echo "# nothing to install" > "$3/requirements.txt" ;;
  -C) [ "$3" = rev-parse ] && echo 0123abc ;;
esac
exit 0
'''


def make_comfy(root, gpu=True, pip=False):
    """A real venv at root/venvs/comfy holding a fake torch (with dist-info, so importlib.metadata knows it)."""
    venv = root / "venvs" / "comfy"
    subprocess.run([sys.executable, "-m", "venv", *([] if pip else ["--without-pip"]), str(venv)], check=True)
    site = next(venv.glob("lib/python*/site-packages"))
    (site / "torch").mkdir()
    (site / "torch" / "__init__.py").write_text(FAKE_TORCH % gpu)
    dist = site / "torch-2.9.1+rocm7.2.0.fake.dist-info"
    dist.mkdir()
    (dist / "METADATA").write_text("Metadata-Version: 2.1\nName: torch\nVersion: 2.9.1+rocm7.2.0.fake\n")
    return venv, site


@pytest.fixture
def env(tmp_path):
    bin_ = tmp_path / "bin"
    bin_.mkdir()
    (bin_ / "git").write_text(FAKE_GIT)
    (bin_ / "git").chmod(0o755)
    home = tmp_path / "user-home"
    home.mkdir()
    return dict(os.environ, PATH=f"{bin_}{os.pathsep}{os.environ['PATH']}", HOME=str(home),
                STUB_LOG=str(tmp_path / "stub.log"), COMFY_VENV=str(tmp_path / "venvs" / "comfy"),
                LORA_VENV=str(tmp_path / "venvs" / "lora-train"), AI_TOOLKIT_DIR=str(tmp_path / "ai-toolkit"))


def test_refuses_without_a_comfy_venv(env):
    r = run_script([SCRIPT, "-y"], env)
    assert r.code == 1 and "not found" in r.out


def test_refuses_when_torch_sees_no_gpu(tmp_path, env):
    make_comfy(tmp_path, gpu=False)
    r = run_script([SCRIPT, "-y"], env)
    assert r.code == 1 and "does not see the GPU" in r.out
    assert not os.path.exists(env["LORA_VENV"])


def test_no_terminal_means_no(tmp_path, env):
    make_comfy(tmp_path)
    r = run_script([SCRIPT], env)
    assert r.code == 1 and "Plan:" in r.out and "Nothing done." in r.out
    assert not os.path.exists(env["LORA_VENV"]) and not os.path.exists(env["AI_TOOLKIT_DIR"])


def test_setup_copies_the_venv_and_leaves_the_original_alone(tmp_path, env):
    venv, site = make_comfy(tmp_path, pip=True)
    before = sorted(p.name for p in site.iterdir())
    r = run_script([SCRIPT, "-y"], env, timeout=120)
    assert r.code == 0, r.out
    assert "torch==2.9.1+rocm7.2.0.fake" in r.out and "ai-toolkit at 0123abc" in r.out and "Done." in r.out
    lora = tmp_path / "venvs" / "lora-train"
    assert (lora / "torch-constraints.txt").read_text().strip() == "torch==2.9.1+rocm7.2.0.fake"
    assert str(venv) not in (lora / "bin" / "activate").read_text()  # the copy's scripts name the copy
    assert sorted(p.name for p in site.iterdir()) == before          # ~/venvs/comfy: untouched
    again = run_script([SCRIPT, "-y"], env, timeout=120)             # safe to re-run: keeps the copy and the clone
    assert again.code == 0 and "keep     " in again.out and "reuse    " in again.out
