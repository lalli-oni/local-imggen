"""#151: project/character changes through the tunnel sit behind locks only a human on tulu can change."""
import inspect
import json

import pytest

import characters
import projects
import tunlocks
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
    assert tunlocks.unlocked() == {"project": set(), "character": set()}
    lock_path.parent.mkdir(parents=True)
    for junk in ("not json", "[]", '{"project": true}', '{"project": {"fjord": "yes"}}', '{"project": {"fjord": 1}}',
                 '{"project": ["fjord"]}'):
        lock_path.write_text(junk)
        assert not tunlocks.is_unlocked("project", "fjord"), junk


def test_unlock_is_per_name_and_per_kind():
    tunlocks.set_unlocked("character", "tapio", True)
    assert tunlocks.is_unlocked("character", "tapio")
    assert not tunlocks.is_unlocked("character", "tulu") and not tunlocks.is_unlocked("project", "tapio")
    tunlocks.set_unlocked("project", "fjord", True)
    tunlocks.set_unlocked("character", "tapio", False)
    assert tunlocks.is_unlocked("project", "fjord") and not tunlocks.is_unlocked("character", "tapio")
    tunlocks.set_unlocked(None, None, False)
    assert not tunlocks.is_unlocked("project", "fjord")
    with pytest.raises(ValueError):
        tunlocks.set_unlocked("everything", "x", True)


def test_lock_file_inside_output_dir_is_never_trusted(out_dir, monkeypatch):
    monkeypatch.setenv("IMAGEGEN_TUNNEL_LOCKS", str(out_dir / "locks.json"))
    tunlocks.set_unlocked("project", "fjord", True)
    assert not tunlocks.is_unlocked("project", "fjord")


def test_locked_tools_refuse_and_change_nothing(server, tmp_path):  # noqa: F811
    url, _ = server
    assert call(url, "project_new", {"slug": "fjord", "prompt": "a fjord"}, tmp_path)[0]  # creating is open
    assert call(url, "character_new", {"name": "tulu", "description": "a squid"}, tmp_path)[0]
    assert call(url, "project_note", {"slug": "fjord", "text": "hi"}, tmp_path)[0]  # votes and notes too
    ok, text = call(url, "project_update", {"slug": "fjord", "note": "n", "prompt": "x"}, tmp_path)
    assert not ok and "locked" in text and "checkbox" in text
    ok, text = call(url, "character_update", {"name": "tulu", "note": "n", "description": "b"}, tmp_path)
    assert not ok and "locked" in text
    assert projects.load("fjord")["version"] == 1 and characters.load("tulu")["version"] == 1


def test_new_project_with_cast_is_still_locked(server, tmp_path):  # noqa: F811
    url, _ = server
    assert call(url, "character_new", {"name": "tulu", "description": "a squid"}, tmp_path)[0]
    assert call(url, "project_new", {"slug": "fjord", "prompt": "a fjord", "cast": ["tulu"]}, tmp_path)[0]
    assert list(projects.load("fjord")["state"]["cast"]) == ["tulu"]
    ok, text = call(url, "project_new", {"slug": "x", "cast": ["nobody"]}, tmp_path)
    assert not ok and "no character 'nobody'" in text and "known: tulu" in text
    ok, text = call(url, "project_update", {"slug": "fjord", "note": "n", "uncast": ["tulu"]}, tmp_path)
    assert not ok and "locked" in text
    assert list(projects.load("fjord")["state"]["cast"]) == ["tulu"]


