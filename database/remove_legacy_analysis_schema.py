"""Remove unused comparison evidence and obsolete category/severity columns."""
from sqlalchemy import inspect, text

RETIRED_COMPARISON_TABLE = "comparison_reviews"
RETIRED_COLUMNS = (("products", "category"), ("risk_detection", "risk_level"))


def remove_legacy_analysis_schema(connection):
    """Keep active analysis data and comparison snapshots; never use CASCADE.

    The startup transaction owns all DDL. SQLite's legacy driver does not begin
    a transaction for DDL automatically, so start one explicitly when needed.
    """
    inspector = inspect(connection)
    existing = set(inspector.get_table_names())
    columns = tuple(
        (table, column) for table, column in RETIRED_COLUMNS
        if table in existing
        and column in {item["name"] for item in inspector.get_columns(table)}
    )
    comparison_table = RETIRED_COMPARISON_TABLE in existing
    if not comparison_table and not columns:
        return

    # Fail before any deletion when retained tables refer to retired objects.
    for table in existing - {RETIRED_COMPARISON_TABLE}:
        for foreign_key in inspector.get_foreign_keys(table):
            if foreign_key.get("referred_schema") not in {None, inspector.default_schema_name}:
                continue
            referred_table = foreign_key["referred_table"]
            referred_columns = set(foreign_key.get("referred_columns") or ())
            if ((comparison_table and referred_table == RETIRED_COMPARISON_TABLE)
                    or any(referred_table == name and column in referred_columns for name, column in columns)):
                raise RuntimeError(f"Cannot remove obsolete analysis schema: {table} still references it.")

    # Explicit indexes must be removed before DROP COLUMN on SQLite. PostgreSQL
    # also accepts this order; indexes backing constraints belong to the DDL.
    indexes = {
        item["name"]
        for table, column in columns
        for item in inspector.get_indexes(table)
        if column in (item.get("column_names") or ()) and not item.get("duplicates_constraint")
    }
    if connection.dialect.name == "sqlite":
        driver = connection.connection.driver_connection
        if not driver.in_transaction:
            connection.exec_driver_sql("BEGIN")

    quote = connection.dialect.identifier_preparer.quote
    if comparison_table:
        connection.execute(text(f"DROP TABLE {quote(RETIRED_COMPARISON_TABLE)}"))
    for name in sorted(indexes):
        connection.execute(text(f"DROP INDEX {quote(name)}"))
    for table, column in columns:
        connection.execute(text(f"ALTER TABLE {quote(table)} DROP COLUMN {quote(column)}"))
