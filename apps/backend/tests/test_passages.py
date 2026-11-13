import codecs
import hashlib
from uuid import UUID

from sourcethread.passages import MAX_CHARS, extract


def test_locations_resolve_in_original_bytes_and_retries_keep_ids() -> None:
    content = codecs.BOM_UTF8 + ("  Résumé 😀\r\n" + "日本語 " * 390 + "\n\nlast\rline").encode()
    source = UUID(int=1)
    checksum = hashlib.sha256(content).hexdigest()
    passages = extract(content, source, checksum)
    assert len(passages) > 1
    assert passages == extract(content, source, checksum)
    assert len({p.id for p in passages}) == len(passages)
    assert passages[0].start_line == 1 and passages[-1].end_line == 5
    original = content.decode("utf-8-sig")
    assert "".join("".join(p.body.split()) for p in passages) == "".join(original.split())
    for index, p in enumerate(passages, start=1):
        assert p.ordinal == index
        assert content[p.start_byte : p.end_byte].decode() == p.body
        assert 0 < len(p.body) <= MAX_CHARS
    assert {p.id for p in passages}.isdisjoint(
        p.id for p in extract(content, UUID(int=2), checksum)
    )


def test_long_unbroken_line_and_mixed_newlines() -> None:
    content = ("x" * (MAX_CHARS * 2) + "\r\n\r\n  tail  ").encode()
    passages = extract(content, UUID(int=1), hashlib.sha256(content).hexdigest())
    assert [(p.start_line, p.end_line) for p in passages] == [(1, 1), (1, 1), (3, 3)]
    assert passages[-1].body == "tail"
    assert passages[-1].start_byte == content.index(b"tail")
