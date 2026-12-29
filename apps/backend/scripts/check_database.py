"""Real PostgreSQL checks in a disposable database owned by this invocation.

No arbitrary DATABASE_URL is accepted. Resolve only the local Compose service.
Use --restart-service to additionally verify a real outage and volume persistence.
"""

import argparse
import asyncio
import io
import json
import logging
import os
import subprocess
import sys
import traceback
from pathlib import Path
from time import monotonic
from unittest.mock import patch
from uuid import uuid4

from check_answers import check_answers
from check_conversations import check_conversations
from check_indexing import check_indexing
from check_question_admission import check_questions
from check_reports import check_reports
from check_retrieval_live import check_retrieval_live
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL, Engine
from sqlalchemy.pool import NullPool

from sourcethread.ai.settings import ModelSettings, load_model_settings
from sourcethread.application import create_app
from sourcethread.core.config import Settings
from sourcethread.core.request_logging import RequestFormatter
from sourcethread.db.runtime import CONNECT_ARGS
from sourcethread.db.schema import expected_revision
from sourcethread.web_import import ImportProblem
from sourcethread.worker import Claim, claim_next, finish, process_one

BACKEND = Path(__file__).resolve().parents[1]
ROOT = BACKEND.parents[1]
COMPOSE = [
    "docker",
    "compose",
    "--env-file",
    str(ROOT / "infra/.env"),
    "-f",
    str(ROOT / "infra/compose.yaml"),
]


class CheckFailure(RuntimeError):
    """Only messages authored by this script are safe to display."""


def require(condition: bool, message: str) -> None:
    if not condition:
        raise CheckFailure(message)


def command(
    args: list[str], *, env: dict[str, str] | None = None
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        args,
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )


def docker(*args: str) -> str:
    result = command(["docker", *args])
    require(result.returncode == 0, "Docker command failed; check the local engine and service.")
    return result.stdout


def compose(*args: str) -> str:
    result = command([*COMPOSE, *args])
    require(
        result.returncode == 0, "Compose command failed; check infra/.env and the local service."
    )
    return result.stdout


def local_database_url() -> URL:
    host_override = os.environ.get("DOCKER_HOST", "")
    require(
        not host_override or host_override.startswith(("npipe://", "unix://")),
        "Refusing a non-local DOCKER_HOST override.",
    )
    context_name = docker("context", "show").strip()
    context = json.loads(docker("context", "inspect", context_name))[0]
    endpoint = context["Endpoints"]["docker"]["Host"]
    require(endpoint.startswith(("npipe://", "unix://")), "Refusing a non-local Docker context.")
    config = json.loads(compose("config", "--format", "json"))
    service = config["services"]["db"]
    require(config["name"] == "sourcethread", "Unexpected Compose project.")
    container_id = compose("ps", "-q", "db").strip()
    require(
        bool(container_id) and "\n" not in container_id,
        "Start the single project db service first.",
    )
    container = json.loads(docker("inspect", container_id))[0]
    labels = container["Config"]["Labels"]
    require(
        labels.get("com.docker.compose.project") == "sourcethread"
        and labels.get("com.docker.compose.service") == "db",
        "Refusing an unrelated database container.",
    )
    require(
        container["State"].get("Health", {}).get("Status") == "healthy", "Database is not healthy."
    )
    bindings = container["NetworkSettings"]["Ports"]["5432/tcp"]
    require(
        len(bindings) == 1 and bindings[0]["HostIp"] == "127.0.0.1", "Expected loopback binding."
    )
    environment = service["environment"]
    actual = dict(entry.split("=", 1) for entry in container["Config"]["Env"] if "=" in entry)
    for key in ("POSTGRES_DB", "POSTGRES_USER", "POSTGRES_PASSWORD"):
        require(
            environment[key] == actual.get(key),
            "Compose credentials differ from the running container.",
        )
    require(environment["POSTGRES_DB"] == "sourcethread", "Unexpected development database name.")
    return URL.create(
        "postgresql+psycopg",
        username=environment["POSTGRES_USER"],
        password=environment["POSTGRES_PASSWORD"],
        host="127.0.0.1",
        port=int(bindings[0]["HostPort"]),
        database="postgres",
    )


