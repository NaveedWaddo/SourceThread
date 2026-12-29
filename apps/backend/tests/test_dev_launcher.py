"""Safe development process checks; never launch application workers or inference."""

import importlib
import json
import shutil
import socket
import subprocess
import sys
import time
import tomllib
from ctypes import wintypes
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="Windows development launcher")


@pytest.mark.parametrize(
    ("service", "flags"),
    [
        ("frontend", ""),
        ("backend", ""),
        ("frontend", "-Check"),
        ("backend", "-Check"),
        ("all", ""),
        ("all", "-AllowPaidModels"),
    ],
)
def test_powershell_dispatch_without_starting_services(
    service: str, flags: str, tmp_path: Path
) -> None:
    root = SCRIPTS.parents[2]
    package = json.loads((root / "apps/web/package.json").read_text())
    manifest = tomllib.loads((root / "apps/backend/pyproject.toml").read_text())
    uv_version = manifest["tool"]["uv"]["required-version"].removeprefix("==")
    script_path = str(root / "dev.ps1").replace("'", "''")
    # PowerShell functions take precedence over native executables. Every command is
    # captured; no install, Docker, app or worker command reaches the host tools.
    script = f"""
$ErrorActionPreference = 'Stop'
$trace = [System.Collections.Generic.List[string]]::new()
function node {{
    $trace.Add('node ' + ($args -join ' ')); $global:LASTEXITCODE = 0
    if ($args[0] -eq '--version') {{ 'v{package["engines"]["node"]}' }}
    else {{ throw 'Unexpected node invocation' }}
}}
function pnpm {{
    $trace.Add('pnpm ' + ($args -join ' ')); $global:LASTEXITCODE = 0
    if ($args[0] -eq '--version') {{ '{package["engines"]["pnpm"]}' }}
}}
function uv {{
    $trace.Add('uv ' + ($args -join ' ')); $global:LASTEXITCODE = 0
    if ($args[0] -eq '--version') {{ 'uv {uv_version}' }}
}}
function docker {{ throw 'No Docker calls allowed in this dispatch test' }}
$beforePath = $env:PATH
$beforeLocation = (Get-Location).Path
try {{ & '{script_path}' -Service {service} {flags} }}
finally {{
    if ($env:PATH -ne $beforePath -or (Get-Location).Path -ne $beforeLocation) {{
        throw 'Launcher did not restore the terminal environment'
    }}
}}
Write-Output ('TRACE:' + (ConvertTo-Json -InputObject @($trace) -Compress))
"""
    shell = shutil.which("pwsh") or shutil.which("powershell")
    assert shell
    result = subprocess.run(
        [shell, "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=30,
    )
    if service == "all" and not flags:
        assert result.returncode != 0 and "-AllowPaidModels" in result.stderr
        return
    assert result.returncode == 0, result.stderr
    calls = json.loads(
        next(line[6:] for line in result.stdout.splitlines() if line.startswith("TRACE:"))
    )
    versions = [call for call in calls if call.endswith("--version")]
    commands = [call for call in calls if call not in versions]
    if service == "frontend":
        assert versions == ["node --version", "pnpm --version"]
        assert commands == (
            []
            if flags
            else ["pnpm --dir apps/web install --frozen-lockfile", "pnpm --dir apps/web dev"]
        )
    elif service == "backend":
        assert versions == ["uv --version"]
        if flags:
            assert commands == []
        else:
            assert commands[0] == "uv sync --project apps/backend --locked"
            assert len(commands) == 2 and "--locked uvicorn sourcethread.main:app" in commands[1]
            assert "--loop asyncio:SelectorEventLoop" in commands[1]
    else:
        assert commands == [
            "uv sync --project apps/backend --locked",
            "pnpm --dir apps/web install --frozen-lockfile",
            "uv run --project apps/backend --locked python "
            "apps/backend/scripts/dev.py --allow-paid-models",
        ]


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
