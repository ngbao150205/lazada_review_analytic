"""One aggregation implementation for newly saved analyses and live dashboards."""

from collections import Counter

from sqlalchemy.orm import Session, selectinload

from app.services.analysis.insight_service import build_product_insights
from app.services.analysis.rating_summary import summarize_ratings
from app.services.issues.issue_classifier import VALID_ISSUE_TYPES
from app.services.risk.risk_service import serialize_risk
from database.models import Product, Review


def load_product_reviews(db: Session, product_id: int, *, refresh: bool = False):
    """Load the relationships needed for aggregation without per-review queries."""
    query = db.query(Review).options(
        selectinload(Review.analysis),
        selectinload(Review.issue_analysis),
        selectinload(Review.risk_detection),
    ).filter(Review.product_id == product_id)
    if refresh:
        query = query.populate_existing()
    return query.all()


def summarize_product_reviews(reviews):
    """Aggregate saved labels/issues/risk/ratings without inference or DB writes."""
    reviews = list(reviews)
    sentiments, issues = Counter(), Counter()
    analyzed = flagged = 0
    for review in reviews:
        if review.analysis and review.analysis.sentiment:
            sentiments[review.analysis.sentiment] += 1
            analyzed += 1
        for issue in review.issue_analysis:
            if issue.issue_type in VALID_ISSUE_TYPES:
                issues[issue.issue_type] += 1
        flagged += bool(serialize_risk(review.risk_detection, review.content)["risk_flag"])

    result = {"total_reviews": len(reviews), "analyzed_reviews": analyzed}
    for label in ("Positive", "Negative", "Neutral"):
        count = sentiments[label]
        result[f"{label.lower()}_count"] = count
        result[f"{label.lower()}_rate"] = round(count / analyzed * 100, 2) if analyzed else 0
    result.update(
        issue_summary=dict(issues),
        risk_summary={"FLAGGED": flagged},
        rating_summary=summarize_ratings(reviews),
    )
    return result


def build_product_analysis(db: Session, product: Product):
    """Flush pending results before computing the latest aggregate; never commit."""
    db.flush()
    reviews = load_product_reviews(db, product.id, refresh=True)
    return {
        **summarize_product_reviews(reviews),
        "insights": build_product_insights(reviews, context=product.collection_context),
    }
