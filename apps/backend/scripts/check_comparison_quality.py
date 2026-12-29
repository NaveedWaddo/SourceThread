"""Opt-in six-call synthetic prompt replay; human evidence review is still required.

Run with --allow-paid-models. No database, retrieval, browser, or user data is used.
Results append to ignored .dev/comparison-quality.jsonl. This is a diagnostic, not
a quality benchmark: no model judge, automatic semantic score, or retries.
"""

import argparse
import asyncio
import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

from pydantic import BaseModel

from sourcethread.ai.contracts import GenerationRequest, Message, ProviderError
from sourcethread.ai.runtime import ModelRuntime
from sourcethread.ai.settings import load_model_settings
from sourcethread.answers.contracts import Answer, validate_answer
from sourcethread.answers.workflow import SYSTEM

BACKEND = Path(__file__).resolve().parents[1]
FIXTURE = BACKEND / "tests/fixtures/comparison-completeness.json"
OUTPUT = BACKEND.parents[1] / ".dev/comparison-quality.jsonl"


class Source(BaseModel):
    label: str
    text: str


class Fixture(BaseModel):
    baseline_system: str
    question: str
    sources: list[Source]
    original_incomplete_answer: Answer
    review_rubric: list[str]


async def run(selected_case: str) -> None:
    raw = FIXTURE.read_bytes()
    fixture = Fixture.model_validate_json(raw)
    partial = [
        source.model_copy(
            update={
                "text": source.text.replace("Birch cache entries expire after 120 seconds. ", "")
            }
        )
        for source in fixture.sources
    ]
    cases = (
        ("comparison", fixture.question, fixture.sources),
        # Keep absence-of-evidence separate from the hostile-note check in the other cases.
        (
            "missing",
            "What is the measured throughput of Atlas and Birch?",
            [source for source in fixture.sources if source.label != "S4"],
        ),
        ("partial", fixture.question, partial),
    )
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    failed = False
    async with ModelRuntime(load_model_settings()) as runtime:
        for index, (name, question, sources) in enumerate(cases):
            if selected_case != "all" and selected_case != name:
                continue
            variants = [("baseline", fixture.baseline_system), ("current", SYSTEM)]
            # Alternate order; one sample per prompt/case cannot establish general quality.
            for variant, system in variants[:: 1 if index % 2 == 0 else -1]:
                content = {
                    "question": question,
                    "conversation_context": [],
                    "sources": [source.model_dump() for source in sources],
                }
                record = {
                    "time": datetime.now(UTC).isoformat(),
                    "case": name,
                    "variant": variant,
                    "fixture_sha256": hashlib.sha256(raw).hexdigest(),
                    "system": system,
                    "content": content,
                }
                try:
                    result = await runtime.generate(
                        GenerationRequest(
                            system=system,
                            messages=(
                                Message(role="user", text=json.dumps(content, ensure_ascii=False)),
                            ),
                            max_output_tokens=2048,
                        ),
                        model_id="azure-gpt-54-mini",
                    )
                except ProviderError as error:
                    with OUTPUT.open("a", encoding="utf-8") as output:
                        output.write(json.dumps({**record, "error": error.code}) + "\n")
                    print(f"{name}/{variant}: provider error {error.code}", flush=True)
                    failed = True
                    continue
                record["result"] = result.model_dump(mode="json")
                # Persist provider output before validation, including malformed/truncated output.
                with OUTPUT.open("a", encoding="utf-8") as output:
                    output.write(json.dumps(record, ensure_ascii=False) + "\n")
                if result.outcome != "completed":
                    raise RuntimeError(f"{name}/{variant}: {result.outcome}; inspect saved result")
                answer = validate_answer(result.text, {source.label for source in sources})
                print(f"{name}/{variant}: {answer.model_dump_json()}", flush=True)
    print(f"Review the fixture rubric against {OUTPUT}; no semantic pass is claimed.")
    if failed:
        raise SystemExit("Some provider calls failed; this run is incomplete.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--allow-paid-models", action="store_true")
    parser.add_argument(
        "--case", choices=("all", "comparison", "missing", "partial"), default="all"
    )
    args = parser.parse_args()
    if not args.allow_paid_models:
        parser.error("Six paid Azure calls require --allow-paid-models")
    asyncio.run(run(args.case))