def migration(args: list[str], env: dict[str, str], *, succeeds: bool = True) -> str:
    result = command(
        [sys.executable, "-m", "alembic", "-c", str(BACKEND / "alembic.ini"), *args], env=env
    )
    require((result.returncode == 0) == succeeds, f"Unexpected migration outcome: {args[0]}.")
    return result.stdout + result.stderr


def check_readiness(client: TestClient, schema: str | None, *, unavailable: bool = False) -> None:
    response = client.get("/api/v1/health/ready")
    expected: dict[str, str] = {"database": "unavailable" if unavailable else "ok"}
    if schema is not None:
        expected["schema"] = schema
    require(
        response.status_code == (200 if schema == "ok" else 503),
        "Unexpected readiness HTTP status.",
    )
    require(response.json()["checks"] == expected, "Unexpected readiness diagnostics.")
    require(bool(response.headers.get("x-request-id")), "Missing request ID.")
    require(response.headers.get("cache-control") == "no-store", "Readiness must not be cached.")
    require(
        client.get("/api/v1/health/live").status_code == 200, "Liveness depends on the database."
    )


def check_text_upload(client: TestClient, target: Engine) -> None:
    def user_headers() -> dict[str, str]:
        credentials = {"username": uuid4().hex, "password": uuid4().hex}
        require(
            client.post("/api/v1/auth/register", json=credentials).status_code == 201,
            "Signup failed",
        )
        grant = client.post("/api/v1/auth/login", json=credentials)
        require(grant.status_code == 200, "Login failed")
        return {"Authorization": "Bearer " + grant.json()["token"]}

    owner, other = user_headers(), user_headers()
    collection = client.post("/api/v1/collections", headers=owner, json={"name": "Upload check"})
    require(collection.status_code == 201, "Collection setup failed")
    path = f"/api/v1/collections/{collection.json()['id']}/sources"
    headers = {"Content-Type": "text/plain", "X-Filename": "notes.txt"}
    data = b"Line one\r\nLine two"
    uploaded = client.post(path, headers=owner | headers, content=data)
    require(uploaded.status_code == 201, "Upload failed")
    retry = client.post(path, headers=owner | headers, content=data)
    require(
        retry.status_code == 200 and retry.json() == uploaded.json(), "Retry duplicated a source"
    )
    require(client.get(path, headers=other).status_code == 404, "Foreign collection listed")
    require(
        client.post(path, headers=other | headers, content=data).status_code == 404,
        "Foreign upload admitted",
    )
    require(
        client.post(path, headers=owner | headers, content=b"x" * 262145).status_code == 413,
        "Size cap failed",
    )
    require(
        client.post(path, headers=owner | headers, content=b"\xff").status_code == 422,
        "Invalid UTF-8 admitted",
    )
    listing = client.get(path, headers=owner).json()["items"]
    require(
        listing == [uploaded.json()] and listing[0]["status"] == "queued",
        "Incorrect source listing",
    )
    with target.connect() as connection:
        stored = connection.scalar(
            text("SELECT content FROM app.sources WHERE id=:id"), {"id": uploaded.json()["id"]}
        )
        require(stored == data, "Uploaded bytes changed")

    # Simulate a worker stopping after its claim commits. No real timeout or process kill.
    abandoned = claim_next(target)
    assert isinstance(abandoned, Claim)
    require(claim_next(target) is None, "Active lease was claimed twice")
    require(
        client.get(path, headers=owner).json()["items"][0]["status"] == "processing",
        "Claim not visible to owner",
    )
    with target.begin() as connection:
        connection.execute(
            text("UPDATE app.sources SET lease_until=now() WHERE id=:id"),
            {"id": abandoned.source_id},
        )
    require(process_one(target), "Expired lease was not recovered")
    require(not finish(target, abandoned, []), "Stale worker overwrote completed work")
    with target.connect() as connection:
        passage = connection.execute(
            text(
                "SELECT body,start_byte,end_byte,start_line,end_line "
                "FROM app.passages WHERE source_id=:id"
            ),
            {"id": abandoned.source_id},
        ).one()
        require(
            passage.body == data[passage.start_byte : passage.end_byte].decode()
            and (passage.start_line, passage.end_line) == (1, 2),
            "Passage citation mismatch",
        )
    replay = client.post(path, headers=owner | headers, content=data)
    require(
        replay.status_code == 200
        and replay.json()["status"] == "ready"
        and replay.json()["passage_count"] == 1,
        "Duplicate upload reset completed work",
    )
    require(not process_one(target), "Finished work was claimed again")

    search = path.removesuffix("/sources") + "/search"
    terms = {"query": " TWO one "}
    response = client.post(search, headers=owner, json=terms)
    require(response.status_code == 200, "Owner search failed")
    hits = response.json()["items"]
    require(len(hits) == 1, "Expected one matching passage")
    hit = hits[0]
    require(
        hit["source_id"] == uploaded.json()["id"]
        and hit["filename"] == "notes.txt"
        and (hit["start_line"], hit["end_line"]) == (1, 2)
        and data[hit["start_byte"] : hit["end_byte"]].decode() == hit["body"],
        "Search citation does not resolve to the original text",
    )
    require(client.post(search, headers=other, json=terms).status_code == 404, "Foreign search")
    require(client.post(search, json=terms).status_code == 401, "Anonymous search")
    require(
        client.post(search, headers=owner, json={"query": "one missing"}).json() == {"items": []},
        "Search returned a partial match",
    )
    require(
        client.post(search, headers=owner, json={"query": "!"}).status_code == 422,
        "Search admitted an empty set of terms",
    )
    empty = client.post("/api/v1/collections", headers=owner, json={"name": "Empty"})
    empty_search = f"/api/v1/collections/{empty.json()['id']}/search"
    require(
        client.post(empty_search, headers=owner, json=terms).json() == {"items": []},
        "Passages crossed a collection boundary",
    )

    failed = client.post(
        path, headers=owner | {**headers, "X-Filename": "invalid.txt"}, content=data
    )
    require(failed.status_code == 201, "Failure fixture setup failed")
    with target.begin() as connection:
        connection.execute(
            text("UPDATE app.sources SET sha256=repeat('0',64) WHERE id=:id"),
            {"id": failed.json()["id"]},
        )
    require(process_one(target), "Invalid source was not processed")
    rows = client.get(path, headers=owner).json()["items"]
    require(
        any(row["id"] == failed.json()["id"] and row["status"] == "failed" for row in rows),
        "Integrity failure was not visible",
    )
    check_imports(client, target, path, owner, other)


