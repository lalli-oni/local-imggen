"""#151: project/character changes through the tunnel sit behind locks only a human on tulu can change."""
import json
import time

import pytest

import characters
import projects
import tunnel
from test_tunnel import TOKEN, server  # noqa: F401  (the running tunnel fixture)


@pytest.fixture(autouse=True)
def lock_path(tmp_path, monkeypatch):
    p = tmp_path / "cfg" / "tunnel-locks.json"
    monkeypatch.setenv("IMAGEGEN_TUNNEL_LOCKS", str(p))
    return p


def call(url, tool, args, tmp_path):
    ok, lines = tunnel.call(tool, args, url, TOKEN, tmp_path / "imgs")
    return ok, "\n".join(lines)


def test_locked_by_default_and_fails_closed(lock_path):
    assert tunnel.lock_state() == {"projects": None, "characters": None}
    lock_path.parent.mkdir(parents=True)
    for junk in ("not json", "[]", '{"projects": true}', '{"projects": "9999999999"}',
                 json.dumps({"projects": time.time() - 5})):
        lock_path.write_text(junk)
        assert not tunnel.is_unlocked("projects"), junk


def test_unlock_is_per_lock_and_expires():
    tunnel.set_locks(["projects"], 1)
    assert tunnel.is_unlocked("projects") and not tunnel.is_unlocked("characters")
    assert tunnel.lock_state(time.time() + 61)["projects"] is None
    tunnel.set_locks(list(tunnel.LOCKS), None)
    assert not tunnel.is_unlocked("projects")


def test_lock_file_inside_output_dir_is_never_trusted(out_dir, monkeypatch):
    p = out_dir / "locks.json"
    monkeypatch.setenv("IMAGEGEN_TUNNEL_LOCKS", str(p))
    tunnel.set_locks(["projects", "characters"], 60)
    assert tunnel.lock_state() == {"projects": None, "characters": None}


def test_locked_tools_refuse_and_change_nothing(server, tmp_path):  # noqa: F811
    url, _ = server
    assert call(url, "project_new", {"slug": "fjord", "prompt": "a fjord"}, tmp_path)[0]  # creating is open
    assert call(url, "character_new", {"name": "tulu", "description": "a squid"}, tmp_path)[0]
    assert call(url, "project_note", {"slug": "fjord", "text": "hi"}, tmp_path)[0]  # votes and notes too
    ok, text = call(url, "project_update", {"slug": "fjord", "note": "n", "prompt": "x"}, tmp_path)
    assert not ok and "lock" in text and "gen tunnel unlock projects" in text
    ok, text = call(url, "character_update", {"name": "tulu", "note": "n", "description": "b"}, tmp_path)
    assert not ok and "lock" in text
    assert projects.load("fjord")["version"] == 1 and characters.load("tulu")["version"] == 1


def test_unlock_applies_to_a_running_tunnel_and_only_to_its_lock(server, tmp_path):  # noqa: F811
    url, _ = server
    call(url, "project_new", {"slug": "fjord", "prompt": "a fjord"}, tmp_path)
    call(url, "character_new", {"name": "tulu", "description": "a squid"}, tmp_path)
    tunnel.set_locks(["projects"], 10)
    ok, text = call(url, "project_update", {"slug": "fjord", "note": "n", "prompt": "b"}, tmp_path)
    assert ok, text
    assert projects.load("fjord")["version"] == 2
    ok, _ = call(url, "character_update", {"name": "tulu", "note": "n", "description": "b"}, tmp_path)
    assert not ok
    tunnel.set_locks(list(tunnel.LOCKS), None)
    ok, _ = call(url, "project_update", {"slug": "fjord", "note": "n", "prompt": "c"}, tmp_path)
    assert not ok


def test_characters_unlock_updates(server, tmp_path):  # noqa: F811
    url, _ = server
    call(url, "character_new", {"name": "tulu", "description": "a squid"}, tmp_path)
    tunnel.set_locks(["characters"], 10)
    assert call(url, "character_update", {"name": "tulu", "note": "why", "description": "a blue squid"}, tmp_path)[0]
    assert characters.load("tulu")["version"] == 2


def test_status_tool_shows_locks_and_no_tool_can_change_them(server, tmp_path):  # noqa: F811
    url, _ = server
    ok, text = call(url, "tunnel_status", {}, tmp_path)
    assert ok and "locked" in text
    names = {n for n, _ in tunnel.list_tools(url, TOKEN)}
    assert names == set(tunnel.TOOLS) | {"tunnel_status"}
    assert not any("lock" in n for n in names - {"tunnel_status"})
    assert "project_import" not in names


def test_every_state_changing_tool_is_gated():
    import mcp_server
    gated = {"project_update", "project_promote", "project_keep", "character_update"}
    assert set(tunnel.GATED) == gated
    assert set(tunnel.GATED) <= set(tunnel.TOOLS)
    assert {n for n in tunnel.TOOLS if n.startswith(("project_", "character_"))} - gated == {
        "project_list", "project_get", "project_doc", "character_list", "character_get", "project_new",
        "project_generate", "project_rate", "project_note", "character_new"}
    assert all(hasattr(mcp_server, n) for n in tunnel.TOOLS)


