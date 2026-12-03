"""Analyze URL/import batches atomically; this module owns commit and rollback."""

from datetime import datetime

from sqlalchemy.orm import Session

from app.errors import InvalidInput
from app.services.analysis.ai_client import (
    PREDICTION_BATCH_SIZE,
    UnanalyzableReview,
    predict_sentiments,
)
from app.services.analysis.product_results import save_product_results
from app.services.analysis.insight_service import collection_context, public_insights
from app.services.analysis.product_summary import build_product_analysis
from app.services.analysis.review_analysis import (
    analyze_new_review,
    complete_existing_review_analysis,
)
from app.services.collection.crawler_client import crawl_product
from app.services.collection.product_url import normalize_product_url
from app.services.collection.review_identity import ReviewIdentityConflict, fingerprint, is_fallback
from app.services.products.product_service import (
    PLATFORM,
    create_product,
    get_product,
    update_product,
)
from app.services.products.review_repository import create_review, get_review
from app.services.risk.risk_service import serialize_risk
from database.models import Review


def analyze_product(
    db: Session,
    url: str,
    owner_id: int | None = None,
):
    try:
        _, crawl_url = normalize_product_url(url, keep_sku=True)
    except ValueError as error:
        raise InvalidInput(str(error)) from error
    return analyze_collected_reviews(db, crawl_url, crawl_product(crawl_url), owner_id=owner_id)


