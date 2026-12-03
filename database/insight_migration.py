"""Add source scope to products created before import metadata was introduced."""
from sqlalchemy import inspect, text


def migrate_product_insights(connection):
    columns = {item["name"] for item in inspect(connection).get_columns("products")}
    if "collection_context" not in columns:
        connection.execute(text("ALTER TABLE products ADD COLUMN collection_context JSON"))
