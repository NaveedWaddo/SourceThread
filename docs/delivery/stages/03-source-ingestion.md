# Stage 3 — Source ingestion

PRs #10–12 have merged. PRs #11 and #12 targeted feature branches, so [PR #13](https://github.com/NaveedWaddo/SourceThread/pull/13) integrates their results into main. The UI checks below remain pending.

| Task | Outcome | Status |
| --- | --- | --- |
| S3-01 | Upload and list private UTF-8 text files | Done (PR #9) |
| S3-02 | Durable processing jobs and status | Merged (PR #10), UI check pending |
| S3-03 | Extract passages with source locations | Merged (PR #10), UI check pending |
| S3-04 | Index and search within authorized collections | Merged (PR #11), main integration pending |
| S3-05 | Import text-based PDFs with page references | Merged (PR #12), main integration pending |
| S3-06 | Import public web pages | Merged (PR #12), main integration pending |
| S3-07 | Retry, refresh and delete sources | Merged (PR #12), main integration pending |

S3-01 accepts nonempty `.txt` files up to 256 KiB. The original bytes and metadata commit together in PostgreSQL. Identical retries in the same collection reuse the source. Revisit private object storage for larger files or independent worker storage.

The S3-01 PostgreSQL check covered migration, original bytes, listing, retry, invalid input, and denied cross-account uploads and reads.

S3-02 uses each source row as its durable job. A standalone worker claims rows with a 30-second lease and verifies their stored length and SHA-256 digest. A row-backed queue keeps upload and scheduling atomic. Revisit a separate jobs table when a source needs multiple independently scheduled steps or versions.

Ruff, mypy, TypeScript and changed-file ESLint passed. A disposable PostgreSQL check covered backfilling earlier uploads, exclusive claims, expired-lease recovery, stale completion, duplicate uploads after completion, and integrity failures. The local development database reached `0005_ingestion_jobs`. Owner UI check pending: upload with the worker stopped, start it, then refresh and confirm **Queued** becomes **Ready for extraction**.

S3-03 stores passages atomically with worker completion. Each records the immutable upload ID and SHA-256, extractor version, ordinal, stable ID, exact original UTF-8 byte range (zero-based, end exclusive), and inclusive one-based line numbers. The initial splitter prefers paragraph, line and word boundaries within a 1,200-character cap. This deterministic baseline can be evaluated against token-based or overlapping passages during retrieval evaluation.

Ruff, mypy, TypeScript, changed-file ESLint, two extractor tests and the focused PostgreSQL worker check passed. Earlier completed uploads were requeued in the migration check. Local migration and owner UI check remain pending: restart the worker after migrating, process an upload and refresh its collection to see the passage count.

S3-04 returns up to ten ranked keyword matches from ready sources in the selected private collection. A generated PostgreSQL text-search vector and GIN index cover existing and future passages. Each hit carries the original text, filename, line and byte ranges, passage ID and source version. This baseline uses the existing database. Compare semantic and hybrid retrieval when evaluating paraphrased queries in Stage 6.

Ruff, mypy, TypeScript and changed-file ESLint passed. A disposable PostgreSQL check verified migration in both directions, indexing existing passages, source locations, all-term matching, empty results and account/collection isolation. The owner UI check for search remains pending.

S3-05–07 share one worker. PDF passages carry one-based page numbers and offsets within that page’s extracted text. Web imports capture visible HTML or plain text from one submitted public page (up to 1 MiB), record its final URL, and index a snapshot. The time-limited child process isolates parsing and fetching from the worker. Revisit OCR, browser-rendered pages and larger limits against real usage.

Refresh keeps the last successful web snapshot searchable until its replacement commits. A failure shows an error and preserves the last successful timestamp. Deletion removes the source, stored content and passages in one transaction. A worker holding an earlier lease cannot restore them. Stage 3 keeps only the active snapshot. Define historical evidence retention with saved conversations in Stage 4.

The development database reached `0008_source_imports`. Ruff, mypy, ESLint, TypeScript, focused parser checks and the disposable PostgreSQL check passed. Checks covered a two-page PDF, citation lookup, refresh failure and recovery, ownership, and deletion during processing. A public HTTPS page was fetched through the worker importer. Owner UI check pending: upload a PDF, verify a page citation, then import, refresh and delete a web page and repeat its search.
