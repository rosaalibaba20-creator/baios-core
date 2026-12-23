from contextlib import contextmanager
from datetime import datetime
from uuid import UUID

from psycopg.types.json import Jsonb

from infrastructure.outbox.outbox_message import OutboxMessage
from shared.events.domain_event import normalize_event_version, normalize_trace_id


def create_outbox_envelope_schema(session):
    """Create the opt-in ADR-056 envelope sidecar table without touching baios_schema_migrations."""
    if not session.is_active():
        raise RuntimeError("Outbox envelope schema changes require an active transaction")
    with session.cursor() as cursor:
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS baios_outbox_envelopes (
                message_id text PRIMARY KEY REFERENCES baios_outbox (message_id) ON DELETE CASCADE,
                version integer NOT NULL CHECK (version >= 1),
                correlation_id text,
                causation_id text
            )
            """
        )


class PostgresOutboxEnvelopeStore:
    """Opt-in PostgreSQL storage for ADR-056 envelope metadata (version/correlation/causation)."""

    def __init__(self, session):
        self.session = session

    def save(self, message) -> None:
        with self.session.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO baios_outbox_envelopes
                    (message_id, version, correlation_id, causation_id)
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (message_id) DO NOTHING
                """,
                (
                    message.message_id,
                    normalize_event_version(getattr(message, "version", 1), default=1),
                    normalize_trace_id(
                        getattr(message, "correlation_id", None),
                        field_name="correlation_id",
                    ),
                    normalize_trace_id(
                        getattr(message, "causation_id", None),
                        field_name="causation_id",
                    ),
                ),
            )

    def get_by_ids(self, message_ids: list[str]) -> dict[str, dict]:
        if not message_ids:
            return {}
        with self.session.cursor() as cursor:
            cursor.execute(
                """
                SELECT message_id, version, correlation_id, causation_id
                FROM baios_outbox_envelopes
                WHERE message_id = ANY(%s)
                """,
                (message_ids,),
            )
            return {row["message_id"]: row for row in cursor.fetchall()}


