"""Persist model predictions and complete issue/risk results for one review."""

from datetime import datetime

from sqlalchemy.orm import Session

from app.services.analysis.ai_client import predict_sentiment
from app.services.issues.issue_classifier import ISSUE_RULES
from app.services.issues.issue_service import save_issue_analysis
from app.services.risk.risk_service import RISK_RULE_VERSION, save_risk_detection
from database.models import Review, ReviewAnalysis


MODEL_VERSION = "DaNhanh_FastText"


def create_review_analysis(
    db: Session,
    review: Review,
    ai_result: dict,
):
    """
    Lưu kết quả Sentiment AI.

    Hàm này chỉ chịu trách nhiệm
    lưu kết quả model vào database.
    """

    if not isinstance(ai_result, dict):
        raise ValueError(
            "AI result must be a dictionary"
        )

    final_result = ai_result.get(
        "final",
        {},
    )

    if not isinstance(final_result, dict):
        raise ValueError(
            "AI result 'final' must be a dictionary"
        )

    sentiment = final_result.get("sentiment")

    if not sentiment:
        raise ValueError(
            "AI result does not contain sentiment"
        )

    confidence = final_result.get(
        "confidence",
        0,
    )

    method = final_result.get("method")

    try:
        confidence = float(confidence)
    except (TypeError, ValueError):
        confidence = 0.0

    analysis = ReviewAnalysis(
        review_id=review.id,
        sentiment=sentiment,
        confidence=confidence,
        model_version=final_result.get("model_name") or MODEL_VERSION,
        analysis_method=method,
        decision_details=final_result,
    )

    review.analysis = analysis
    db.add(analysis)
    db.flush()

    return analysis


def analyze_new_review(
    db: Session,
    review: Review,
    *, ai_result: dict | None = None,
):
    """
    Phân tích một review mới.

    Flow:

    Review
       ↓
    Sentiment AI
       ↓
    ReviewAnalysis
       ↓
    Issue Detection
       ↓
    IssueAnalysis
       ↓
    Risk Detection
       ↓
    RiskDetection
       ↓
    is_analyzed = True
    """

    if ai_result is None:
        ai_result = predict_sentiment(review.content, rating=review.rating)

    if not isinstance(ai_result, dict):
        raise ValueError(
            "predict_sentiment() must return a dictionary"
        )

    analysis = create_review_analysis(
        db=db,
        review=review,
        ai_result=ai_result,
    )

    final_result = ai_result.get(
        "final",
        {},
    )

    sentiment = final_result.get(
        "sentiment"
    )

    issue_results = save_issue_analysis(
        db=db,
        review_id=review.id,
        content=review.content,
        sentiment=sentiment,
        rating=review.rating,
    )

    risk_result = save_risk_detection(
        db=db,
        review_id=review.id,
        content=review.content,
        sentiment=sentiment,
        rating=review.rating,
    )

    review.is_analyzed = True
    review.updated_at = datetime.utcnow()

    db.flush()

    return {
        "review": review,
        "ai_result": ai_result,
        "analysis": analysis,
        "issues": issue_results,
        "risk": risk_result,
    }


def complete_existing_review_analysis(
    db: Session,
    review: Review,
    *, ai_result: dict | None = None,
):
    """
    Hoàn thiện dữ liệu phân tích của review cũ.

    Quy tắc:

    - Nếu đã có ReviewAnalysis:
        Không chạy model lại.

    - Nếu chưa có ReviewAnalysis:
        Chạy model để hoàn thiện.

    - Nếu Issue thiếu:
        Bổ sung Issue.

    - Nếu Risk thiếu:
        Bổ sung Risk.
    """

    if review.analysis:

        sentiment = review.analysis.sentiment

    else:

        if ai_result is None:
            ai_result = predict_sentiment(review.content, rating=review.rating)

        if not isinstance(ai_result, dict):
            raise ValueError(
                "predict_sentiment() must return a dictionary"
            )

        create_review_analysis(
            db=db,
            review=review,
            ai_result=ai_result,
        )

        final_result = ai_result.get(
            "final",
            {},
        )

        sentiment = final_result.get(
            "sentiment"
        )

    issue_results = []

    issue_assessment = review.issue_assessment or {}
    if not review.issue_analysis or issue_assessment.get("rule_version") != ISSUE_RULES["rule_version"]:

        issue_results = save_issue_analysis(
            db=db,
            review_id=review.id,
            content=review.content,
            sentiment=sentiment,
            rating=review.rating,
        )

    risk_result = review.risk_detection

    if not risk_result or risk_result.rule_version != RISK_RULE_VERSION:

        risk_result = save_risk_detection(
            db=db,
            review_id=review.id,
            content=review.content,
            sentiment=sentiment,
            rating=review.rating,
        )

    if review.analysis:

        review.is_analyzed = True
        review.updated_at = datetime.utcnow()

    db.flush()

    return {
        "review": review,
        "ai_result": ai_result,
        "analysis": review.analysis,
        "issues": issue_results,
        "risk": risk_result,
    }
