# Stage 3 — Source ingestion

| Task | Outcome | Status |
| --- | --- | --- |
| S3-01 | Upload and list private UTF-8 text files | Awaiting review |
| S3-02 | Durable processing jobs and status | Planned |
| S3-03 | Extract passages with source locations | Planned |
| S3-04 | Index and search within authorized collections | Planned |
| S3-05 | Import text-based PDFs with page references | Planned |
| S3-06 | Import public web pages | Planned |
| S3-07 | Retry, refresh and delete sources | Planned |

S3-01 accepts nonempty `.txt` files up to 256 KiB. The original bytes and metadata commit together in PostgreSQL. Identical retries in the same collection reuse the source. The status is **Uploaded**. Revisit private object storage for larger files or independent worker storage.

Frontend TypeScript and changed-file ESLint passed, as did backend Ruff and mypy. The focused PostgreSQL check covered migration, original bytes, listing, retry, invalid input, and denied cross-account uploads and reads. Owner check pending: upload `notes.txt` from an open collection, refresh and confirm one entry marked **Uploaded**.
