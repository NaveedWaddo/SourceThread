"""Isolated parser/fetch entry point. One child handles one untrusted input."""

import json
import sys
from contextlib import closing

import pypdfium2 as pdfium  # type: ignore[import-untyped]

from sourcethread.web_import import ImportProblem, fetch_page


def pdf_pages(data: bytes) -> list[str]:
    with pdfium.PdfDocument(data) as doc:
        if not 0 < len(doc) <= 150:
            raise ImportProblem("PDFs must contain 1 to 150 pages.")
        pages: list[str] = []
        remaining = 1024 * 1024
        for index in range(len(doc)):
            with closing(doc[index]) as page, closing(page.get_textpage()) as text:
                if text.count_chars() > remaining:
                    raise ImportProblem("PDF extracted text exceeds 1 MiB.")
                body = text.get_text_bounded().replace("\x00", "")
                remaining -= len(body.encode())
                if remaining < 0:
                    raise ImportProblem("PDF extracted text exceeds 1 MiB.")
                pages.append(body)
        if not any(page.strip() for page in pages):
            raise ImportProblem("Choose a PDF with selectable text. Scanned pages require OCR.")
        return pages


def main() -> int:
    kind = sys.argv[1]
    value: dict[str, object]
    try:
        data = sys.stdin.buffer.read()
        if kind == "pdf":
            value = {"pages": pdf_pages(data)}
        else:
            url, body = fetch_page(data.decode())
            value = {"url": url, "pages": [body]}
    except Exception as exc:
        # Only display messages defined by this importer, never transport or parser diagnostics.
        message = (
            "Could not read this PDF. Choose an unlocked text-based PDF."
            if kind == "pdf"
            else ("Could not read the public page. Check the URL and retry.")
        )
        if isinstance(exc, ImportProblem):
            message = str(exc)
        value = {"error": message}
    sys.stdout.buffer.write(json.dumps(value, ensure_ascii=True).encode("ascii"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
