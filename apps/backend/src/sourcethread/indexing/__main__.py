"""Explicit backfill, paid indexing opt-in, and non-inference cleanup commands."""

import argparse
import asyncio
import logging
from uuid import UUID

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine

from sourcethread.ai.catalog import load_catalog
from sourcethread.ai.runtime import ModelRuntime
from sourcethread.ai.settings import load_model_settings
from sourcethread.core.config import ConfigurationError, load_settings
from sourcethread.db.runtime import CONNECT_ARGS
from sourcethread.indexing.config import IndexSettings, profile
from sourcethread.indexing.jobs import enqueue
from sourcethread.indexing.vectors import ChromaStore
from sourcethread.indexing.worker import cleanup, process_one


async def run(engine: Engine, args: argparse.Namespace) -> None:
    settings = IndexSettings()
    if args.command == "cleanup":
        store = await ChromaStore.connect(settings.chroma_port)
        print(f"Processed {await cleanup(engine, store)} cleanup tombstones (no inference).")
        return
    models, catalog = load_model_settings(), load_catalog()
    configuration = profile(catalog, models)
    if args.command == "enqueue":
        count = enqueue(engine, configuration, args.collection, rebuild=args.rebuild)
        print(f"Queued {count} collections (no inference).")
        return
    if not models.azure_enabled:
        raise ConfigurationError("Enable Azure model access before running the indexing worker")
    store = await ChromaStore.connect(settings.chroma_port)
    async with ModelRuntime(models, catalog) as runtime:
        while True:
            worked = await process_one(engine, store, runtime, configuration, settings.max_passages)
            try:
                await cleanup(engine, store)
            except Exception as error:
                logging.warning("Index cleanup deferred (%s)", type(error).__name__)
            if args.once:
                return
            await asyncio.sleep(1 if worked else 5)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    backfill = commands.add_parser(
        "enqueue", help="Backfill missing, failed or incompatible indexes"
    )
    selection = backfill.add_mutually_exclusive_group(required=True)
    selection.add_argument("--collection", type=UUID)
    selection.add_argument("--all", action="store_true")
    backfill.add_argument("--rebuild", action="store_true", help="Rebuild even a ready index")
    work = commands.add_parser("work", help="Process queued collections; incurs embedding charges")
    work.add_argument("--allow-paid-embeddings", action="store_true", required=True)
    work.add_argument("--once", action="store_true", help="Process at most one collection")
    commands.add_parser("cleanup", help="Remove at most 20 stale Chroma snapshots, no inference")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    # Disable SDK HTTP request logs; URLs/request bodies do not belong in worker output.
    logging.getLogger("httpx").setLevel(logging.WARNING)
    engine: Engine | None = None
    try:
        engine = create_engine(
            load_settings().database_url.get_secret_value(),
            connect_args=CONNECT_ARGS,
            pool_size=1,
            max_overflow=0,
            pool_pre_ping=True,
            hide_parameters=True,
        )
        asyncio.run(run(engine, args))
        return 0
    except KeyboardInterrupt:
        return 0
    except Exception as error:
        print(f"Index command failed ({type(error).__name__}); check configuration and services.")
        return 1
    finally:
        if engine is not None:
            engine.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