def test_unlocking_one_leaves_the_others_locked(server, tmp_path):  # noqa: F811
    """The point of #153: lil tulu stays locked while another character and a project are open."""
    url, _ = server
    call(url, "project_new", {"slug": "fjord", "prompt": "a fjord"}, tmp_path)
    call(url, "project_new", {"slug": "beach", "prompt": "a beach"}, tmp_path)
    call(url, "character_new", {"name": "tulu", "description": "a squid"}, tmp_path)
    call(url, "character_new", {"name": "tapio", "description": "a tapir"}, tmp_path)
    tunlocks.set_unlocked("project", "fjord", True)
    tunlocks.set_unlocked("character", "tapio", True)
    assert call(url, "project_update", {"slug": "fjord", "note": "n", "prompt": "b"}, tmp_path)[0]
    assert not call(url, "project_update", {"slug": "beach", "note": "n", "prompt": "b"}, tmp_path)[0]
    assert call(url, "character_update", {"name": "tapio", "note": "n", "description": "b"}, tmp_path)[0]
    assert not call(url, "character_update", {"name": "tulu", "note": "n", "description": "b"}, tmp_path)[0]
    assert characters.load("tulu")["version"] == 1 and projects.load("beach")["version"] == 1
    # a project and a character with the same name are separate locks
    assert not call(url, "project_update", {"slug": "tapio", "note": "n", "prompt": "b"}, tmp_path)[0]
    tunlocks.set_unlocked("character", "tapio", False)  # unticking applies to the open tunnel at once
    assert not call(url, "character_update", {"name": "tapio", "note": "n", "description": "c"}, tmp_path)[0]


def test_status_tool_shows_unlocked_names_and_no_tool_can_change_them(server, tmp_path):  # noqa: F811
    url, _ = server
    tunlocks.set_unlocked("character", "tapio", True)
    ok, text = call(url, "tunnel_status", {}, tmp_path)
    assert ok and "tapio" in text and "locked" in text
    names = {n for n, _ in tunnel.list_tools(url, TOKEN)}
    assert names == set(tunnel.TOOLS) | {"tunnel_status"}
    assert not any("lock" in n for n in names - {"tunnel_status"})
    assert "project_import" not in names


def test_every_state_changing_tool_is_gated():
    import mcp_server
    gated = {"project_update", "project_promote", "project_keep", "character_update"}
    assert set(tunnel.GATED) == gated
    assert {tunnel.GATED[n][0] for n in gated} == set(tunlocks.KINDS)
    for n in gated:  # the argument that names what is changed really is one of the tool's
        assert tunnel.GATED[n][1] in inspect.signature(getattr(mcp_server, n)).parameters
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


def test_cli_locks_and_lock_all(capsys):
    tunlocks.set_unlocked("project", "fjord", True)
    assert tunnel.main(["locks"]) == 0
    assert "project fjord: unlocked" in capsys.readouterr().out
    with pytest.raises(SystemExit):
        tunnel.main(["unlock", "project", "fjord"])  # unlocking is the viewer app's checkbox only
    assert tunnel.main(["lock"]) == 0
    assert not tunlocks.is_unlocked("project", "fjord")


def test_ticks_survive_the_tunnel_closing(monkeypatch):
    tunlocks.set_unlocked("character", "tapio", True)

    class Srv:
        should_exit = False
        def run(self, sockets): pass  # noqa: E704
    monkeypatch.setattr(tunnel, "make_server", lambda *a, **k: Srv())
    assert tunnel.serve(port=18999, local=True) == 0
    assert tunlocks.is_unlocked("character", "tapio")


def test_a_new_project_or_character_does_not_inherit_a_tick(server, tmp_path):  # noqa: F811
    url, _ = server
    tunlocks.set_unlocked("project", "fjord", True)  # left over from a project that no longer exists
    tunlocks.set_unlocked("character", "tapio", True)
    assert call(url, "project_new", {"slug": "fjord", "prompt": "a fjord"}, tmp_path)[0]
    assert call(url, "character_new", {"name": "tapio", "description": "a tapir"}, tmp_path)[0]
    assert not tunlocks.is_unlocked("project", "fjord") and not tunlocks.is_unlocked("character", "tapio")
    assert not call(url, "project_update", {"slug": "fjord", "note": "n", "prompt": "b"}, tmp_path)[0]