class PostgresOutboxRepository:
    def __init__(self, session, *, envelope_store=None):
        self.session = session
        self.envelope_store = envelope_store

    @contextmanager
    def processing_lock(self, message_id):
        # A separate connection holds the lock across rollback and retry persistence.
        # Use the resolved table OID so workers sharing a table use the same lock.
        with self.session.connection.connect() as connection:
            lock = connection.execute(
                """
                SELECT pg_try_advisory_xact_lock(hashtextextended(
                    'baios.outbox:' || 'baios_outbox'::regclass::oid::text || ':' || %s,
                    0
                )) AS acquired
                """,
                (message_id,),
            ).fetchone()
            yield lock["acquired"]

    def save(self, message):
        with self.session.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO baios_outbox
                    (message_id, event_type, payload, created_at, processed_at,
                     processed, attempt_count, max_attempts, last_error, dead_letter, request_id)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (message_id) DO UPDATE SET
                    processed_at = EXCLUDED.processed_at,
                    processed = EXCLUDED.processed,
                    attempt_count = EXCLUDED.attempt_count,
                    last_error = EXCLUDED.last_error,
                    dead_letter = EXCLUDED.dead_letter
                """,
                (
                    message.message_id,
                    message.event_type,
                    Jsonb(message.payload),
                    message.created_at,
                    message.processed_at,
                    message.processed,
                    message.attempt_count,
                    message.max_attempts,
                    message.last_error,
                    message.dead_letter,
                    message.request_id,
                ),
            )
        if self.envelope_store is not None:
            self.envelope_store.save(message)
        return message

    def get_by_id(self, message_id):
        with self.session.cursor() as cursor:
            cursor.execute(
                "SELECT * FROM baios_outbox WHERE message_id = %s", (message_id,)
            )
            row = cursor.fetchone()

        if row is None:
            return None

        return self._hydrate_row(row)

    def get_unprocessed(self):
        with self.session.cursor() as cursor:
            cursor.execute(
                """
                SELECT * FROM baios_outbox WHERE NOT processed
                ORDER BY created_at, message_id
                """
            )
            rows = cursor.fetchall()
        return self._hydrate_rows(rows)

    def _hydrate_row(self, row):
        envelope = (
            self.envelope_store.get_by_ids([row["message_id"]]).get(row["message_id"])
            if self.envelope_store is not None
            else None
        )
        return _message_from_row(row, envelope=envelope)

    def _hydrate_rows(self, rows):
        if not rows or self.envelope_store is None:
            return [_message_from_row(row) for row in rows]
        envelopes = self.envelope_store.get_by_ids([row["message_id"] for row in rows])
        return [_message_from_row(row, envelope=envelopes.get(row["message_id"])) for row in rows]

    def trace_request(self, request_id: UUID, *, limit: int = 100) -> list[dict]:
        if type(limit) is not int or not 1 <= limit <= 1000:
            raise ValueError("Trace limit must be an integer between 1 and 1000")
        # CLI diagnostics must not wait indefinitely on a concurrent table lock.
        open_cursor = (
            self.session.cursor if self.session.is_active() else self.session.connection.probe_cursor
        )
        with open_cursor() as cursor:
            cursor.execute(
                """
                SELECT message_id, processed, dead_letter, attempt_count
                FROM baios_outbox
                WHERE request_id = %s
                ORDER BY created_at, message_id
                LIMIT %s
                """,
                (request_id, limit),
            )
            return cursor.fetchall()

    def get_status_counts(self) -> dict[str, int]:
        counts, _ = self.get_status_summary()
        return counts

    def get_status_summary(self) -> tuple[dict[str, int], datetime | None]:
        counts = dict.fromkeys(("pending", "retry", "processed", "dead_letter", "stalled"), 0)
        open_cursor = (
            self.session.cursor if self.session.is_active() else self.session.connection.probe_cursor
        )
        with open_cursor() as cursor:
            cursor.execute(
                """
                SELECT CASE
                    WHEN processed AND dead_letter THEN 'stalled'
                    WHEN processed <> (processed_at IS NOT NULL) THEN 'stalled'
                    WHEN processed THEN 'processed'
                    WHEN dead_letter AND (attempt_count < 0 OR attempt_count < max_attempts) THEN 'stalled'
                    WHEN dead_letter THEN 'dead_letter'
                    WHEN attempt_count < 0 OR attempt_count >= max_attempts THEN 'stalled'
                    WHEN attempt_count = 0 THEN 'pending'
                    ELSE 'retry'
                END AS status, count(*) AS total, min(created_at) AS oldest
                FROM baios_outbox
                GROUP BY status
                """
            )
            rows = cursor.fetchall()
        counts.update((row["status"], row["total"]) for row in rows)
        oldest_pending = min(
            (row["oldest"] for row in rows if row["status"] in ("pending", "retry")),
            default=None,
        )
        return counts, oldest_pending

    def get_pending_ids(self, *, limit: int | None = None):
        if limit is not None and (type(limit) is not int or limit <= 0):
            raise ValueError("Pending batch limit must be a positive integer")
        with self.session.cursor() as cursor:
            cursor.execute(
                """
                SELECT message_id FROM baios_outbox
                WHERE NOT processed AND NOT dead_letter AND processed_at IS NULL
                    AND attempt_count < max_attempts
                    AND attempt_count >= 0
                ORDER BY created_at, message_id
                LIMIT %s
                """,
                (limit,),
            )
            return [row["message_id"] for row in cursor]

    def requeue_dead_letter(self, message_id: str) -> bool:
        """Allow one further attempt while keeping the identity and failure history."""
        if self.session.is_active():
            raise RuntimeError("Dead-letter requeue requires an independent transaction")
        with self.processing_lock(message_id) as acquired:
            if not acquired:
                return False
            with self.session.cursor() as cursor:
                cursor.execute(
                    """
                    UPDATE baios_outbox AS message
                    SET dead_letter = false, max_attempts = attempt_count + 1
                    WHERE message_id = %s AND dead_letter AND NOT processed
                        AND processed_at IS NULL AND attempt_count >= max_attempts
                        AND attempt_count BETWEEN 0 AND 2147483646
                        AND NOT EXISTS (
                            SELECT 1 FROM baios_processed_events
                            WHERE event_id = message.message_id
                        )
                    """,
                    (message_id,),
                )
                return cursor.rowcount == 1

    def get_for_processing(self, message_id):
        if not self.session.is_active():
            raise RuntimeError("Processing an outbox message requires a transaction")

        with self.session.cursor() as cursor:
            cursor.execute(
                """
                SELECT * FROM baios_outbox
                WHERE message_id = %s AND NOT processed AND NOT dead_letter
                    AND processed_at IS NULL
                    AND attempt_count >= 0 AND attempt_count < max_attempts
                FOR UPDATE SKIP LOCKED
                """,
                (message_id,),
            )
            row = cursor.fetchone()

        if row is None:
            return None

        return self._hydrate_row(row)


class PostgresDeadLetterRepository:
    """Read dead letters from the outbox row that owns the retry state."""

    def __init__(self, outbox_repository):
        self.outbox_repository = outbox_repository

    def save(self, message):
        if not message.is_dead_letter():
            raise ValueError("Message is not a dead letter")
        return self.outbox_repository.save(message)

    def get_by_id(self, message_id):
        message = self.outbox_repository.get_by_id(message_id)
        if message is not None and message.is_dead_letter():
            return message
        return None

    def get_all(self):
        with self.outbox_repository.session.cursor() as cursor:
            cursor.execute(
                """
                SELECT * FROM baios_outbox WHERE dead_letter
                ORDER BY created_at, message_id
                """
            )
            return self.outbox_repository._hydrate_rows(cursor.fetchall())

    def list_summaries(self, *, limit: int, offset: int):
        session = self.outbox_repository.session
        cursor_factory = session.cursor if session.is_active() else session.connection.probe_cursor
        with cursor_factory() as cursor:
            cursor.execute(
                """
                SELECT message_id, created_at, attempt_count, max_attempts
                FROM baios_outbox
                WHERE dead_letter AND NOT processed AND processed_at IS NULL
                    AND attempt_count >= 0 AND attempt_count >= max_attempts
                ORDER BY created_at, message_id
                LIMIT %s OFFSET %s
                """,
                (limit, offset),
            )
            return cursor.fetchall()


def _message_from_row(row, *, envelope=None):
    default_correlation = str(row["request_id"]) if row["request_id"] is not None else None
    version = envelope["version"] if envelope is not None else 1
    correlation_id = envelope["correlation_id"] if envelope is not None else default_correlation
    causation_id = envelope["causation_id"] if envelope is not None else None
    message = OutboxMessage(
        message_id=row["message_id"],
        event_type=row["event_type"],
        payload=row["payload"],
        max_attempts=row["max_attempts"],
        request_id=row["request_id"],
        version=version,
        correlation_id=correlation_id,
        causation_id=causation_id,
    )
    message.created_at = row["created_at"]
    message.processed_at = row["processed_at"]
    message.processed = row["processed"]
    message.attempt_count = row["attempt_count"]
    message.last_error = row["last_error"]
    message.dead_letter = row["dead_letter"]
    return message
