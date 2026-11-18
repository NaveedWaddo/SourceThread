"""Deterministic UTF-8 passage extraction with locations in the original upload."""

import codecs
import re
from bisect import bisect_right
from dataclasses import dataclass
from uuid import UUID, uuid5

EXTRACTOR = "plain-text-v1"
MAX_CHARS = 1200
NEWLINE = re.compile(r"\r\n|\r|\n")


@dataclass(frozen=True)
class Passage:
    id: UUID
    ordinal: int
    body: str
    start_byte: int
    end_byte: int
    start_line: int
    end_line: int
    page_number: int | None = None


def cut_at(text: str, start: int) -> int:
    end = min(start + MAX_CHARS, len(text))
    if end == len(text):
        return end
    # Prefer paragraph, line, then word boundaries in the latter half of the window.
    lower = start + MAX_CHARS // 2
    for separators in (("\r\n\r\n", "\n\n", "\r\r"), ("\n", "\r"), (" ", "\t")):
        cuts = [pos + len(s) for s in separators if (pos := text.rfind(s, lower, end)) >= 0]
        if cuts:
            return max(cuts)
    return end


def extract(
    content: bytes,
    source_id: UUID,
    checksum: str,
    *,
    extractor: str = EXTRACTOR,
    page_number: int | None = None,
    ordinal_offset: int = 0,
) -> list[Passage]:
    text = content.decode("utf-8-sig")
    line_starts = [0, *(match.end() for match in NEWLINE.finditer(text))]
    byte = len(codecs.BOM_UTF8) if content.startswith(codecs.BOM_UTF8) else 0
    start = 0
    passages: list[Passage] = []
    while start < len(text):
        end = cut_at(text, start)
        window = text[start:end]
        body = window.strip()
        if body:
            leading = len(window) - len(window.lstrip())
            first = start + leading
            start_byte = byte + len(window[:leading].encode("utf-8"))
            end_byte = start_byte + len(body.encode("utf-8"))
            passages.append(
                Passage(
                    id=uuid5(source_id, f"{checksum}/{extractor}/{start_byte}:{end_byte}"),
                    ordinal=ordinal_offset + len(passages) + 1,
                    page_number=page_number,
                    body=body,
                    start_byte=start_byte,
                    end_byte=end_byte,
                    start_line=bisect_right(line_starts, first),
                    end_line=bisect_right(line_starts, first + len(body) - 1),
                )
            )
        byte += len(window.encode("utf-8"))
        start = end
    return passages