def check_imports(
    client: TestClient, target: Engine, path: str, owner: dict[str, str], other: dict[str, str]
) -> None:
    def matches(term: str) -> list[dict[str, object]]:
        result: list[dict[str, object]] = client.post(
            path.removesuffix("/sources") + "/search", headers=owner, json={"query": term}
        ).json()["items"]
        return result

    pdf = client.post(
        path,
        headers=owner | {"X-Filename": "guide.pdf", "Content-Type": "application/pdf"},
        content=(BACKEND / "tests/fixtures/two-pages.pdf").read_bytes(),
    )
    require(pdf.status_code == 201 and process_one(target), "PDF ingestion failed")
    require([hit["page_number"] for hit in matches("kestrel")] == [2], "Incorrect PDF citation")
    url = "https://example.org/article"
    created = client.post(path + "/web", headers=owner, json={"url": url})
    require(created.status_code == 201, "URL import failed")
    item = path + "/" + created.json()["id"]
    require(
        client.post(path + "/web", headers=owner, json={"url": url}).status_code == 200,
        "Duplicate URL queued twice",
    )
    for action in ("retry", "refresh"):
        require(
            client.post(item + "/" + action, headers=other).status_code == 404, "Foreign update"
        )
    require(client.delete(item, headers=other).status_code == 404, "Foreign delete")
    with patch("sourcethread.worker.read_document", return_value=(["albatross"], url)):
        require(process_one(target), "Web worker did not claim source")
    require(matches("albatross")[0]["citation_url"] == url, "Web citation mismatch")
    require(client.post(item + "/refresh", headers=owner).status_code == 200, "Refresh failed")
    with patch("sourcethread.worker.read_document", side_effect=ImportProblem("Page unavailable.")):
        process_one(target)
    require(len(matches("albatross")) == 1, "Failed refresh lost active snapshot")
    require(client.post(item + "/retry", headers=owner).status_code == 200, "Retry failed")
    with patch("sourcethread.worker.read_document", return_value=(["starling"], url)):
        process_one(target)
    require(
        not matches("albatross") and len(matches("starling")) == 1, "Snapshot replacement failed"
    )
    client.post(item + "/refresh", headers=owner)
    stale = claim_next(target)
    assert isinstance(stale, Claim)
    require(client.delete(item, headers=owner).status_code == 204, "Delete failed")
    require(not finish(target, stale, []) and not matches("starling"), "Deleted source resurfaced")


