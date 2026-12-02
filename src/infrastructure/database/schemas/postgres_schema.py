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


_ACCESS_AUDIT_SCHEMA = (
    """
    CREATE TABLE baios_access_audit (
        request_id uuid PRIMARY KEY,
        action text NOT NULL,
        actor_role text,
        decision text NOT NULL,
        occurred_at timestamptz NOT NULL
    )
    """,
)

_AUDIT_IDENTITIES = (
    "ALTER TABLE baios_access_audit ADD COLUMN actor_id text, ADD COLUMN actor_kind text",
)

_AUDIT_OUTCOMES = (
    "ALTER TABLE baios_access_audit ADD COLUMN http_status smallint",
)

_INSURANCE_POLICIES = (
    """
    CREATE TABLE baios_insurance_policies (
        policy_id text PRIMARY KEY,
        start_date date NOT NULL,
        end_date date NOT NULL CHECK (end_date >= start_date),
        followed_up_at timestamptz,
        followed_up_by text,
        CHECK ((followed_up_at IS NULL) = (followed_up_by IS NULL))
    )
    """,
    """
    CREATE INDEX baios_insurance_due_idx ON baios_insurance_policies (end_date, policy_id)
    """,
)


_CLUB_MEMBERS = (
    """
    CREATE TABLE baios_club_members (
        member_id uuid PRIMARY KEY,
        mobile text NOT NULL UNIQUE CHECK (mobile ~ '^[+]989[0-9]{9}$'),
        first_name text,
        joined_at timestamptz NOT NULL
    )
    """,
)

_CLUB_ACTIVITIES = (
    """
    CREATE TABLE baios_club_activities (
        activity_id uuid PRIMARY KEY,
        member_id uuid NOT NULL REFERENCES baios_club_members (member_id),
        kind text NOT NULL CHECK (kind IN ('purchase', 'visit')),
        recorded_at timestamptz NOT NULL
    )
    """,
    """
    CREATE INDEX baios_club_activities_history_idx
    ON baios_club_activities (member_id, recorded_at DESC, activity_id DESC)
    """,
)

_CLUB_CONSENT_EVIDENCE = (
    """
    CREATE TABLE baios_club_consent_evidence (
        evidence_id uuid PRIMARY KEY CHECK (evidence_id <> '00000000-0000-0000-0000-000000000000'::uuid),
        member_id uuid NOT NULL REFERENCES baios_club_members (member_id),
        purpose text NOT NULL CHECK (purpose ~ '^[a-z][a-z0-9_-]{0,63}$'),
        policy_version text NOT NULL CHECK (policy_version ~ '^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$'),
        decision text NOT NULL CHECK (decision IN ('granted', 'withdrawn')),
        recorded_at timestamptz NOT NULL,
        actor_id text NOT NULL CHECK (actor_id ~ '^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$'),
        request_id uuid NOT NULL CHECK (request_id <> '00000000-0000-0000-0000-000000000000'::uuid)
    )
    """,
    """
    CREATE INDEX baios_club_consent_member_idx
    ON baios_club_consent_evidence (member_id, recorded_at, evidence_id)
    """,
)

_MIGRATIONS = (
    (1, STATEMENTS),
    (2, _ACCESS_AUDIT_SCHEMA),
    (3, _AUDIT_IDENTITIES),
    (4, _AUDIT_OUTCOMES),
    (5, ("ALTER TABLE baios_outbox ADD COLUMN request_id uuid",)),
    (6, _INSURANCE_POLICIES),
    (7, _CLUB_MEMBERS),
    (8, _CLUB_ACTIVITIES),
    (9, _CLUB_CONSENT_EVIDENCE),
)


