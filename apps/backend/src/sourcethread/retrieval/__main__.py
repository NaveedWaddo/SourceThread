"""Local operator retrieval inspection; account scope is not public authentication."""

import argparse
import asyncio
import logging
from uuid import UUID

from pydantic import ValidationError
from sqlalchemy import text

from sourcethread.ai.catalog import load_catalog
from sourcethread.ai.runtime import ModelRuntime
from sourcethread.ai.settings import load_model_settings
from sourcethread.core.config import ConfigurationError, load_settings
from sourcethread.db.runtime import create_database_engine
from sourcethread.indexing.config import IndexSettings, profile
from sourcethread.retrieval.contracts import Query, RetrievalError
from sourcethread.retrieval.repository import EvidenceRepository
from sourcethread.retrieval.service import Retriever, chroma_factory


async def run(args: argparse.Namespace) -> None:
    query = Query(question=args.question or input("Question: "))
    settings, catalog, indexes = load_model_settings(), load_catalog(), IndexSettings()
    if not settings.azure_enabled:
        raise ConfigurationError(
            "Set AI_AZURE_ENABLED=true and configure Azure in apps/backend/.env"
        )
    configuration = profile(catalog, settings)
    engine = create_database_engine(load_settings())
    try:
        async with engine.connect() as db:
            owner = await db.scalar(
                text("SELECT account_id FROM app.credentials WHERE username=:name"),
                {"name": args.username.strip().lower()},
            )
        if owner is None:
            raise RetrievalError("collection_not_found")
        async with ModelRuntime(settings, catalog) as models:
            retriever = Retriever(
                EvidenceRepository(engine, indexes.max_passages),
                models,
                configuration,
                chroma_factory(indexes.chroma_port),
            )
            result = await retriever.retrieve(owner, args.collection, query)
        print(result.model_dump_json(indent=2))
    finally:
        await engine.dispose()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--username", required=True, help="Local operator selects the account scope"
    )
    parser.add_argument("--collection", type=UUID, required=True)
    parser.add_argument("--question", help="Omit to enter without saving it in shell history")
    parser.add_argument("--allow-paid-embeddings", action="store_true", required=True)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    try:
        with asyncio.Runner(loop_factory=asyncio.SelectorEventLoop) as runner:
            runner.run(run(args))
        return 0
    except (ConfigurationError, RetrievalError) as error:
        print(str(error))
    except ValidationError:
        print("Invalid retrieval input or configuration; check question and settings.")
    except KeyboardInterrupt:
        return 130
    except Exception as error:
        print(f"Retrieval failed ({type(error).__name__}); check local services and configuration.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
