"""Remove the retired training tables; retain reports and approved CSV examples."""
from sqlalchemy import inspect, text

RETIRED_TABLES = ("training_product_tasks", "training_runs", "learning_datasets")


def remove_training_schema(connection):
    """Drop only the three retired tables, child first, without CASCADE.

    The caller owns the transaction. Refuse unexpected inbound foreign keys
    before any DDL so unrelated application data cannot be removed implicitly.
    """
    inspector = inspect(connection)
    existing = set(inspector.get_table_names())
    targets = tuple(name for name in RETIRED_TABLES if name in existing)
    if not targets:
        return ()
    for name in existing.difference(targets):
        for foreign_key in inspector.get_foreign_keys(name):
            if (foreign_key["referred_table"] in targets
                    and foreign_key.get("referred_schema") in {None, inspector.default_schema_name}):
                raise RuntimeError(
                    f"Cannot remove retired training tables: {name} still references them."
                )
    quote = connection.dialect.identifier_preparer.quote
    for name in targets:
        connection.execute(text(f"DROP TABLE {quote(name)}"))
    return targets
