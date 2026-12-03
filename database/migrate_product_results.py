"""Replace historical dashboards with one latest result and sentiment-only trends."""

from sqlalchemy import MetaData, Table, func, inspect, literal, select, text
from sqlalchemy.schema import CreateTable

from database.models import Product, ProductAnalysis, ReviewCollection, SentimentTrend


def migrate_product_results(connection):
    """Migrate atomically under init_db's lock, then retire the old snapshot table.

    Import receipts keep their IDs/counts. Original reviews, review labels,
    reports and comparison payloads are not changed.
    """
    inspector = inspect(connection)
    tables = set(inspector.get_table_names())
    if "analysis_history" not in tables:
        return

    receipt_column = "analysis_history_id"
    receipt_exists = "review_collections" in tables
    for name in tables:
        for foreign_key in inspector.get_foreign_keys(name):
            if foreign_key.get("referred_schema") not in {None, inspector.default_schema_name}:
                continue
            if foreign_key["referred_table"] == "analysis_history" and not (
                name == "review_collections" and foreign_key["constrained_columns"] == [receipt_column]
            ):
                raise RuntimeError(f"Cannot retire analysis snapshots: {name} still references them.")
            if connection.dialect.name == "sqlite" and foreign_key["referred_table"] == "review_collections":
                raise RuntimeError(f"Cannot migrate import receipts: {name} still references them.")

    if connection.dialect.name == "sqlite" and not connection.connection.driver_connection.in_transaction:
        connection.exec_driver_sql("BEGIN")

    latest, trend = ProductAnalysis.__table__, SentimentTrend.__table__
    for table in (latest, trend):
        table.create(connection, checkfirst=True)
        if connection.execute(select(table.c.id).limit(1)).first():
            raise RuntimeError("Cannot migrate snapshots into nonempty product result tables.")

    old = Table("analysis_history", MetaData(), autoload_with=connection)
    counts = ("total_reviews", "analyzed_reviews", "positive_count", "negative_count", "neutral_count")
    trend_fields = ("product_id", *counts, "analyzed_at")
    connection.execute(trend.insert().from_select(
        trend_fields,
        select(*(old.c[key] for key in trend_fields)).order_by(old.c.analyzed_at, old.c.id),
    ))
    ranked = select(
        old, func.row_number().over(
            partition_by=old.c.product_id,
            order_by=(old.c.analyzed_at.desc().nullslast(), old.c.id.desc()),
        ).label("position"),
    ).subquery()
    fields = [column.name for column in latest.c if column.name != "id"]
    values = [ranked.c[key] if key in ranked.c else literal(None) for key in fields]
    connection.execute(latest.insert().from_select(fields, select(*values).where(ranked.c.position == 1)))

    if receipt_exists and receipt_column in {col["name"] for col in inspector.get_columns("review_collections")}:
        if connection.dialect.name == "sqlite":
            # SQLite cannot DROP a column participating in an inline FK.
            metadata = MetaData()
            Product.__table__.to_metadata(metadata)
            replacement = ReviewCollection.__table__.to_metadata(metadata, name="review_collections_latest")
            expected = set(ReviewCollection.__table__.c.keys()) | {receipt_column}
            actual = {col["name"] for col in inspector.get_columns("review_collections")}
            if actual != expected:
                raise RuntimeError("Unexpected import receipt columns; refusing to discard data.")
            connection.execute(CreateTable(replacement))
            columns = ", ".join(connection.dialect.identifier_preparer.quote(col.name) for col in replacement.c)
            connection.execute(text(f"INSERT INTO review_collections_latest ({columns}) SELECT {columns} FROM review_collections"))
            connection.execute(text("DROP TABLE review_collections"))
            connection.execute(text("ALTER TABLE review_collections_latest RENAME TO review_collections"))
            for index in ReviewCollection.__table__.indexes:
                index.create(connection)
        else:
            quote = connection.dialect.identifier_preparer.quote
            for foreign_key in inspector.get_foreign_keys("review_collections"):
                if receipt_column in foreign_key["constrained_columns"]:
                    connection.execute(text(f"ALTER TABLE review_collections DROP CONSTRAINT {quote(foreign_key['name'])}"))
            connection.execute(text("ALTER TABLE review_collections DROP COLUMN analysis_history_id"))

    connection.execute(text("DROP TABLE analysis_history"))