def postgres_schema_is_ready(cursor) -> bool:
    cursor.execute("SELECT version FROM baios_schema_migrations")
    applied = {row["version"] for row in cursor}
    if not all(version in applied for version, _ in _MIGRATIONS):
        return False

    # Resolve required columns and UUID comparisons without returning any business rows.
    cursor.execute(
        """
        SELECT c.id, c.customer_id, c.title, c.start_date, c.end_date, c.created_at, c.updated_at,
               o.message_id, o.event_type, o.payload, o.created_at, o.processed_at,
               o.processed, o.attempt_count, o.max_attempts, o.last_error, o.dead_letter, o.request_id,
               p.event_id, a.request_id, a.action, a.actor_role, a.decision, a.occurred_at,
               a.actor_id, a.actor_kind, a.http_status,
               i.policy_id, i.start_date, i.end_date, i.followed_up_at, i.followed_up_by,
               m.member_id, m.mobile, m.first_name, m.joined_at,
               ca.activity_id, ca.member_id, ca.kind, ca.recorded_at,
               ce.evidence_id, ce.member_id, ce.purpose, ce.policy_version,
               ce.decision, ce.recorded_at, ce.actor_id, ce.request_id
        FROM baios_contracts AS c
        CROSS JOIN baios_outbox AS o
        CROSS JOIN baios_processed_events AS p
        CROSS JOIN baios_access_audit AS a
        CROSS JOIN baios_insurance_policies AS i
        CROSS JOIN baios_club_members AS m
        CROSS JOIN baios_club_activities AS ca
        CROSS JOIN baios_club_consent_evidence AS ce
        WHERE o.request_id = NULL::uuid AND a.request_id = NULL::uuid
          AND ce.evidence_id = NULL::uuid AND ce.member_id = NULL::uuid
          AND ce.request_id = NULL::uuid
        LIMIT 0
        """
    )
    # Outbox payloads must decode as JSON, and renewals require text identifiers and both dates.
    # Idempotent writes depend on immediate, unconditional unique keys.
    cursor.execute(
        """
        SELECT (
            pg_typeof((NULL::baios_outbox).payload) = 'jsonb'::regtype
            AND pg_typeof((NULL::baios_insurance_policies).policy_id) = 'text'::regtype
            AND pg_typeof((NULL::baios_insurance_policies).start_date) = 'date'::regtype
            AND pg_typeof((NULL::baios_insurance_policies).end_date) = 'date'::regtype
            AND pg_typeof((NULL::baios_insurance_policies).followed_up_at) = 'timestamptz'::regtype
            AND pg_typeof((NULL::baios_insurance_policies).followed_up_by) = 'text'::regtype
            AND NOT EXISTS (
                SELECT 1
                FROM pg_catalog.pg_attribute AS policy_date
                WHERE policy_date.attrelid = 'baios_insurance_policies'::regclass
                  AND policy_date.attname IN ('start_date', 'end_date')
                  AND NOT policy_date.attnotnull
            )
            AND EXISTS (
                SELECT 1
                FROM pg_catalog.pg_constraint AS key
                JOIN pg_catalog.pg_attribute AS id_column ON id_column.attrelid = key.conrelid
                WHERE key.conrelid = 'baios_insurance_policies'::regclass
                  AND key.contype = 'p'
                  AND NOT key.condeferrable
                  AND id_column.attname = 'policy_id'
                  AND key.conkey = ARRAY[id_column.attnum]
            )
            AND NOT EXISTS (
                SELECT 1
                FROM (VALUES
                    ('baios_club_members'::regclass, 'mobile'),
                    ('baios_club_activities'::regclass, 'activity_id')
                ) AS required(table_id, column_name)
                WHERE NOT (
                    SELECT COALESCE(bool_and(idx.indimmediate), false)
                    FROM pg_catalog.pg_index AS idx
                    JOIN pg_catalog.pg_attribute AS column_def
                      ON column_def.attrelid = idx.indrelid AND column_def.attnum = idx.indkey[0]
                    WHERE idx.indrelid = required.table_id
                      AND column_def.attname = required.column_name
                      AND idx.indisunique AND idx.indisvalid AND idx.indisready AND idx.indislive
                      AND idx.indnkeyatts = 1 AND idx.indpred IS NULL
                )
            )
        ) AS compatible
        """
    )
    return cursor.fetchone()["compatible"]