# ---- the new tools take paths and dicts: they stay inside output_dir

def test_refs_and_docs_must_be_inside_output_dir(out_dir, make_image, tmp_path):
    out_dir.mkdir(exist_ok=True)
    outside = make_image("x.png")
    inside = out_dir / "x.png"
    inside.write_bytes(outside.read_bytes())
    doc = out_dir / "notes.md"
    doc.write_text("hi")
    secret = tmp_path / "secret.txt"
    secret.write_text("s")
    assert tunnel.check_args({"refs": {"a": str(inside)}})["refs"]["a"] == str(inside.resolve())
    assert tunnel.check_args({"refs": {"a": {"path": str(inside), "role": "main"}}})["refs"]["a"]["role"] == "main"
    for bad in ({"a": str(outside)}, {"a": {"path": str(outside)}}, {"a": "/etc/passwd"}, {"a": 5}):
        with pytest.raises(ValueError):
            tunnel.check_args({"refs": bad})
    assert tunnel.check_args({"docs": {"n": str(doc), "gone": None}})["docs"]["n"] == str(doc.resolve())
    for bad in (str(secret), str(inside), "/etc/hostname"):
        with pytest.raises(ValueError):
            tunnel.check_args({"docs": {"n": bad}})


def test_image_source_and_images_accept_ids_or_output_images(out_dir, make_image):
    out_dir.mkdir(exist_ok=True)
    inside = out_dir / "x.png"
    inside.write_bytes(make_image("x.png").read_bytes())
    assert tunnel.check_args({"image": "2:3", "images": ["1:1", str(inside)]})["images"][0] == "1:1"
    assert tunnel.check_args({"source": "tulu:main"})["source"] == "tulu:main"
    for args in ({"image": "/etc/passwd"}, {"images": ["1:1", "/etc/passwd"]}, {"source": "../../etc/passwd"},
                 {"image": "tulu:main"}):
        with pytest.raises(ValueError):
            tunnel.check_args(args)


def test_params_and_dicts_are_range_and_size_checked():
    with pytest.raises(ValueError):
        tunnel.check_args({"params": {"width": 100000}})
    with pytest.raises(ValueError):
        tunnel.check_args({"snippets": {"a": "x" * tunnel.MAX_DICT}})
    with pytest.raises(ValueError):
        tunnel.check_args({"refs": ["/etc/passwd"]})
    assert tunnel.check_args({"params": {"width": 1024, "cfg": 5}, "cast": {"tulu": None}})


# ---- the human side

def test_cli_unlock_needs_a_terminal_and_a_yes(monkeypatch, capsys):
    with pytest.raises(SystemExit, match="terminal"):
        tunnel.main(["unlock", "projects"])  # pytest has no tty
    assert not tunnel.is_unlocked("projects")
    monkeypatch.setattr("sys.stdin.isatty", lambda: True, raising=False)
    monkeypatch.setattr("sys.stdout.isatty", lambda: True, raising=False)
    monkeypatch.setattr("builtins.input", lambda _: "n")
    with pytest.raises(SystemExit, match="not unlocked"):
        tunnel.main(["unlock", "all"])
    assert not tunnel.is_unlocked("projects")
    monkeypatch.setattr("builtins.input", lambda _: "y")
    assert tunnel.main(["unlock", "characters", "--min", "5"]) == 0
    assert tunnel.is_unlocked("characters") and not tunnel.is_unlocked("projects")
    assert tunnel.main(["lock"]) == 0
    assert not tunnel.is_unlocked("characters")
    assert tunnel.main(["locks"]) == 0
    assert "LOCKED" in capsys.readouterr().out


def test_closing_the_tunnel_locks_again(tmp_path, monkeypatch, capsys):
    tunnel.set_locks(["projects", "characters"], 60)

    class Srv:
        should_exit = False
        def run(self, sockets): pass  # noqa: E704
    monkeypatch.setattr(tunnel, "make_server", lambda *a, **k: Srv())
    assert tunnel.serve(port=0 or 18999, local=True) == 0
    assert tunnel.lock_state() == {"projects": None, "characters": None}
    assert "Locks" in capsys.readouterr().out


def test_starting_a_tunnel_wipes_an_old_unlock(monkeypatch):
    tunnel.set_locks(["projects"], 600)  # left by a tunnel that was killed

    class Srv:
        should_exit = False
        def run(self, sockets): assert not tunnel.is_unlocked("projects")  # noqa: E704
    monkeypatch.setattr(tunnel, "make_server", lambda *a, **k: Srv())
    assert tunnel.serve(port=18998, local=True) == 0


def test_infinite_unlock_is_ignored(lock_path):
    lock_path.parent.mkdir(parents=True)
    lock_path.write_text('{"projects": Infinity}')
    assert not tunnel.is_unlocked("projects")