def verify(
    target: Engine,
    url: URL,
    *,
    restart_service: bool,
    questions_only: bool = False,
    indexing_only: bool = False,
    live_retrieval: bool = False,
    answers_only: bool = False,
    reports_only: bool = False,
    live_answers: bool = False,
    live_conversations: bool = False,
) -> None:
    env = {
        **os.environ,
        "DATABASE_URL": url.render_as_string(hide_password=False),
        "APP_ENV": "test",
    }
    settings = Settings(database_url=env["DATABASE_URL"], app_env="test", _env_file=None)
    log_output = io.StringIO()
    logger = logging.Logger("database.check", logging.INFO)
    handler = logging.StreamHandler(log_output)
    handler.setFormatter(RequestFormatter())
    logger.addHandler(handler)
    app = create_app(settings, request_logger=logger)
    # Model-menu/admission checks are offline; real provider configuration is used only
    # by the explicitly billable verification modes.
    model_settings = (
        load_model_settings()
        if (live_answers or live_conversations or live_retrieval)
        else ModelSettings(
            _env_file=None,
            azure_enabled=True,
            azure_base_url="https://synthetic.openai.azure.com/openai/v1/",
            azure_api_key="synthetic-key",
            bedrock_enabled=True,
        )
    )
    with (
        patch("sourcethread.api.models.load_model_settings", return_value=model_settings),
        TestClient(app, backend_options={"loop_factory": asyncio.SelectorEventLoop}) as client,
    ):
        if reports_only:
            migration(["upgrade", "head"], env)
            migration(["check"], env)
            migration(["downgrade", "0013_question_cancellation"], env)
            migration(["upgrade", "head"], env)
            check_reports(client, target)
            migration(["downgrade", "0013_question_cancellation"], env, succeeds=False)
            migration(["check"], env)
            return
        if answers_only or live_answers or live_conversations:
            print("[database] Answer execution in a disposable database", flush=True)
            migration(["upgrade", "head"], env)
            migration(["check"], env)
            migration(["downgrade", "0010_hybrid_indexing"], env)
            migration(["upgrade", "head"], env)
            # Additional offline recovery cases each make a distinct admitted question.
            if answers_only and not (live_answers or live_conversations):
                settings.daily_question_limit = 50  # includes the offline memory cases
            check_answers(
                client,
                target,
                live=live_answers or live_conversations,
                followups=live_conversations,
            )
            if answers_only and not (live_answers or live_conversations):
                migration(["downgrade", "0012_conversations"], env, succeeds=False)
                migration(["check"], env)
            return
        if live_retrieval:
            print(
                "[database] Disposable sample: one indexing and three query embedding calls",
                flush=True,
            )
            migration(["upgrade", "head"], env)
            check_retrieval_live(client, target)
            return
        if indexing_only:
            print(
                "[database] Indexing migration, leases, publication, reuse and cleanup", flush=True
            )
            migration(["upgrade", "head"], env)
            migration(["check"], env)
            migration(["downgrade", "0009_question_admission"], env)
            migration(["upgrade", "head"], env)
            check_indexing(client, target)
            print("[database] Indexing contracts passed with synthetic embeddings only.")
            return
        if questions_only:
            migration(["upgrade", "head"], env)
            migration(["check"], env)
            migration(["downgrade", "0008_source_imports"], env)
            migration(["upgrade", "0011_answer_execution"], env)
            legacy = uuid4()
            with target.begin() as db:
                db.execute(text("INSERT INTO app.accounts (id) VALUES (:id)"), {"id": legacy})
                db.execute(
                    text(
                        "INSERT INTO app.collections (id,owner_id,name) VALUES (:id,:id,'Legacy')"
                    ),
                    {"id": legacy},
                )
                db.execute(
                    text("""INSERT INTO app.question_runs
                    (id,owner_id,collection_id,idempotency_key,question,quota_day,created_at)
                    VALUES (:id,:id,:id,:id,'Original question',current_date,now())"""),
                    {"id": legacy},
                )
            migration(["upgrade", "head"], env)
            with target.connect() as db:
                preserved = db.execute(
                    text("""SELECT q.question,q.status,c.title
                    FROM app.question_runs q JOIN app.conversations c ON c.id=q.conversation_id
                    WHERE q.id=:id"""),
                    {"id": legacy},
                ).one()
                require(
                    tuple(preserved) == ("Original question", "accepted", "Original question"),
                    "Conversation migration changed legacy question data",
                )
            migration(["downgrade", "0011_answer_execution"], env, succeeds=False)
            with target.begin() as db:
                for table in ("question_runs", "conversations", "collections", "accounts"):
                    db.execute(text(f"DELETE FROM app.{table} WHERE id=:id"), {"id": legacy})
            check_questions(client, target, settings)
            settings.daily_question_limit = 5
            check_conversations(client, target)
            print("[database] Question access, concurrency, retries, reset and rollback passed.")
            return
        print("[database] Initial and repeated migrations, readiness, and rollback", flush=True)
        check_readiness(client, "missing")
        migration(["upgrade", "head"], env)
        check_readiness(client, "ok")
        migration(["upgrade", "head"], env)
        migration(["downgrade", "base"], env)
        check_readiness(client, "missing")
        migration(["upgrade", "head"], env)

        print("[database] Revision mismatch and ownership boundaries", flush=True)
        with target.begin() as connection:
            connection.execute(text("CREATE SCHEMA checkpoint_fixture"))
            connection.execute(text("CREATE TABLE checkpoint_fixture.marker (value text)"))
            connection.execute(text("INSERT INTO checkpoint_fixture.marker VALUES ('persisted')"))
            connection.execute(text("CREATE TABLE app.unmanaged_fixture (value text)"))
            connection.execute(text("UPDATE public.alembic_version SET version_num='unexpected'"))
        check_readiness(client, "revision_mismatch")
        with target.begin() as connection:
            connection.execute(
                text("UPDATE public.alembic_version SET version_num=:revision"),
                {"revision": expected_revision()},
            )
        check_readiness(client, "ok")
        migration(["check"], env)
        failure = migration(["downgrade", "base"], env, succeeds=False)
        require("Database migration failed" in failure, "Migration error is not actionable.")
        require(str(url.password) not in failure, "Migration error exposed a credential.")
        check_readiness(client, "ok")

        print("[database] Query timeout releases the connection and recovers", flush=True)
        with target.connect() as blocker:
            transaction = blocker.begin()
            blocker.execute(text("LOCK TABLE public.alembic_version IN ACCESS EXCLUSIVE MODE"))
            started = monotonic()
            check_readiness(client, None, unavailable=True)
            require(monotonic() - started < 7, "Readiness exceeded its bounded failure window.")
            transaction.rollback()
        check_readiness(client, "ok")

        print(
            "[database] Private uploads, PDF citations, web snapshots, retry, refresh and delete",
            flush=True,
        )
        check_text_upload(client, target)
        check_questions(client, target, settings)

        if restart_service:
            print(
                "[database] Stopping only sourcethread/db, then verifying recovery and persistence",
                flush=True,
            )
            try:
                compose("stop", "-t", "5", "db")
                started = monotonic()
                check_readiness(client, None, unavailable=True)
                require(monotonic() - started < 7, "Outage response exceeded its bounded window.")
            finally:
                compose("up", "-d", "--wait", "--wait-timeout", "60", "db")
            check_readiness(client, "ok")
        else:
            print(
                "[database] Service restart not requested; use --restart-service for that check.",
                flush=True,
            )

        with target.connect() as connection:
            require(
                connection.execute(text("SELECT value FROM checkpoint_fixture.marker")).scalar_one()
                == "persisted",
                "Marker was not preserved.",
            )
            require(
                connection.execute(text("SELECT to_regclass('app.unmanaged_fixture')")).scalar_one()
                is not None,
                "Unmanaged table was removed.",
            )
        require(
            str(url.password) not in log_output.getvalue(), "Request logs exposed a credential."
        )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--reports-only", action="store_true", help="Check private saved reports offline."
    )
    parser.add_argument(
        "--live-conversations",
        action="store_true",
        help="BILLABLE: one indexing batch, two queries and two generations with context.",
    )
    parser.add_argument(
        "--answers-only",
        action="store_true",
        help="Check answer execution with synthetic model results.",
    )
    parser.add_argument(
        "--live-answers",
        action="store_true",
        help="BILLABLE: one indexing batch, two queries and two Azure answers.",
    )
    parser.add_argument(
        "--live-retrieval",
        action="store_true",
        help="BILLABLE: index three sample passages and run three real Azure queries.",
    )
    parser.add_argument(
        "--indexing-only",
        action="store_true",
        help="Check hybrid indexing using local Chroma and fake embeddings.",
    )
    parser.add_argument(
        "--questions-only",
        action="store_true",
        help="Check question admission and its migration only.",
    )
    parser.add_argument(
        "--restart-service",
        action="store_true",
        help="Briefly stop/start only the project db service.",
    )
    args = parser.parse_args()
    admin: Engine | None = None
    target: Engine | None = None
    created = False
    failed = False
    name = "st_test_" + uuid4().hex
    try:
        url = local_database_url()
        admin = create_engine(
            url, poolclass=NullPool, connect_args=CONNECT_ARGS, hide_parameters=True
        )
        with admin.connect().execution_options(isolation_level="AUTOCOMMIT") as connection:
            # Identifier consists only of a fixed prefix and a generated hexadecimal UUID.
            connection.execute(text(f'CREATE DATABASE "{name}"'))
        created = True
        test_url = url.set(database=name)
        target = create_engine(
            test_url, poolclass=NullPool, connect_args=CONNECT_ARGS, hide_parameters=True
        )
        verify(
            target,
            test_url,
            restart_service=args.restart_service,
            questions_only=args.questions_only,
            indexing_only=args.indexing_only,
            live_retrieval=args.live_retrieval,
            answers_only=args.answers_only,
            reports_only=args.reports_only,
            live_answers=args.live_answers,
            live_conversations=args.live_conversations,
        )
    except AssertionError as error:
        frame = traceback.extract_tb(error.__traceback__)[-1]
        print(
            f"[database] FAILED check at {Path(frame.filename).name}:{frame.lineno}",
            file=sys.stderr,
        )
        failed = True
    except CheckFailure as error:
        print(f"[database] FAILED: {error}", file=sys.stderr)
        failed = True
    except Exception as error:
        # Raw driver/process exceptions can contain credentials; report only the class.
        print(
            f"[database] FAILED ({type(error).__name__}); inspect the last check label.",
            file=sys.stderr,
        )
        failed = True
    finally:
        if target is not None:
            target.dispose()
        if admin is not None:
            try:
                if created:
                    with admin.connect().execution_options(
                        isolation_level="AUTOCOMMIT"
                    ) as connection:
                        # Dropping this invocation's database can outlast a normal query under IO.
                        connection.execute(text("SET statement_timeout=10000"))
                        connection.execute(text(f'DROP DATABASE "{name}"'))
                    print("[database] Removed this run's disposable database.", flush=True)
            except Exception:
                print(
                    f"[database] Cleanup failed; disposable database retained: {name}",
                    file=sys.stderr,
                )
                failed = True
            finally:
                admin.dispose()
    if not failed:
        print("[database] All requested real-database checks passed.", flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
