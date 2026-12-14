"""#153: which projects and characters a thread may change through `gen tunnel`.

A checkbox per project and per character in the viewer app (`gen app serve`, localhost, a human at the
machine) writes this file; the tunnel reads it on every gated call. Stdlib only, so the app can import it.
Everything is locked unless the file says `{"project": {"slug": true}, "character": {"name": true}}`;
anything unreadable means locked. The file lives outside output_dir (the only place tunnel tools write);
if it ever resolved inside, it is ignored.
"""
import json
import os
import threading
from pathlib import Path

KINDS = ("project", "character")
_write = threading.Lock()  # the app serves each request on its own thread


def lock_file() -> Path:
    return Path(os.environ.get("IMAGEGEN_TUNNEL_LOCKS") or Path.home() / ".config/imagegen/tunnel-locks.json")


def _in_output() -> bool:
    import imagegen
    try:
        return lock_file().resolve().is_relative_to(Path(imagegen.load_config()["output_dir"]).expanduser().resolve())
    except OSError:
        return True


def unlocked() -> dict[str, set[str]]:
    """{kind: names a thread may change now}. Fails closed."""
    out: dict[str, set[str]] = {k: set() for k in KINDS}
    try:
        if _in_output():
            return out
        data = json.loads(lock_file().read_text())
        for kind in KINDS:
            names = data.get(kind) if isinstance(data, dict) else None
            if isinstance(names, dict):
                out[kind] = {str(n) for n, v in names.items() if v is True}
    except (OSError, ValueError, AttributeError):
        pass
    return out


def is_unlocked(kind: str, name: str) -> bool:
    return kind in KINDS and str(name) in unlocked()[kind]


def set_unlocked(kind: str | None, name: str | None, value: bool) -> None:
    """Tick (True) or untick one project/character; kind None locks everything. Human side only."""
    if kind is not None and (kind not in KINDS or not name):
        raise ValueError(f"kind must be one of {KINDS} and name is required")
    with _write:
        data: dict = {k: {} for k in KINDS}
        if kind is not None:
            data = {k: dict.fromkeys(sorted(v), True) for k, v in unlocked().items()}
            if value:
                data[kind][name] = True
            else:
                data[kind].pop(name, None)
        f = lock_file()
        f.parent.mkdir(parents=True, exist_ok=True)
        tmp = f.with_name(f.name + ".tmp")
        tmp.write_text(json.dumps(data))
        os.chmod(tmp, 0o600)
        tmp.replace(f)
