"""One foreground development supervisor. No inference unless explicitly enabled."""

import argparse
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import time
from contextlib import suppress
from pathlib import Path
from typing import BinaryIO
from urllib.error import URLError
from urllib.request import urlopen

from dev_processes import CREATE_SUSPENDED, ProcessGroup
from dotenv import dotenv_values
from sqlalchemy.engine import make_url

from sourcethread.ai.settings import load_model_settings
from sourcethread.core.config import load_settings
from sourcethread.indexing.config import IndexSettings

ROOT = Path(__file__).resolve().parents[3]
COMPOSE = ["docker", "compose", "--env-file", "infra/.env", "-f", "infra/compose.yaml"]


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def free_port(host: str, port: int) -> None:
    with socket.socket() as sock:
        try:
            sock.bind((host, port))
        except OSError:
            raise RuntimeError(
                f"Port {port} is occupied. Stop your existing development process first."
            ) from None


def preflight() -> str:
    require(
        sys.platform == "win32",
        "Use dev.ps1 on Windows; manual startup is documented for other environments.",
    )
    for file in ("infra/.env", "apps/backend/.env", "apps/web/.env"):
        require((ROOT / file).is_file(), f"Missing {file}; follow the local setup guide.")
    require(
        not os.environ.get("DOCKER_HOST") or os.environ["DOCKER_HOST"].startswith("npipe://"),
        "Refusing a remote DOCKER_HOST",
    )
    context = subprocess.run(
        ["docker", "context", "inspect"], capture_output=True, text=True, check=True, timeout=15
    )
    endpoint = json.loads(context.stdout)[0]["Endpoints"]["docker"]["Host"]
    require(endpoint.startswith("npipe://"), "Use a local Docker Desktop context")
    configured = subprocess.run(
        [*COMPOSE, "config", "--format", "json"],
        capture_output=True,
        text=True,
        check=True,
        timeout=15,
    )
    compose = json.loads(configured.stdout)
    require(compose["name"] == "sourcethread", "Unexpected Compose project")
    settings, models, indexes = load_settings(), load_model_settings(), IndexSettings()
    db = make_url(settings.database_url.get_secret_value())
    service = compose["services"]["db"]
    require(
        settings.app_env == "development"
        and db.host in {"127.0.0.1", "localhost"}
        and db.database == "sourcethread"
        and db.port == int(service["ports"][0]["published"]),
        "DATABASE_URL must point at this local Compose development database",
    )
    require(
        db.username == service["environment"]["POSTGRES_USER"]
        and db.password == service["environment"]["POSTGRES_PASSWORD"],
        "Backend database credentials and infra/.env do not match",
    )
    require(
        indexes.chroma_port == int(compose["services"]["chroma"]["ports"][0]["published"]),
        "INDEX_CHROMA_PORT must match the Compose Chroma port",
    )
    require(
        models.azure_enabled,
        "Enable/configure Azure in apps/backend/.env before starting paid workers",
    )
    web_env: dict[str, str | None] = {}
    for name in (".env", ".env.development", ".env.local", ".env.development.local"):
        web_env.update(dotenv_values(ROOT / "apps/web" / name))
    api_origin = os.environ.get("API_ORIGIN", web_env.get("API_ORIGIN"))
    require(
        api_origin is not None
        and api_origin.rstrip("/") in {"http://127.0.0.1:8000", "http://localhost:8000"},
        "Frontend API_ORIGIN must point at the local API on port 8000",
    )
    node = shutil.which("node")
    require(node is not None, "Node is missing from PATH")
    require(
        (ROOT / "apps/web/node_modules/next/dist/bin/next").is_file(),
        "Install frontend dependencies first",
    )
    for host in ("127.0.0.1", "localhost"):
        free_port(host, 3000)
        free_port(host, 8000)
    return str(node)


