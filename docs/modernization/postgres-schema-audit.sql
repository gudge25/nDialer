-- Read-only PostgreSQL schema inventory for nDialer modernization.
-- Run with a read-only role against a restored production-like database first.
-- No DDL or data changes are performed by these queries.

-- 1) Actual FK constraints, including delete action and validation status.
--    This is the authoritative database view; model declarations alone are not.
SELECT
    src_ns.nspname AS schema_name,
    src_tbl.relname AS table_name,
    fk.conname AS constraint_name,
    src_col.attname AS column_name,
    dst_ns.nspname AS referenced_schema,
    dst_tbl.relname AS referenced_table,
    dst_col.attname AS referenced_column,
    CASE fk.confdeltype
        WHEN 'a' THEN 'NO ACTION'
        WHEN 'r' THEN 'RESTRICT'
        WHEN 'c' THEN 'CASCADE'
        WHEN 'n' THEN 'SET NULL'
        WHEN 'd' THEN 'SET DEFAULT'
        ELSE fk.confdeltype::text
    END AS on_delete,
    fk.convalidated AS is_validated,
    fk.condeferrable AS is_deferrable,
    fk.condeferred AS initially_deferred,
    pg_get_constraintdef(fk.oid, true) AS constraint_definition
FROM pg_constraint AS fk
JOIN pg_class AS src_tbl ON src_tbl.oid = fk.conrelid
JOIN pg_namespace AS src_ns ON src_ns.oid = src_tbl.relnamespace
JOIN pg_class AS dst_tbl ON dst_tbl.oid = fk.confrelid
JOIN pg_namespace AS dst_ns ON dst_ns.oid = dst_tbl.relnamespace
JOIN LATERAL unnest(fk.conkey) WITH ORDINALITY AS src_key(attnum, ord) ON true
JOIN LATERAL unnest(fk.confkey) WITH ORDINALITY AS dst_key(attnum, ord)
    ON dst_key.ord = src_key.ord
JOIN pg_attribute AS src_col
    ON src_col.attrelid = src_tbl.oid AND src_col.attnum = src_key.attnum
JOIN pg_attribute AS dst_col
    ON dst_col.attrelid = dst_tbl.oid AND dst_col.attnum = dst_key.attnum
WHERE fk.contype = 'f'
  AND src_ns.nspname = current_schema()
ORDER BY src_tbl.relname, fk.conname, src_key.ord;

-- 2) Column inventory for core dialer tables. Compare against model declarations
--    and both migration histories. Missing tables are naturally omitted.
SELECT
    table_schema,
    table_name,
    ordinal_position,
    column_name,
    data_type,
    udt_name,
    is_nullable,
    column_default
FROM information_schema.columns
WHERE table_schema = current_schema()
  AND table_name IN (
      'dialer_campaign',
      'dialer_subscriber',
      'dialer_contact',
      'dialer_phonebook',
      'dialer_callrequest',
      'dialer_cdr',
      'dialer_gateway',
      'sms_campaign',
      'sms_campaign_subscriber',
      'smsmessage'
  )
ORDER BY table_name, ordinal_position;

-- 3) Check which migration-history tables exist before querying them.
--    South's conventional table name is south_migrationhistory.
SELECT
    to_regclass(format('%I.%I', current_schema(), 'django_migrations'))
        AS django_migrations_table,
    to_regclass(format('%I.%I', current_schema(), 'south_migrationhistory'))
        AS south_migrationhistory_table;

-- 4) If django_migrations exists, inspect the installed app migration state.
SELECT app, name, applied
FROM django_migrations
WHERE app IN (
    'dialer_campaign', 'dialer_contact', 'dialer_cdr', 'mod_sms',
    'dnc', 'dialer_gateway', 'agent', 'appointment'
)
ORDER BY app, applied, name;

-- 5) If south_migrationhistory exists, inspect legacy South state.
--    Run only when query 3 confirms that the table exists.
SELECT app_name, migration, applied
FROM south_migrationhistory
WHERE app_name IN (
    'dialer_campaign', 'dialer_contact', 'dialer_cdr', 'mod_sms',
    'dnc', 'dialer_gateway', 'agent', 'appointment'
)
ORDER BY app_name, applied, migration;
