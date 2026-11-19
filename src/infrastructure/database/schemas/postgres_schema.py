STATEMENTS = (
    """
    CREATE TABLE IF NOT EXISTS baios_contracts (
        id text PRIMARY KEY,
        customer_id text NOT NULL,
        title text NOT NULL,
        start_date text NOT NULL,
        end_date text NOT NULL,
        created_at timestamptz NOT NULL,
        updated_at timestamptz NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS baios_outbox (
        message_id text PRIMARY KEY,
        event_type text NOT NULL,
        payload jsonb NOT NULL,
        created_at timestamptz NOT NULL,
        processed_at timestamptz,
        processed boolean NOT NULL,
        attempt_count integer NOT NULL,
        max_attempts integer NOT NULL,
        last_error text,
        dead_letter boolean NOT NULL
    )
    """,
    """
    CREATE INDEX IF NOT EXISTS baios_outbox_pending_idx
    ON baios_outbox (created_at, message_id)
    WHERE NOT processed AND NOT dead_letter AND attempt_count < max_attempts
    """,
    """
    CREATE TABLE IF NOT EXISTS baios_processed_events (
        event_id text PRIMARY KEY
    )
    """,
)


def initialize_postgres_schema(session):
    with session.cursor() as cursor:
        for statement in STATEMENTS:
            cursor.execute(statement)
