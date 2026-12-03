"""Persist concrete issue classifications inside the caller's transaction."""

from sqlalchemy.orm import Session

from app.services.issues.issue_classifier import assess_issues
from database.models import IssueAnalysis, Review


def delete_issue_analysis(
    db: Session,
    review_id: int,
) -> None:
    """Delete old issue analysis for one review."""

    db.query(
        IssueAnalysis
    ).filter(
        IssueAnalysis.review_id == review_id
    ).delete(
        synchronize_session=False
    )


def save_issue_analysis(
    db: Session,
    review_id: int,
    content: str,
    sentiment: str | None = None,
    rating: int | float | None = None,
) -> list[IssueAnalysis]:
    """
    Save issue analysis for one review.

    Multi-label behavior:
        1. Delete old issues
        2. Detect again
        3. Insert all detected issues
    """

    delete_issue_analysis(
        db=db,
        review_id=review_id,
    )

    decision = assess_issues(
        content=content,
        sentiment=sentiment,
        rating=rating,
    )
    detected_issues = decision["issues"]
    review = db.get(Review, review_id)
    if review is not None:
        review.issue_assessment = decision["assessment"]

    results: list[IssueAnalysis] = []

    for item in detected_issues:
        issue_type = item.get("issue_type")

        if not issue_type:
            continue

        if str(issue_type).lower() in {"no_issue", "no issue", "không có vấn đề"}:
            continue

        issue = IssueAnalysis(
            review_id=review_id,
            issue_type=issue_type,
            matched_keyword=item.get(
                "matched_keyword",
                item.get("source", "issue_detection"),
            ),
            evidence=item["evidence"],
        )

        db.add(issue)
        results.append(issue)

    db.flush()
    # Bulk deletion does not refresh an already loaded relationship. Counts
    # and snapshots in the same request must see the replacement issue set.
    if review is not None:
        db.expire(review, ["issue_analysis"])

    return results

