"""Run the paid question worker or explicitly initialize its checkpoint schema."""

import argparse
import asyncio
import logging

from langgraph.checkpoint.base import BaseCheckpointSaver
from sqlalchemy.ext.asyncio import AsyncEngine

from sourcethread.ai.catalog import load_catalog
from sourcethread.ai.contracts import ProviderError
from sourcethread.ai.runtime import ModelRuntime
from sourcethread.ai.settings import load_model_settings
from sourcethread.answers import jobs
from sourcethread.answers.checkpoints import checkpoints
from sourcethread.answers.workflow import Generator, execute
from sourcethread.core.config import ConfigurationError, load_settings
from sourcethread.db.runtime import create_database_engine
from sourcethread.indexing.config import IndexSettings, profile
from sourcethread.retrieval.contracts import RetrievalError
from sourcethread.retrieval.repository import EvidenceRepository
from sourcethread.retrieval.service import Retriever, chroma_factory

logger = logging.getLogger(__name__)


async def process_one(
    engine: AsyncEngine, retriever: Retriever, generator: Generator, saver: BaseCheckpointSaver[str]
) -> bool:
    job = await jobs.claim(engine)
    if job is None:
        return False
    try:
        # Pin queued runs to the deployment configuration admitted with the question.
        configured = load_catalog().select(job.execution.model.id, "generation")
        if configured != job.execution.model:
            raise ConfigurationError("Model catalog changed since admission")
        async with asyncio.timeout(240):
            await execute(engine, job, retriever, generator, saver)
        logger.info("Question %s completed", job.id)
    except jobs.LostLease:
        logger.info("Question %s lease lost; result discarded", job.id)
    except Exception as error:
        if isinstance(error, RetrievalError):
            message = (
                "Sources are not ready or changed during processing. "
                "Check indexing and submit again."
            )
        elif isinstance(error, (TimeoutError, ProviderError)):
            message = "The model request failed or timed out. It was not automatically retried."
        else:
            message = (
                "Answer processing failed. Check worker configuration and citation validation."
            )
        await jobs.fail(engine, job, message)
        logger.warning("Question %s failed (%s)", job.id, type(error).__name__)
    return True


async def run(args: argparse.Namespace) -> None:
    settings = load_settings()
    async with checkpoints(
        settings.database_url.get_secret_value(), setup=args.command == "setup"
    ) as saver:
        if args.command == "setup":
            print("LangGraph checkpoint schema initialized; no model calls.")
            return
        models, catalog, indexes = load_model_settings(), load_catalog(), IndexSettings()
        if not models.azure_enabled:
            raise ConfigurationError("Azure must be configured and enabled")
        engine = create_database_engine(settings)
        try:
            async with ModelRuntime(models, catalog) as runtime:
                retriever = Retriever(
                    EvidenceRepository(engine, indexes.max_passages),
                    runtime,
                    profile(catalog, models),
                    chroma_factory(indexes.chroma_port),
                )
                while True:
                    worked = await process_one(engine, retriever, runtime, saver)
                    if args.once:
                        return
                    await asyncio.sleep(0 if worked else 2)
        finally:
            await engine.dispose()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("setup", help="Initialize isolated graph checkpoint tables; no inference")
    work = commands.add_parser("work", help="Process newly queued questions")
    work.add_argument("--allow-paid-generation", action="store_true", required=True)
    work.add_argument("--once", action="store_true")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    try:
        with asyncio.Runner(loop_factory=asyncio.SelectorEventLoop) as runner:
            runner.run(run(args))
        return 0
    except KeyboardInterrupt:
        return 0
    except Exception as error:
        print(
            f"Answer worker stopped ({type(error).__name__}); "
            "check services, migrations and checkpoint setup."
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