class Supervisor:
    def __init__(self) -> None:
        self.group = ProcessGroup()
        self.processes: dict[str, subprocess.Popen[bytes]] = {}
        self.logs: list[BinaryIO] = []
        self.log_dir = ROOT / ".dev/logs" / time.strftime("%Y%m%d-%H%M%S")
        self.log_dir.mkdir(parents=True, exist_ok=True)

    def start(self, name: str, args: list[str], cwd: Path = ROOT) -> None:
        log = (self.log_dir / f"{name}.log").open("wb")
        self.logs.append(log)
        process = subprocess.Popen(
            args,
            cwd=cwd,
            stdout=log,
            stderr=subprocess.STDOUT,
            creationflags=subprocess.CREATE_NEW_PROCESS_GROUP | CREATE_SUSPENDED,
            env={**os.environ, "PYTHONUNBUFFERED": "1"},
        )
        self.group.add(process)
        self.processes[name] = process
        self.group.resume(process)
        print(f"[dev] Started {name}; log: {self.log_dir / (name + '.log')}", flush=True)

    def check(self) -> None:
        for name, process in self.processes.items():
            code = process.poll()
            require(
                code is None,
                f"{name} exited ({code}). Check its log; all owned processes will stop.",
            )

    def ready(self, url: str) -> None:
        deadline = time.monotonic() + 120
        while time.monotonic() < deadline:
            self.check()
            try:
                with urlopen(url, timeout=3) as response:
                    if response.status == 200:
                        return
            except (URLError, TimeoutError, OSError):
                pass
            time.sleep(0.5)
        raise RuntimeError("Startup readiness timed out. Check API/frontend logs.")

    def close(self) -> None:
        for process in self.processes.values():
            if process.poll() is None:
                with suppress(OSError):
                    process.send_signal(signal.CTRL_BREAK_EVENT)
        deadline = time.monotonic() + 5
        while (
            any(p.poll() is None for p in self.processes.values()) and time.monotonic() < deadline
        ):
            time.sleep(0.1)
        # Also terminates any reload/Next descendants even if their parent already exited.
        self.group.close()
        for process in self.processes.values():
            process.wait(timeout=10)
        for log in self.logs:
            log.close()


def step(label: str, args: list[str], timeout: int = 120) -> None:
    print(f"[dev] {label}", flush=True)
    subprocess.run(args, cwd=ROOT, check=True, timeout=timeout)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--allow-paid-models", action="store_true")
    args = parser.parse_args()
    supervisor: Supervisor | None = None
    try:
        require(args.check or args.allow_paid_models, "Explicit --allow-paid-models is required")
        node = preflight()
        if args.check:
            print(
                "[dev] Configuration and free API/web ports checked; "
                "no services started or model calls made."
            )
            return 0
        step(
            "Starting PostgreSQL and Chroma",
            [*COMPOSE, "up", "-d", "--wait", "--wait-timeout", "60", "db", "chroma"],
        )
        step(
            "Applying development migrations",
            [sys.executable, "-m", "alembic", "-c", "apps/backend/alembic.ini", "upgrade", "head"],
        )
        step("Initializing checkpoints", [sys.executable, "-m", "sourcethread.answers", "setup"])
        supervisor = Supervisor()
        supervisor.start(
            "api",
            [
                sys.executable,
                "-m",
                "uvicorn",
                "sourcethread.main:app",
                "--reload",
                "--reload-dir",
                "apps/backend/src",
                "--host",
                "127.0.0.1",
                "--port",
                "8000",
                "--loop",
                "asyncio:SelectorEventLoop",
                "--no-access-log",
            ],
        )
        supervisor.ready("http://127.0.0.1:8000/api/v1/health/ready")
        supervisor.start(
            "web",
            [
                node,
                "node_modules/next/dist/bin/next",
                "dev",
                "--hostname",
                "localhost",
                "--port",
                "3000",
            ],
            ROOT / "apps/web",
        )
        supervisor.ready("http://localhost:3000")
        print(
            "[dev] Starting paid workers; existing queued work may incur Azure charges.", flush=True
        )
        supervisor.start("ingestion", [sys.executable, "-m", "sourcethread.worker"])
        supervisor.start(
            "indexing",
            [sys.executable, "-m", "sourcethread.indexing", "work", "--allow-paid-embeddings"],
        )
        supervisor.start(
            "answers",
            [sys.executable, "-m", "sourcethread.answers", "work", "--allow-paid-generation"],
        )
        print(
            "[dev] Open http://localhost:3000/collections. "
            "Ctrl+C stops this run's API, web and workers. Storage containers stay running.",
            flush=True,
        )
        while True:
            supervisor.check()
            time.sleep(0.5)
    except KeyboardInterrupt:
        print("\n[dev] Stopping owned processes…", flush=True)
        return 0
    except RuntimeError as error:
        print(f"[dev] {error}", file=sys.stderr)
        return 1
    except Exception as error:
        print(
            f"[dev] Startup failed ({type(error).__name__}); "
            "check local configuration, Docker and logs.",
            file=sys.stderr,
        )
        return 1
    finally:
        if supervisor is not None:
            supervisor.close()


if __name__ == "__main__":
    raise SystemExit(main())
