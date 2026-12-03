"""Serve the latest product result and small sentiment trend points."""

import json

from sqlalchemy.orm import Session

from app.services.analysis.product_results import SUMMARY_FIELDS, get_sentiment_trend
from app.services.analysis.insight_service import build_product_insights, public_insights
from app.services.analysis.product_summary import load_product_reviews, summarize_product_reviews
from app.services.issues.issue_classifier import VALID_ISSUE_TYPES
from database.models import ProductAnalysis, Product


PRODUCT_FIELDS = (
    "id", "platform_product_id", "platform", "name", "url", "seller_name", "rating",
    "product_type", "total_reviews", "is_active", "created_at", "updated_at", "last_crawled_at",
)


def _json_object(value):
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except (ValueError, TypeError):
            return None
    return value if isinstance(value, dict) else None


def get_product_analysis(db: Session, product_id: int):
    """Read only; never crawl, run inference or select a historical dashboard."""
    product = db.query(Product).filter(Product.id == product_id).first()
    if product is None:
        return None
    result = db.query(ProductAnalysis).filter_by(product_id=product.id).one_or_none()
    reviews = current = None

    def current_reviews():
        nonlocal reviews
        if reviews is None:
            reviews = load_product_reviews(db, product.id)
        return reviews

    def current_summary():
        nonlocal current
        if current is None:
            current = summarize_product_reviews(current_reviews())
        return current

    if result:
        analysis = {key: getattr(result, key) for key in SUMMARY_FIELDS}
        analysis.update(
            issue_summary={key: value for key, value in (_json_object(result.issue_summary) or {}).items()
                           if key in VALID_ISSUE_TYPES},
            risk_summary=_json_object(result.risk_summary) or {},
            rating_summary=_json_object(result.rating_summary),
            analyzed_at=result.analyzed_at,
            risk_summary_source="snapshot", rating_summary_source="snapshot",
        )
        # Old latest results may lack newer aggregates; current review data is
        # safe here because historical dashboards are no longer exposed.
        if "FLAGGED" not in analysis["risk_summary"]:
            analysis.update(risk_summary=current_summary()["risk_summary"], risk_summary_source="current")
        if analysis["rating_summary"] is None:
            analysis.update(rating_summary=current_summary()["rating_summary"], rating_summary_source="current")
    else:
        analysis = {**current_summary(), "analyzed_at": None,
                    "risk_summary_source": "current", "rating_summary_source": "current"}
    analysis["risk_total_reviews"] = analysis["total_reviews"]
    if result and result.insights is not None:
        analysis["insights"] = public_insights(
            result.insights,
            sentiment_counts={label: analysis[f"{label.lower()}_count"] for label in ("Positive", "Neutral", "Negative")},
            issue_counts=analysis["issue_summary"], risk_counts=analysis["risk_summary"],
            total=analysis["total_reviews"],
        )
        analysis["insights_source"] = "snapshot"
    else:
        analysis["insights"] = public_insights(build_product_insights(current_reviews(), context=product.collection_context))
        analysis["insights_source"] = "current"
    return {
        "product": {key: getattr(product, key) for key in PRODUCT_FIELDS},
        "analysis": analysis,
        "sentiment_trend": get_sentiment_trend(db, product.id),
    }
