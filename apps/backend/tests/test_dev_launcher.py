"""Safe development process checks; never launch application workers or inference."""

import importlib
import socket
import subprocess
import sys
import time
from ctypes import wintypes
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="Windows development launcher")


def test_occupied_port_is_not_taken_over(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.syspath_prepend(str(SCRIPTS))
    launcher = importlib.import_module("dev")
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        with pytest.raises(RuntimeError, match="occupied"):
            launcher.free_port("127.0.0.1", listener.getsockname()[1])


def test_group_cleanup_terminates_only_owned_descendants(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.syspath_prepend(str(SCRIPTS))
    group = importlib.import_module("dev_processes").ProcessGroup()
    trigger, result = tmp_path / "start", tmp_path / "pid"
    code = """
import subprocess, sys, time
from pathlib import Path
while not Path(sys.argv[1]).exists(): time.sleep(0.02)
child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'])
Path(sys.argv[2]).write_text(str(child.pid))
time.sleep(60)
"""
    parent = subprocess.Popen(
        [sys.executable, "-c", code, str(trigger), str(result)], creationflags=0x4
    )
    unrelated = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    child_handle = None
    try:
        group.add(parent)
        group.resume(parent)
        trigger.write_text("go")
        deadline = time.monotonic() + 10
        while not result.exists() and time.monotonic() < deadline:
            time.sleep(0.02)
        assert result.exists()
        child_handle = group.kernel.OpenProcess(0x100000, False, int(result.read_text()))
        assert child_handle
        wait = group.kernel.WaitForSingleObject
        wait.argtypes = [wintypes.HANDLE, wintypes.DWORD]
        wait.restype = wintypes.DWORD
        group.close()
        parent.wait(timeout=5)
        assert wait(child_handle, 5000) == 0
        assert unrelated.poll() is None
    finally:
        group.close()
        if child_handle:
            group.kernel.CloseHandle(child_handle)
        if parent.poll() is None:
            parent.kill()
        parent.wait(timeout=5)
        unrelated.terminate()
        unrelated.wait(timeout=5)
