"""#114: generate() holds Windows awake through powershell.exe (stubbed here) and lets go afterwards."""
import imagegen


def _awake(stub_calls):
    return [c for c in stub_calls() if c.startswith("powershell.exe") and "SetThreadExecutionState" in c]


def test_holds_once_for_nested_use(monkeypatch, stub_calls):
    monkeypatch.setenv("IMAGEGEN_KEEP_AWAKE", "1")
    with imagegen.keep_awake():
        with imagegen.keep_awake():
            assert imagegen._awake_proc is not None
    assert len(_awake(stub_calls)) == 1 and imagegen._awake_proc is None and imagegen._awake_users == 0


def test_released_on_error(monkeypatch, stub_calls):
    monkeypatch.setenv("IMAGEGEN_KEEP_AWAKE", "1")
    try:
        with imagegen.keep_awake():
            raise KeyboardInterrupt
    except KeyboardInterrupt:
        pass
    assert imagegen._awake_proc is None and imagegen._awake_users == 0


def test_off_switches(monkeypatch, stub_calls):
    with imagegen.keep_awake():  # env 0 from conftest
        pass
    monkeypatch.setenv("IMAGEGEN_KEEP_AWAKE", "1")
    monkeypatch.setattr(imagegen.shutil, "which", lambda n: None)  # not WSL
    with imagegen.keep_awake():
        pass
    assert _awake(stub_calls) == []


def test_generate_is_wrapped(monkeypatch, comfy, stub_calls):
    monkeypatch.setenv("IMAGEGEN_KEEP_AWAKE", "1")
    imagegen.generate("a fox", "draft")
    assert len(_awake(stub_calls)) == 1
