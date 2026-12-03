"""Read and serialize issue results; never classify, save or commit reviews."""

from typing import Any

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.services.issues.issue_classifier import ISSUE_LABELS, VALID_ISSUE_TYPES
from database.models import IssueAnalysis, Product, Review


def public_issue_details(details):
    if not isinstance(details, dict):
        return details
    result = {key: value for key, value in details.items()
              if key not in {"category", "category_label", "issue_group", "fallback_used", "fallback_text"}}
    if isinstance(result.get("scores"), dict):
        result["scores"] = {key: value for key, value in result["scores"].items() if key in VALID_ISSUE_TYPES}
    if details.get("fallback_used"):
        result.update(issue_count=0, reason="Chưa xác định được vấn đề cụ thể.")
        result.pop("reason_code", None)
    return result


def serialize_issue(issue):
    return {"id": issue.id, "review_id": issue.review_id, "issue_type": issue.issue_type,
            "issue_label": ISSUE_LABELS.get(issue.issue_type, issue.issue_type),
            "matched_keyword": issue.matched_keyword, "evidence": public_issue_details(issue.evidence)}


def get_review_issues(
    db: Session,
    review_id: int,
) -> list[dict[str, Any]]:
    """Get all issues of one review."""

    issues = (
        db.query(IssueAnalysis)
        .filter(IssueAnalysis.review_id == review_id, IssueAnalysis.issue_type.in_(VALID_ISSUE_TYPES))
        .all()
    )

    return [serialize_issue(issue) for issue in issues]


def get_product_issue_summary(
    db: Session,
    product_id: int,
) -> dict[str, int]:
    """
    Count issue occurrences by issue type for one product.

    Since issue detection is multi-label, total issue occurrences
    can be greater than total reviews with issues.
    """

    rows = (
        db.query(
            IssueAnalysis.issue_type,
            func.count(IssueAnalysis.id),
        )
        .join(
            Review,
            Review.id == IssueAnalysis.review_id,
        )
        .filter(
            Review.product_id == product_id,
            IssueAnalysis.issue_type.in_(VALID_ISSUE_TYPES),
        )
        .group_by(
            IssueAnalysis.issue_type,
        )
        .all()
    )

    return {
        issue_type: count
        for issue_type, count in rows
    }


def get_product_issues(
    db: Session,
    product_id: int,
    page: int = 1,
    page_size: int = 20,
    issue_type: str | None = None,
) -> dict[str, Any] | None:
    """
    Get paginated issue details for one product.

    Because the system is multi-label, one review may appear more than once
    if it has multiple issue types.
    """

    if page < 1:
        page = 1

    if page_size < 1:
        page_size = 20

    if page_size > 100:
        page_size = 100

    product = (
        db.query(Product)
        .filter(Product.id == product_id)
        .first()
    )

    if product is None:
        return None

    query = (
        db.query(
            IssueAnalysis,
            Review,
        )
        .join(
            Review,
            Review.id == IssueAnalysis.review_id,
        )
        .filter(
            Review.product_id == product_id,
            IssueAnalysis.issue_type.in_(VALID_ISSUE_TYPES),
        )
    )

    if issue_type:
        query = query.filter(
            IssueAnalysis.issue_type == issue_type.upper(),
        )

    total = query.count()
    offset = (page - 1) * page_size

    rows = (
        query
        .order_by(
            Review.review_date.desc(),
            IssueAnalysis.id.asc(),
        )
        .offset(offset)
        .limit(page_size)
        .all()
    )

    issues = []

    for issue, review in rows:
        issues.append({
            "id": issue.id,
            "review_id": issue.review_id,
            "issue_type": issue.issue_type,
            "issue_label": ISSUE_LABELS.get(
                issue.issue_type,
                issue.issue_type,
            ),
            "matched_keyword": issue.matched_keyword,
            "evidence": public_issue_details(issue.evidence),
            "review": {
                "id": review.id,
                "platform_review_id": review.platform_review_id,
                "customer_name": review.customer_name,
                "content": review.content,
                "rating": review.rating,
                "review_date": review.review_date,
            },
        })

    total_pages = (
        (total + page_size - 1) // page_size
        if total
        else 0
    )

    return {
        "product_id": product.id,
        "platform_product_id": product.platform_product_id,
        "pagination": {
            "page": page,
            "page_size": page_size,
            "total": total,
            "total_pages": total_pages,
        },
        "summary": get_product_issue_summary(
            db=db,
            product_id=product_id,
        ),
        "issues": issues,
    }


def get_top_product_issues(
    db: Session,
    product_id: int,
    limit: int = 10,
) -> list[dict[str, Any]]:
    """Get top issue types of one product."""

    if limit < 1:
        limit = 10

    if limit > 100:
        limit = 100

    rows = (
        db.query(
            IssueAnalysis.issue_type,
            func.count(IssueAnalysis.id).label("count"),
        )
        .join(
            Review,
            Review.id == IssueAnalysis.review_id,
        )
        .filter(
            Review.product_id == product_id,
            IssueAnalysis.issue_type.in_(VALID_ISSUE_TYPES),
        )
        .group_by(
            IssueAnalysis.issue_type,
        )
        .order_by(
            func.count(IssueAnalysis.id).desc(),
        )
        .limit(limit)
        .all()
    )

    total = sum(
        count
        for _, count in rows
    )

    result = []

    for issue_type, count in rows:
        percentage = (
            round(count / total * 100, 2)
            if total
            else 0
        )

        result.append({
            "issue_type": issue_type,
            "issue_label": ISSUE_LABELS.get(
                issue_type,
                issue_type,
            ),
            "count": count,
            "percentage": percentage,
        })

    return result


def get_product_issue_statistics(
    db: Session,
    product_id: int,
) -> dict[str, Any] | None:
    """Get issue statistics of one product."""

    product = (
        db.query(Product)
        .filter(Product.id == product_id)
        .first()
    )

    if product is None:
        return None

    summary = get_product_issue_summary(
        db=db,
        product_id=product_id,
    )

    total_issues = sum(summary.values())

    review_count_with_issues = (
        db.query(
            func.count(func.distinct(IssueAnalysis.review_id))
        )
        .join(
            Review,
            Review.id == IssueAnalysis.review_id,
        )
        .filter(
            Review.product_id == product_id,
            IssueAnalysis.issue_type.in_(VALID_ISSUE_TYPES),
        )
        .scalar()
        or 0
    )

    top_issues = get_top_product_issues(
        db=db,
        product_id=product_id,
    )

    return {
        "product_id": product.id,
        "platform_product_id": product.platform_product_id,
        "total_issue_occurrences": total_issues,
        "reviews_with_issues": review_count_with_issues,
        "issue_types": len(summary),
        "summary": summary,
        "top_issues": top_issues,
    }
