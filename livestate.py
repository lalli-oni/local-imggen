"""Live run state for the viewer app (#156): what `generate()` is doing right now, as a small file.

ComfyUI only sends a job's progress events to the client that queued it, so the app server cannot watch
runs started by `gen`, the desktop MCP server or the tunnel. Each `generate()` therefore writes
`<output_dir>/.live/<pid>-<n>.json` (a heartbeat every HEARTBEAT seconds, fed by imagegen.Events), and
`GET /api/live` reads them. A file that stopped updating (its process was killed) is ignored and cleaned up; a run that ends removes its file. Stdlib only; nothing here imports imagegen.
"""
from __future__ import annotations

import itertools
import json
import os
import threading
import time
from pathlib import Path

DIR = ".live"
HEARTBEAT = 2.0   # seconds between writes
STALE = 15.0      # a file not touched for this long is a dead run (its process was killed)
_counter = itertools.count(1)


class Writer:
    """Context manager around one generate() run. `on_event` is an Events listener."""

    def __init__(self, output_dir: Path, info: dict, node_stage: dict[str, str], count: int, stage_order=()):
        self.dir = Path(output_dir) / DIR
        self.path = self.dir / f"{os.getpid()}-{next(_counter)}.json"
        self.info = {**info, "count": count, "pid": os.getpid()}
        self.node_stage = node_stage
        self.stage_order = list(stage_order)
        self._lock = threading.Lock()
        self._jobs: dict[str, dict] = {}   # prompt_id -> {node, step, max, ended}
        self._order: list[str] = []
        self._stop = threading.Event()
        self.started = time.time()

    def on_event(self, pid: str, kind: str, data: dict, t: float | None = None) -> None:
        with self._lock:
            job = self._jobs.get(pid)
            if job is None:
                job = self._jobs[pid] = {"node": None, "step": None, "max": None, "ended": False}
                self._order.append(pid)
            if kind == "executing":
                if data.get("node") is None:
                    job["ended"], job["node"], job["step"] = True, None, None
                else:
                    job["node"] = str(data.get("display_node") or data["node"])
                    job["step"] = job["max"] = None
            elif kind in ("execution_success", "execution_error", "execution_interrupted"):
                job["ended"], job["node"], job["step"] = True, None, None
            elif kind == "progress":
                v, m = data.get("value"), data.get("max")
                if isinstance(v, int) and isinstance(m, int) and m > 0:
                    job["step"], job["max"] = v, m

    def forget(self, pid: str) -> None:  # a blank image being rendered again
        with self._lock:
            self._jobs.pop(pid, None)
            if pid in self._order:
                self._order.remove(pid)

    def snapshot(self) -> dict:
        with self._lock:
            done = sum(1 for p in self._order if self._jobs[p]["ended"])
            cur = next((self._jobs[p] for p in self._order if not self._jobs[p]["ended"]
                        and self._jobs[p]["node"] is not None), None)
        stage = self.node_stage.get(cur["node"], "other") if cur else None
        return {**self.info, "started": self.started, "updated": time.time(), "done": done,
                "stage": stage, "step": cur["step"] if cur else None, "steps": cur["max"] if cur else None,
                "stage_order": self.stage_order}

    def _write(self) -> None:
        try:
            self.dir.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.snapshot()))
            os.replace(tmp, self.path)
        except OSError:
            pass  # a view must never stop a run

    def _beat(self) -> None:
        while not self._stop.wait(HEARTBEAT):
            self._write()

    def __enter__(self) -> "Writer":
        self._write()
        threading.Thread(target=self._beat, daemon=True).start()
        return self

    def __exit__(self, *exc) -> None:
        self._stop.set()
        try:
            self.path.unlink()
        except OSError:
            pass


def read(output_dir: Path, now: float | None = None) -> list[dict]:
    """The running generate() runs, oldest first. Dead ones are skipped and their files removed."""
    now = time.time() if now is None else now
    out = []
    for f in sorted((Path(output_dir) / DIR).glob("*.json")):
        try:
            d = json.loads(f.read_text())
        except (OSError, ValueError):
            continue  # being replaced, or broken
        if not isinstance(d, dict):
            continue
        if now - float(d.get("updated") or 0) > STALE:  # only the heartbeat decides: pids may not be shared
            try:
                f.unlink()
            except OSError:
                pass
            continue
        out.append(d)
    return sorted(out, key=lambda d: d.get("started") or 0)
