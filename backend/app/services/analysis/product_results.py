"""Replace the latest product result and append only sentiment trend data."""

from datetime import datetime
import json

from database.models import ProductAnalysis, SentimentTrend


SUMMARY_FIELDS = (
    "total_reviews", "analyzed_reviews", "positive_count", "negative_count", "neutral_count",
    "positive_rate", "negative_rate", "neutral_rate",
)
TREND_COUNTS = ("total_reviews", "analyzed_reviews", "positive_count", "negative_count", "neutral_count")


def save_product_results(db, product, summary):
    """Use the caller's product lock/transaction for both writes; never commit."""
    result = db.query(ProductAnalysis).filter_by(product_id=product.id).one_or_none()
    if result is None:
        result = ProductAnalysis(product_id=product.id)
        db.add(result)
    for key in SUMMARY_FIELDS:
        setattr(result, key, summary[key])
    for key in ("issue_summary", "risk_summary", "rating_summary"):
        value = summary.get(key)
        setattr(result, key, json.dumps(value, ensure_ascii=False) if value is not None else None)
    result.insights = summary.get("insights")
    result.analyzed_at = datetime.utcnow()
    db.add(SentimentTrend(
        product_id=product.id, analyzed_at=result.analyzed_at,
        **{key: summary[key] for key in TREND_COUNTS},
    ))
    db.flush()
    return result


def get_sentiment_trend(db, product_id):
    points = db.query(SentimentTrend).filter_by(product_id=product_id).order_by(
        SentimentTrend.analyzed_at, SentimentTrend.id,
    ).all()
    return [{
        "id": point.id, "analyzed_at": point.analyzed_at,
        "total_reviews": point.total_reviews, "analyzed_reviews": point.analyzed_reviews,
        **{f"{label}_rate": round(getattr(point, f"{label}_count") / point.analyzed_reviews * 100, 2)
           if point.analyzed_reviews else 0 for label in ("positive", "negative", "neutral")},
    } for point in points]