def initialize_postgres_schema(session):
    if not session.is_active():
        raise RuntimeError("PostgreSQL migrations require an active transaction")

    with session.cursor() as cursor:
        # Serialize migration runners for the same schema until commit or rollback.
        cursor.execute(
            """
            SELECT pg_advisory_xact_lock(
                hashtextextended('baios.schema-migrations:' || current_schema()::text, 0)
            )
            """
        )
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS baios_schema_migrations (
                version integer PRIMARY KEY,
                applied_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        cursor.execute("SELECT version FROM baios_schema_migrations")
        applied = {row["version"] for row in cursor}

        for version, statements in _MIGRATIONS:
            if version in applied:
                continue
            for statement in statements:
                cursor.execute(statement)
            cursor.execute(
                "INSERT INTO baios_schema_migrations (version) VALUES (%s)",
                (version,),
            )
),
        policy_version text NOT NULL CHECK (policy_version ~ '^[A-Za-z0-9][A-Za-z0-9._-]{0,63}
    (1, STATEMENTS),
    (2, _ACCESS_AUDIT_SCHEMA),
    (3, _AUDIT_IDENTITIES),
    (4, _AUDIT_OUTCOMES),
    (5, ("ALTER TABLE baios_outbox ADD COLUMN request_id uuid",)),
    (6, _INSURANCE_POLICIES),
    (7, _CLUB_MEMBERS),
    (8, _CLUB_ACTIVITIES),
)


def postgres_schema_is_ready(cursor) -> bool:
    cursor.execute("SELECT version FROM baios_schema_migrations")
    applied = {row["version"] for row in cursor}
    if not all(version in applied for version, _ in _MIGRATIONS):
        return False

    # Resolve required columns and UUID comparisons without returning any business rows.
    cursor.execute(
        """
        SELECT c.id, c.customer_id, c.title, c.start_date, c.end_date, c.created_at, c.updated_at,
               o.message_id, o.event_type, o.payload, o.created_at, o.processed_at,
               o.processed, o.attempt_count, o.max_attempts, o.last_error, o.dead_letter, o.request_id,
               p.event_id, a.request_id, a.action, a.actor_role, a.decision, a.occurred_at,
               a.actor_id, a.actor_kind, a.http_status,
               i.policy_id, i.start_date, i.end_date, i.followed_up_at, i.followed_up_by,
               m.member_id, m.mobile, m.first_name, m.joined_at,
               ca.activity_id, ca.member_id, ca.kind, ca.recorded_at
        FROM baios_contracts AS c
        CROSS JOIN baios_outbox AS o
        CROSS JOIN baios_processed_events AS p
        CROSS JOIN baios_access_audit AS a
        CROSS JOIN baios_insurance_policies AS i
        CROSS JOIN baios_club_members AS m
        CROSS JOIN baios_club_activities AS ca
        WHERE o.request_id = NULL::uuid AND a.request_id = NULL::uuid
        LIMIT 0
        """
    )
    # Outbox payloads must decode as JSON, and renewals require text identifiers and both dates.
    # Idempotent writes depend on immediate, unconditional unique keys.
    cursor.execute(
        """
        SELECT (
            pg_typeof((NULL::baios_outbox).payload) = 'jsonb'::regtype
            AND pg_typeof((NULL::baios_insurance_policies).policy_id) = 'text'::regtype
            AND pg_typeof((NULL::baios_insurance_policies).start_date) = 'date'::regtype
            AND pg_typeof((NULL::baios_insurance_policies).end_date) = 'date'::regtype
            AND pg_typeof((NULL::baios_insurance_policies).followed_up_at) = 'timestamptz'::regtype
            AND pg_typeof((NULL::baios_insurance_policies).followed_up_by) = 'text'::regtype
            AND NOT EXISTS (
                SELECT 1
                FROM pg_catalog.pg_attribute AS policy_date
                WHERE policy_date.attrelid = 'baios_insurance_policies'::regclass
                  AND policy_date.attname IN ('start_date', 'end_date')
                  AND NOT policy_date.attnotnull
            )
            AND EXISTS (
                SELECT 1
                FROM pg_catalog.pg_constraint AS key
                JOIN pg_catalog.pg_attribute AS id_column ON id_column.attrelid = key.conrelid
                WHERE key.conrelid = 'baios_insurance_policies'::regclass
                  AND key.contype = 'p'
                  AND NOT key.condeferrable
                  AND id_column.attname = 'policy_id'
                  AND key.conkey = ARRAY[id_column.attnum]
            )
            AND NOT EXISTS (
                SELECT 1
                FROM (VALUES
                    ('baios_club_members'::regclass, 'mobile'),
                    ('baios_club_activities'::regclass, 'activity_id')
                ) AS required(table_id, column_name)
                WHERE NOT (
                    SELECT COALESCE(bool_and(idx.indimmediate), false)
                    FROM pg_catalog.pg_index AS idx
                    JOIN pg_catalog.pg_attribute AS column_def
                      ON column_def.attrelid = idx.indrelid AND column_def.attnum = idx.indkey[0]
                    WHERE idx.indrelid = required.table_id
                      AND column_def.attname = required.column_name
                      AND idx.indisunique AND idx.indisvalid AND idx.indisready AND idx.indislive
                      AND idx.indnkeyatts = 1 AND idx.indpred IS NULL
                )
            )
        ) AS compatible
        """
    )
    return cursor.fetchone()["compatible"]


