"""The live run state behind the viewer app's Live view (#156)."""
import json
import os
import threading
import time

import appserve
import imagegen
import livestate
from test_appserve import get, server  # noqa: F401 - the app server fixture


def _writer(out_dir, **kw):
    return livestate.Writer(out_dir, {"preset": "draft", "mode": "", "prompt": "a cabin", "run": "2026-12-13/x"},
                            {"3": "sample", "4": "decode"}, 2, ("sample", "decode"), **kw)


def test_writer_tracks_stage_step_and_done(out_dir):
    with _writer(out_dir) as w:
        w.on_event("p1", "executing", {"node": "3"})
        w.on_event("p1", "progress", {"value": 5, "max": 20})
        snap = w.snapshot()
        assert (snap["stage"], snap["step"], snap["steps"], snap["done"]) == ("sample", 5, 20, 0)
        w.on_event("p1", "execution_success", {})
        w.on_event("p2", "executing", {"node": "4"})
        snap = w.snapshot()
        assert (snap["stage"], snap["step"], snap["done"]) == ("decode", None, 1)
        assert [r["run"] for r in livestate.read(out_dir)] == ["2026-12-13/x"]
        w.on_event("p2", "execution_error", {})
        assert w.snapshot()["done"] == 2 and w.snapshot()["stage"] is None
        w.forget("p1")
        assert w.snapshot()["done"] == 1
    assert livestate.read(out_dir) == []  # the file goes with the run


def test_read_drops_stale_runs(out_dir):
    live = out_dir / livestate.DIR
    live.mkdir(parents=True)
    now = time.time()
    (live / "a.json").write_text(json.dumps({"pid": os.getpid(), "updated": now - 100, "run": "stale"}))
    (live / "c.json").write_text("{broken")
    (live / "d.json").write_text(json.dumps({"pid": os.getpid(), "updated": now, "started": 1, "run": "ok"}))
    assert [r["run"] for r in livestate.read(out_dir, now)] == ["ok"]
    assert sorted(p.name for p in live.glob("*.json")) == ["c.json", "d.json"]


def test_generate_shows_up_while_running_and_leaves_nothing(comfy, out_dir):
    comfy.delay = 1.0
    seen = []
    t = threading.Thread(target=lambda: imagegen.generate("a live cabin", "draft", count=1, seed=1))
    t.start()
    for _ in range(40):
        seen = livestate.read(out_dir)
        if seen:
            break
        time.sleep(0.1)
    t.join()
    assert seen and seen[0]["preset"] == "draft" and seen[0]["prompt"].startswith("a live cabin")
    assert seen[0]["count"] == 1 and seen[0]["run"].endswith("-draft-a-live-cabin")
    assert livestate.read(out_dir) == []


def test_api_live(comfy, out_dir, server):  # noqa: F811
    st, _, body = get(server, "/api/live")
    assert st == 200
    data = body
    assert data["runs"] == [] and data["queue"] == {"running": 0, "pending": 0}
    live = out_dir / livestate.DIR
    live.mkdir(parents=True)
    (live / "r.json").write_text(json.dumps({"pid": os.getpid(), "updated": time.time(), "started": time.time() - 5,
                                             "run": "2026-12-13/x", "preset": "klein", "count": 2, "done": 1}))
    data = get(server, "/api/live")[2]
    assert data["runs"][0]["preset"] == "klein" and data["runs"][0]["elapsed"] >= 5
    assert "pid" not in data["runs"][0]


def test_api_live_without_comfy(out_dir, server):  # noqa: F811
    data = get(server, "/api/live")[2]
    assert data["queue"] is None and data["memory"] is None
