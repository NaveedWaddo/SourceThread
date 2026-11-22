"""SQL shared by sync ingestion and async API transactions. No network/model calls."""

from sqlalchemy import text

# A source mutation and its index invalidation must commit together. Changing the
# revision also fences a worker already running against the previous source snapshot.
INVALIDATE = text("""
    INSERT INTO app.collection_indexes (collection_id, revision, status)
    VALUES (:collection_id, 1, 'queued')
    ON CONFLICT (collection_id) DO UPDATE SET
        revision=app.collection_indexes.revision+1, status='queued',
        attempts=0, lease_id=NULL, lease_until=NULL, failure=NULL,
        updated_at=clock_timestamp()
""")

# Deletion removes even the reusable snapshot; its terms must not remain available.
PURGE = text("""
    UPDATE app.index_generations SET status='garbage', lexical=NULL
    WHERE collection_id=:collection_id
""")
CLEAR_ACTIVE = text("""
    UPDATE app.collection_indexes SET active_generation=NULL, indexed_revision=NULL
    WHERE collection_id=:collection_id
""")