def initialize_postgres_schema(session):
    if not session.is_active():
        raise RuntimeError("PostgreSQL migrations require an active transaction")

    with session.cursor() as cursor:
        # Serialize migration runners for the same schema until commit or rollback.
        cursor.execute(
            """
            SELECT pg_advisory_xact_lock(
                hashtextextended('baios.schema-migrations:' || current_schema()::text, 0)
            )
            """
        )
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS baios_schema_migrations (
                version integer PRIMARY KEY,
                applied_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        cursor.execute("SELECT version FROM baios_schema_migrations")
        applied = {row["version"] for row in cursor}

        for version, statements in _MIGRATIONS:
            if version in applied:
                continue
            for statement in statements:
                cursor.execute(statement)
            cursor.execute(
                "INSERT INTO baios_schema_migrations (version) VALUES (%s)",
                (version,),
            )
),
        decision text NOT NULL CHECK (decision IN ('granted', 'withdrawn')),
        recorded_at timestamptz NOT NULL,
        actor_id text NOT NULL CHECK (actor_id ~ '^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}
    (1, STATEMENTS),
    (2, _ACCESS_AUDIT_SCHEMA),
    (3, _AUDIT_IDENTITIES),
    (4, _AUDIT_OUTCOMES),
    (5, ("ALTER TABLE baios_outbox ADD COLUMN request_id uuid",)),
    (6, _INSURANCE_POLICIES),
    (7, _CLUB_MEMBERS),
    (8, _CLUB_ACTIVITIES),
)


def postgres_schema_is_ready(cursor) -> bool:
    cursor.execute("SELECT version FROM baios_schema_migrations")
    applied = {row["version"] for row in cursor}
    if not all(version in applied for version, _ in _MIGRATIONS):
        return False

    # Resolve required columns and UUID comparisons without returning any business rows.
    cursor.execute(
        """
        SELECT c.id, c.customer_id, c.title, c.start_date, c.end_date, c.created_at, c.updated_at,
               o.message_id, o.event_type, o.payload, o.created_at, o.processed_at,
               o.processed, o.attempt_count, o.max_attempts, o.last_error, o.dead_letter, o.request_id,
               p.event_id, a.request_id, a.action, a.actor_role, a.decision, a.occurred_at,
               a.actor_id, a.actor_kind, a.http_status,
               i.policy_id, i.start_date, i.end_date, i.followed_up_at, i.followed_up_by,
               m.member_id, m.mobile, m.first_name, m.joined_at,
               ca.activity_id, ca.member_id, ca.kind, ca.recorded_at
        FROM baios_contracts AS c
        CROSS JOIN baios_outbox AS o
        CROSS JOIN baios_processed_events AS p
        CROSS JOIN baios_access_audit AS a
        CROSS JOIN baios_insurance_policies AS i
        CROSS JOIN baios_club_members AS m
        CROSS JOIN baios_club_activities AS ca
        WHERE o.request_id = NULL::uuid AND a.request_id = NULL::uuid
        LIMIT 0
        """
    )
    # Outbox payloads must decode as JSON, and renewals require text identifiers and both dates.
    # Idempotent writes depend on immediate, unconditional unique keys.
    cursor.execute(
        """
        SELECT (
            pg_typeof((NULL::baios_outbox).payload) = 'jsonb'::regtype
            AND pg_typeof((NULL::baios_insurance_policies).policy_id) = 'text'::regtype
            AND pg_typeof((NULL::baios_insurance_policies).start_date) = 'date'::regtype
            AND pg_typeof((NULL::baios_insurance_policies).end_date) = 'date'::regtype
            AND pg_typeof((NULL::baios_insurance_policies).followed_up_at) = 'timestamptz'::regtype
            AND pg_typeof((NULL::baios_insurance_policies).followed_up_by) = 'text'::regtype
            AND NOT EXISTS (
                SELECT 1
                FROM pg_catalog.pg_attribute AS policy_date
                WHERE policy_date.attrelid = 'baios_insurance_policies'::regclass
                  AND policy_date.attname IN ('start_date', 'end_date')
                  AND NOT policy_date.attnotnull
            )
            AND EXISTS (
                SELECT 1
                FROM pg_catalog.pg_constraint AS key
                JOIN pg_catalog.pg_attribute AS id_column ON id_column.attrelid = key.conrelid
                WHERE key.conrelid = 'baios_insurance_policies'::regclass
                  AND key.contype = 'p'
                  AND NOT key.condeferrable
                  AND id_column.attname = 'policy_id'
                  AND key.conkey = ARRAY[id_column.attnum]
            )
            AND NOT EXISTS (
                SELECT 1
                FROM (VALUES
                    ('baios_club_members'::regclass, 'mobile'),
                    ('baios_club_activities'::regclass, 'activity_id')
                ) AS required(table_id, column_name)
                WHERE NOT (
                    SELECT COALESCE(bool_and(idx.indimmediate), false)
                    FROM pg_catalog.pg_index AS idx
                    JOIN pg_catalog.pg_attribute AS column_def
                      ON column_def.attrelid = idx.indrelid AND column_def.attnum = idx.indkey[0]
                    WHERE idx.indrelid = required.table_id
                      AND column_def.attname = required.column_name
                      AND idx.indisunique AND idx.indisvalid AND idx.indisready AND idx.indislive
                      AND idx.indnkeyatts = 1 AND idx.indpred IS NULL
                )
            )
        ) AS compatible
        """
    )
    return cursor.fetchone()["compatible"]


