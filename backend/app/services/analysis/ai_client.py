import math
import os

from dotenv import load_dotenv
import requests


load_dotenv()


AI_URL = os.getenv("AI_SERVICE_URL", "http://localhost:8001")
SENTIMENT_MODE = "model_only"
PREDICTION_BATCH_SIZE = 32


class UnanalyzableReview(ValueError):
    """The review has no text usable by the sentiment model."""


def predict_sentiment(
    text: str,
    rating: int | float | None = None
):
    if not text or not text.strip():
        raise UnanalyzableReview("Review text is empty after preprocessing")

    payload = {
        "text": text
    }

    if rating is not None:
        payload["rating"] = rating

    response = requests.post(
        f"{AI_URL}/predict",
        json=payload,
        timeout=60
    )

    if response.status_code == 422:
        try:
            detail = response.json().get("detail")
        except (ValueError, AttributeError):
            detail = None
        if detail == "Review text is empty after preprocessing":
            raise UnanalyzableReview(detail)

    response.raise_for_status()

    return _validated_prediction(response.json())


def _model_name(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("AI result must include a non-empty model_name")
    return value


def _validated_prediction(ai_result):
    """Read the compact wire format and build minimal backend persistence data."""
    if not isinstance(ai_result, dict):
        raise ValueError("AI result must be a dictionary")
    model_name = _model_name(ai_result.get("model_name"))
    sentiment = ai_result.get("sentiment")
    if not isinstance(sentiment, str) or sentiment not in {"Positive", "Negative", "Neutral"}:
        raise ValueError("AI model result has an invalid sentiment")
    try:
        if isinstance(ai_result.get("confidence"), bool):
            raise ValueError("Boolean confidence is not a probability")
        confidence = float(ai_result["confidence"])
    except (KeyError, TypeError, ValueError, OverflowError) as error:
        raise ValueError("AI model result has an invalid confidence") from error
    if not math.isfinite(confidence) or not 0 <= confidence <= 1:
        raise ValueError("AI model confidence must be between 0 and 1")

    # 'final' is an internal backend structure, never part of the AI response.
    # It preserves existing consumers without duplicating review text or scores.
    return {"final": {"sentiment": sentiment, "confidence": confidence,
                      "model_name": model_name, "method": SENTIMENT_MODE,
                      "sentiment_mode": SENTIMENT_MODE, "confidence_source": "model_probability"}}


def predict_sentiments(reviews: list[dict]) -> list[dict | UnanalyzableReview]:
    """Predict up to 32 reviews, mapping validated results by stable review ID."""
    if not reviews:
        return []
    if len(reviews) > PREDICTION_BATCH_SIZE:
        raise ValueError("A prediction batch cannot exceed 32 reviews")
    ids = [review["review_id"] for review in reviews]
    if any(not isinstance(key, str) or not key for key in ids) or len(set(ids)) != len(ids):
        raise ValueError("Prediction batch review IDs must be non-empty unique strings")
    results, pending = {}, []
    for review in reviews:
        text = review.get("text")
        if not text or not text.strip():
            results[review["review_id"]] = UnanalyzableReview("Review text is empty after preprocessing")
        else:
            pending.append(review)
    if pending:
        response = requests.post(f"{AI_URL}/predict-batch", json={"reviews": pending}, timeout=(5, 180))
        response.raise_for_status()
        data = response.json()
        if not isinstance(data, dict):
            raise ValueError("AI batch result must be a dictionary")
        model_name = _model_name(data.get("model_name"))
        rows = data.get("results")
        if not isinstance(rows, list) or len(rows) != len(pending):
            raise ValueError("AI batch result has an invalid review count")
        expected = {review["review_id"]: review for review in pending}
        seen = set()
        for row in rows:
            key = row.get("review_id") if isinstance(row, dict) else None
            if not isinstance(key, str) or key not in expected or key in seen:
                raise ValueError("AI batch result has missing, duplicate or unknown review IDs")
            seen.add(key)
            if "error" in row:
                error = row["error"]
                if error != "unanalyzable_text":
                    raise ValueError("AI batch result has an unexpected review error")
                if set(row) != {"review_id", "error"}:
                    raise ValueError("AI batch result contains both an error and prediction data")
                results[key] = UnanalyzableReview("Review text is empty after preprocessing")
            else:
                results[key] = _validated_prediction({"model_name": model_name,
                    "sentiment": row.get("sentiment"), "confidence": row.get("confidence")})
    return [results[key] for key in ids]