def analyze_collected_reviews(db: Session, url: str, crawl_result: dict, *, commit=True, owner_id=None,
                              allow_file_import=False):
    """Analyze collected reviews with 32-item model batches, then issue/risk rules.

    URL crawling and authenticated imports share identity matching and one
    transaction, replacing the latest aggregate and appending a sentiment point.
    Import callers also add their audit row before committing.
    """

    try:

        if not crawl_result:
            raise ValueError(
                "Crawler returned empty result"
            )

        platform = crawl_result.get("platform")
        if platform != PLATFORM and not (allow_file_import and platform == "import"):
            raise ValueError("Crawler phải trả dữ liệu từ Lazada.")

        product_id = crawl_result.get(
            "product_id"
        )

        if product_id is None:
            raise ValueError(
                "Crawler result does not contain product_id"
            )

        crawled_reviews = crawl_result.get(
            "reviews",
            [],
        )

        product_name = crawl_result.get(
            "product_name"
        )
        # Serialize batches for an existing product so different sources cannot
        # create a generated-ID review and its real-ID counterpart concurrently.
        product = get_product(db=db, platform_product_id=product_id, lock=True, owner_id=owner_id, platform=platform)

        is_new_product = product is None

        if product is None:

            product = create_product(
                db=db,
                product_id=product_id,
                url=url,
                product_name=product_name,
                owner_id=owner_id,
                platform=platform,
            )

        else:

            update_product(
                product=product,
                url=url,
                product_name=product_name,
            )

        new_reviews = []
        processed_existing_reviews = []
        skipped_reviews = []
        unanalyzable_review_ids = []
        failed_reviews = []
        existing_count = 0
        inserted_count = 0

        # Only generated IDs can be reconciled by content. Two distinct real
        # Lazada IDs remain distinct even when their comments are identical.
        identities = {}
        for saved in db.query(Review).filter_by(product_id=product.id, platform=platform):
            key = fingerprint(saved.content, saved.customer_name, saved.rating)
            identities.setdefault(key, []).append(saved)

        pending = {}

        def flush_predictions():
            if not pending:
                return
            batch = list(pending.values())
            predictions = predict_sentiments([
                {"review_id": str(review.id), "text": review.content, "rating": review.rating}
                for review, _ in batch
            ])
            for (review, is_new), prediction in zip(batch, predictions, strict=True):
                if isinstance(prediction, UnanalyzableReview):
                    unanalyzable_review_ids.append(str(review.platform_review_id))
                    continue
                if is_new:
                    result = analyze_new_review(db, review, ai_result=prediction)
                    new_reviews.append(result)
                else:
                    result = complete_existing_review_analysis(db, review, ai_result=prediction)
                    processed_existing_reviews.append(result)
            pending.clear()

        for review_data in crawled_reviews:
            review_id = review_data.get("review_id")
            if review_id is None:
                continue
            existing_review = get_review(
                db=db, review_id=review_id, owner_id=owner_id, platform=platform,
                product_id=product.id if platform == "import" else None,
            )
            if existing_review and existing_review.product_id != product.id:
                raise ReviewIdentityConflict("ID đánh giá đã thuộc một sản phẩm khác.")

            key = fingerprint(review_data.get("content"), review_data.get("customer_name"), review_data.get("rating"))
            if existing_review is None:
                candidates = identities.get(key, [])
                matching = candidates if is_fallback(review_id) else [r for r in candidates if is_fallback(r.platform_review_id)]
                if matching:
                    existing_review = matching[0]
                    if not is_fallback(review_id):
                        existing_review.platform_review_id = str(review_id)
                        db.flush()

            if existing_review:
                existing_count += 1
                if existing_review.id in pending:
                    # A duplicate in this fetched batch must not enqueue twice.
                    skipped_reviews.append(existing_review)
                    continue
                if existing_review.is_analyzed and existing_review.analysis and existing_review.risk_detection:
                    skipped_reviews.append(existing_review)
                    continue
                if existing_review.analysis:
                    # Completing issue/risk data does not need a model request.
                    result = complete_existing_review_analysis(db, existing_review)
                    processed_existing_reviews.append(result)
                    continue
                pending[existing_review.id] = (existing_review, False)
            else:
                review = create_review(db, product, review_data)
                identities.setdefault(key, []).append(review)
                inserted_count += 1
                pending[review.id] = (review, True)

            if len(pending) == PREDICTION_BATCH_SIZE:
                flush_predictions()
        flush_predictions()

        product.last_crawled_at = datetime.utcnow()
        product.updated_at = datetime.utcnow()

        db.flush()

        product.collection_context = collection_context(product.collection_context, crawl_result)

        analysis = build_product_analysis(
            db=db,
            product=product,
        )

        product.total_reviews = analysis[
            "total_reviews"
        ]

        product.updated_at = datetime.utcnow()

        db.flush()

        save_product_results(
            db=db,
            product=product,
            summary=analysis,
        )

        if commit:
            db.commit()
        else:
            db.flush()

        response_reviews = []

        for item in new_reviews:

            review = item["review"]

            ai_result = item["ai_result"]

            issues = item.get(
                "issues",
                [],
            )

            risk = item.get("risk")

            issue_response = [
                {
                    "issue_type": issue.issue_type,
                    "matched_keyword": issue.matched_keyword,
                }
                for issue in issues
            ]

            risk_response = serialize_risk(risk, review.content)

            response_reviews.append(
                {
                    "review_id": review.platform_review_id,
                    "content": review.content,
                    "rating": review.rating,
                    "sentiment": ai_result.get(
                        "final"
                    ),
                    "issues": issue_response,
                    "risk": risk_response,
                    "is_analyzed": review.is_analyzed,
                }
            )

        return {
            "product_id": product.platform_product_id,
            "platform": product.platform,
            "product_db_id": product.id,
            "product_name": product.name,
            "product_type": product.product_type,
            "is_new_product": is_new_product,
            "existing_reviews": existing_count,
            "inserted_reviews": inserted_count,
            "crawl_status": crawl_result.get("crawl_status"),
            "crawl_source": crawl_result.get("crawl_source"),
            "collection_provider": crawl_result.get("collection_provider", "crawler"),
            "browser_error": crawl_result.get("browser_error"),
            "crawl_error": crawl_result.get("crawl_error"),
            "crawl_error_code": crawl_result.get("crawl_error_code"),
            "curl_error_code": crawl_result.get("curl_error_code"),
            "upstream_status": crawl_result.get("upstream_status"),
            "request_attempts": crawl_result.get("request_attempts"),
            "total_reviews_available": crawl_result.get("total_reviews_available"),
            "pages_attempted": crawl_result.get("pages_attempted"),
            "pages_fetched": crawl_result.get("pages_fetched"),
            "missing_pages": crawl_result.get("missing_pages", []),
            "completed_stars": crawl_result.get("completed_stars", []),
            "incomplete_stars": crawl_result.get("incomplete_stars", []),
            "requires_verification": crawl_result.get("requires_verification", False),
            "resume_from_page": crawl_result.get("resume_from_page"),
            "cached_reviews": crawl_result.get("cached_reviews", 0),
            "newly_fetched_reviews": crawl_result.get("newly_fetched_reviews", len(crawled_reviews)),
            "cache_hit": crawl_result.get("cache_hit", False),
            "cache_reason": crawl_result.get("cache_reason"),
            "retry_after_seconds": crawl_result.get("retry_after_seconds", 0),
            "crawled_reviews": len(
                crawled_reviews
            ),
            "new_reviews": len(
                new_reviews
            ),
            "processed_existing_reviews": len(
                processed_existing_reviews
            ),
            "skipped_reviews": len(
                skipped_reviews
            ),
            "failed_reviews": len(
                failed_reviews
            ),
            "unanalyzable_reviews": len(unanalyzable_review_ids),
            "unanalyzable_review_ids": unanalyzable_review_ids,
            "analysis": {**analysis, "insights": public_insights(analysis.get("insights"))},
            "reviews": response_reviews,
        }

    except Exception:

        db.rollback()

        raise