def initialize_postgres_schema(session):
    if not session.is_active():
        raise RuntimeError("PostgreSQL migrations require an active transaction")

    with session.cursor() as cursor:
        # Serialize migration runners for the same schema until commit or rollback.
        cursor.execute(
            """
            SELECT pg_advisory_xact_lock(
                hashtextextended('baios.schema-migrations:' || current_schema()::text, 0)
            )
            """
        )
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS baios_schema_migrations (
                version integer PRIMARY KEY,
                applied_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        cursor.execute("SELECT version FROM baios_schema_migrations")
        applied = {row["version"] for row in cursor}

        for version, statements in _MIGRATIONS:
            if version in applied:
                continue
            for statement in statements:
                cursor.execute(statement)
            cursor.execute(
                "INSERT INTO baios_schema_migrations (version) VALUES (%s)",
                (version,),
            )
),
        request_id uuid NOT NULL CHECK (request_id <> '00000000-0000-0000-0000-000000000000'::uuid)
    )
    """,
    """
    CREATE INDEX baios_club_consent_member_idx
    ON baios_club_consent_evidence (member_id, recorded_at, evidence_id)
    """,
)

_MIGRATIONS = (
    (1, STATEMENTS),
    (2, _ACCESS_AUDIT_SCHEMA),
    (3, _AUDIT_IDENTITIES),
    (4, _AUDIT_OUTCOMES),
    (5, ("ALTER TABLE baios_outbox ADD COLUMN request_id uuid",)),
    (6, _INSURANCE_POLICIES),
    (7, _CLUB_MEMBERS),
    (8, _CLUB_ACTIVITIES),
)


def postgres_schema_is_ready(cursor) -> bool:
    cursor.execute("SELECT version FROM baios_schema_migrations")
    applied = {row["version"] for row in cursor}
    if not all(version in applied for version, _ in _MIGRATIONS):
        return False

    # Resolve required columns and UUID comparisons without returning any business rows.
    cursor.execute(
        """
        SELECT c.id, c.customer_id, c.title, c.start_date, c.end_date, c.created_at, c.updated_at,
               o.message_id, o.event_type, o.payload, o.created_at, o.processed_at,
               o.processed, o.attempt_count, o.max_attempts, o.last_error, o.dead_letter, o.request_id,
               p.event_id, a.request_id, a.action, a.actor_role, a.decision, a.occurred_at,
               a.actor_id, a.actor_kind, a.http_status,
               i.policy_id, i.start_date, i.end_date, i.followed_up_at, i.followed_up_by,
               m.member_id, m.mobile, m.first_name, m.joined_at,
               ca.activity_id, ca.member_id, ca.kind, ca.recorded_at
        FROM baios_contracts AS c
        CROSS JOIN baios_outbox AS o
        CROSS JOIN baios_processed_events AS p
        CROSS JOIN baios_access_audit AS a
        CROSS JOIN baios_insurance_policies AS i
        CROSS JOIN baios_club_members AS m
        CROSS JOIN baios_club_activities AS ca
        WHERE o.request_id = NULL::uuid AND a.request_id = NULL::uuid
        LIMIT 0
        """
    )
    # Outbox payloads must decode as JSON, and renewals require text identifiers and both dates.
    # Idempotent writes depend on immediate, unconditional unique keys.
    cursor.execute(
        """
        SELECT (
            pg_typeof((NULL::baios_outbox).payload) = 'jsonb'::regtype
            AND pg_typeof((NULL::baios_insurance_policies).policy_id) = 'text'::regtype
            AND pg_typeof((NULL::baios_insurance_policies).start_date) = 'date'::regtype
            AND pg_typeof((NULL::baios_insurance_policies).end_date) = 'date'::regtype
            AND pg_typeof((NULL::baios_insurance_policies).followed_up_at) = 'timestamptz'::regtype
            AND pg_typeof((NULL::baios_insurance_policies).followed_up_by) = 'text'::regtype
            AND NOT EXISTS (
                SELECT 1
                FROM pg_catalog.pg_attribute AS policy_date
                WHERE policy_date.attrelid = 'baios_insurance_policies'::regclass
                  AND policy_date.attname IN ('start_date', 'end_date')
                  AND NOT policy_date.attnotnull
            )
            AND EXISTS (
                SELECT 1
                FROM pg_catalog.pg_constraint AS key
                JOIN pg_catalog.pg_attribute AS id_column ON id_column.attrelid = key.conrelid
                WHERE key.conrelid = 'baios_insurance_policies'::regclass
                  AND key.contype = 'p'
                  AND NOT key.condeferrable
                  AND id_column.attname = 'policy_id'
                  AND key.conkey = ARRAY[id_column.attnum]
            )
            AND NOT EXISTS (
                SELECT 1
                FROM (VALUES
                    ('baios_club_members'::regclass, 'mobile'),
                    ('baios_club_activities'::regclass, 'activity_id')
                ) AS required(table_id, column_name)
                WHERE NOT (
                    SELECT COALESCE(bool_and(idx.indimmediate), false)
                    FROM pg_catalog.pg_index AS idx
                    JOIN pg_catalog.pg_attribute AS column_def
                      ON column_def.attrelid = idx.indrelid AND column_def.attnum = idx.indkey[0]
                    WHERE idx.indrelid = required.table_id
                      AND column_def.attname = required.column_name
                      AND idx.indisunique AND idx.indisvalid AND idx.indisready AND idx.indislive
                      AND idx.indnkeyatts = 1 AND idx.indpred IS NULL
                )
            )
        ) AS compatible
        """
    )
    return cursor.fetchone()["compatible"]


def initialize_postgres_schema(session):
    if not session.is_active():
        raise RuntimeError("PostgreSQL migrations require an active transaction")

    with session.cursor() as cursor:
        # Serialize migration runners for the same schema until commit or rollback.
        cursor.execute(
            """
            SELECT pg_advisory_xact_lock(
                hashtextextended('baios.schema-migrations:' || current_schema()::text, 0)
            )
            """
        )
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS baios_schema_migrations (
                version integer PRIMARY KEY,
                applied_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        cursor.execute("SELECT version FROM baios_schema_migrations")
        applied = {row["version"] for row in cursor}

        for version, statements in _MIGRATIONS:
            if version in applied:
                continue
            for statement in statements:
                cursor.execute(statement)
            cursor.execute(
                "INSERT INTO baios_schema_migrations (version) VALUES (%s)",
                (version,),
            )
