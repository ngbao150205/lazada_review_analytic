from database.base import Base
from database.connection import engine

from database import models
from sqlalchemy import text
from database.auth_migration import migrate_auth_ownership
from database.sentiment_migration import migrate_sentiment_decisions
from database.issue_migration import migrate_issue_evidence
from database.risk_migration import migrate_risk_rules
from database.insight_migration import migrate_product_insights
from database.remove_training_schema import remove_training_schema
from database.remove_legacy_analysis_schema import remove_legacy_analysis_schema
from database.migrate_product_results import migrate_product_results


def init_db():
    with engine.begin() as connection:
        if engine.dialect.name == "postgresql":
            connection.execute(text("SELECT pg_advisory_xact_lock(639472081)"))
        remove_training_schema(connection)
        remove_legacy_analysis_schema(connection)
        migrate_product_results(connection)
        Base.metadata.create_all(bind=connection)
        migrate_sentiment_decisions(connection)
        migrate_issue_evidence(connection)
        migrate_risk_rules(connection)
        migrate_product_insights(connection)
        if engine.dialect.name == "postgresql":
            migrate_auth_ownership(connection)


if __name__ == "__main__":

    init_db()

    print(
        "Database tables created successfully."
    )
