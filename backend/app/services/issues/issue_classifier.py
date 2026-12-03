"""Classify concrete review issues; pure text/rule logic with no database writes."""

from collections import Counter
import math
from pathlib import Path
from typing import Any

from app.services.issues.issue_evidence import (
    build_issue_evidence,
    keyword_pattern,
    normalize_issue_text,
)
from app.services.issues.issue_rule_config import (
    load_issue_rules as load_config,
    validate_issue_rules,
)
from app.services.text.review_context import CONTEXT_RULES


RULE_FILE = Path(__file__).resolve().parents[2] / "rules" / "issue_rules.json"


def load_issue_rules():
    return load_config(RULE_FILE)


ISSUE_RULES = load_issue_rules()
PRODUCT_QUALITY = "PRODUCT_QUALITY"
SHIPPING_LOGISTICS = "SHIPPING_LOGISTICS"
CUSTOMER_SERVICE_RETURNS = "CUSTOMER_SERVICE_RETURNS"
PRICING_PROMOTIONS = "PRICING_PROMOTIONS"
ISSUE_LABELS = {
    PRODUCT_QUALITY: "Chất lượng sản phẩm", SHIPPING_LOGISTICS: "Giao hàng và vận chuyển",
    CUSTOMER_SERVICE_RETURNS: "Dịch vụ khách hàng và đổi trả", PRICING_PROMOTIONS: "Giá cả và khuyến mãi",
}
VALID_ISSUE_TYPES = set(ISSUE_LABELS)


def normalize_text(text):
    return normalize_issue_text(text, ISSUE_RULES)


def normalize_sentiment(sentiment):
    return {"positive": "Positive", "tích cực": "Positive", "neutral": "Neutral",
            "trung lập": "Neutral", "negative": "Negative", "tiêu cực": "Negative"}.get(str(sentiment or "").strip().lower())


def normalize_rating(rating):
    if rating is None or isinstance(rating, bool):
        return None
    try:
        value = float(rating)
    except (TypeError, ValueError, OverflowError):
        return None
    if not math.isfinite(value) or not value.is_integer() or not 1 <= value <= 5:
        return None
    return int(value)


def contains_keyword(text, keyword):
    keyword = normalize_text(keyword)
    return bool(keyword and keyword_pattern(keyword).search(normalize_text(text)))


def _catalog():
    validate_issue_rules(ISSUE_RULES)
    # Keep each rule's own context/weight even when rules share a keyword.
    return {(rule["id"], normalize_text(keyword)): rule
            for rule in ISSUE_RULES["evidence_rules"] for keyword in rule["keywords"]}


def _review_check(sentiment, rating):
    label, stars = normalize_sentiment(sentiment), normalize_rating(rating)
    policy = ISSUE_RULES["review_policy"]
    triggers = []
    if label in policy["request_on_sentiments"]:
        triggers.append("sentiment_requests_check")
    if stars is not None and stars <= policy["low_rating_max"]:
        triggers.append("low_rating_requests_check")
    if stars is not None and ((label == "Negative" and stars >= policy["high_rating_min"])
                              or (label == "Positive" and stars <= policy["low_rating_max"])):
        triggers.append("sentiment_rating_conflict")
    return {"requested": bool(triggers), "triggers": triggers, "sentiment": label, "rating": stars}


def get_issue_evidence(content, *, sentiment=None, rating=None, context_rules=None):
    evidence = build_issue_evidence(content, _catalog(), ISSUE_RULES, context_rules if context_rules is not None else CONTEXT_RULES,
                                    pattern_rules=ISSUE_RULES["evidence_rules"])
    evidence["review_check"] = _review_check(sentiment, rating)
    return evidence


def has_explicit_issue_keyword(text):
    threshold = ISSUE_RULES["scoring"]["threshold"]
    return any(item["accepted"] and item["weight"] >= threshold for item in get_issue_evidence(text)["occurrences"])


def should_check_issue(text, sentiment, rating=None):
    if normalize_sentiment(sentiment) not in ISSUE_RULES["decision_policy"]["eligible_sentiments"]:
        return False
    return _review_check(sentiment, rating)["requested"] or has_explicit_issue_keyword(text)


def _score_evidence(evidence):
    scores = {kind: 0 for kind in ISSUE_LABELS}
    matched = {kind: [] for kind in ISSUE_LABELS}
    for item in evidence["occurrences"]:
        if item["accepted"]:
            kind, keyword = item["issue_type"], item["keyword"]
            scores[kind] = max(scores[kind], item["weight"])
            if keyword not in matched[kind]:
                matched[kind].append(keyword)
    return scores, matched


def score_issues(content, sentiment=None, rating=None):
    """Diagnostic text weights only; assess_issues applies the final sentiment policy."""
    return _score_evidence(get_issue_evidence(content, sentiment=sentiment, rating=rating))


def _keyword_summary(keywords):
    # Legacy VARCHAR(255) remains a summary; full evidence is in JSON.
    result = []
    for word in sorted(set(keywords), key=lambda value: (-len(value), value)):
        if len(", ".join(result + [word])) <= 255:
            result.append(word)
    return ", ".join(result)


def _snapshot_match(item, clauses):
    clause = clauses[item["clause_index"]]
    return {**item, "text": clause["original_text"], "original_start": clause["original_start"],
            "original_end": clause["original_end"], "issue_text": clause["issue_text"],
            "context": clause["context"], "aspect": clause["aspect"], "aspect_label": clause["aspect_label"]}


def assess_issues(content, sentiment=None, rating=None):
    validate_issue_rules(ISSUE_RULES)
    policy = ISSUE_RULES["decision_policy"]
    label = normalize_sentiment(sentiment)
    if label not in policy["eligible_sentiments"]:
        reason_code = "positive_sentiment_skipped" if label == "Positive" else "missing_or_invalid_sentiment"
        reason = ("Review Positive không áp dụng phân loại vấn đề." if label == "Positive" else
                  "Chưa có nhãn cảm xúc hợp lệ để phân loại vấn đề.")
        check = _review_check(sentiment, rating)
        return {"issues": [], "assessment": {
            "rule_version": ISSUE_RULES["rule_version"],
            "review_check": check,
            "eligible": False, "reason_code": reason_code, "reason": reason,
            "needs_review": False, "issue_count": 0, "scores": {kind: 0 for kind in ISSUE_LABELS},
            "threshold": ISSUE_RULES["scoring"]["threshold"], "has_weak_evidence": False,
        }, "trace": {"rule_version": ISSUE_RULES["rule_version"], "clauses": [], "occurrences": [],
                     "review_check": check, "skipped_reason": reason_code}}
    evidence = get_issue_evidence(content, sentiment=sentiment, rating=rating)
    scores, matched = _score_evidence(evidence)
    scoring = ISSUE_RULES["scoring"]
    detected = []
    for kind, score in scores.items():
        if score < scoring["threshold"]:
            continue
        accepted = [item for item in evidence["occurrences"] if item["issue_type"] == kind and item["accepted"]
                    and item["weight"] >= scoring["threshold"]]
        reason = f"Có bằng chứng trải nghiệm thực tế về {ISSUE_LABELS[kind].lower()}; trọng số cao nhất {score} đạt ngưỡng {scoring['threshold']}."
        details = {"rule_version": evidence["rule_version"], "context_rules_version": evidence["context_rules_version"],
                   "score": score, "threshold": scoring["threshold"],
                   "aggregation": scoring["aggregation"], "reason_code": "actual_rule_weight_meets_threshold", "reason": reason,
                   "classification_source": "text_rule",
                   "review_check": evidence["review_check"],
                   "matches": [_snapshot_match(item, evidence["clauses"]) for item in accepted],
                   "decisive_rule_ids": sorted({rid for item in accepted if item["weight"] == score
                                                for rid in (item['rule_id'], item.get('routing_rule_id')) if rid}),
                   "supporting_matches": [_snapshot_match(item, evidence["clauses"]) for item in evidence["occurrences"]
                                          if item["issue_type"] == kind and item["accepted"] and item["weight"] < scoring["threshold"]],
                   "excluded_occurrences": [_snapshot_match(item, evidence["clauses"]) for item in evidence["occurrences"]
                                            if item["issue_type"] == kind and not item["accepted"]]}
        detected.append({"issue_type": kind, "matched_keyword": _keyword_summary([item["keyword"] for item in accepted]), "score": score, "evidence": details})
    detected.sort(key=lambda item: item["score"], reverse=True)
    weak = any(item["accepted"] and item["weight"] < scoring["threshold"] for item in evidence["occurrences"])
    needs_review = not detected and (evidence["review_check"]["requested"] or weak)
    assessment = {"rule_version": evidence["rule_version"],
                  "review_check": evidence["review_check"],
                  "eligible": True,
                  "needs_review": needs_review, "issue_count": len(detected), "scores": scores,
                  "threshold": scoring["threshold"], "has_weak_evidence": weak,
                  "reason": "Nội dung cần kiểm tra thêm; chưa đủ bằng chứng xác định vấn đề cụ thể." if needs_review else
                            "Đã xác định vấn đề từ bằng chứng trong nội dung." if detected else "Chưa có bằng chứng đủ mạnh để xác định vấn đề."}
    return {"issues": detected, "assessment": assessment, "trace": evidence}


def detect_issues(content, sentiment=None, rating=None):
    return assess_issues(content, sentiment, rating)["issues"]


def count_detected_issues(detected_issues: list[dict[str, Any]]) -> dict[str, int]:
    """Count detected issue types from memory."""
    counter = Counter()
    for issue in detected_issues:
        issue_type = issue.get('issue_type')
        if issue_type:
            counter[issue_type] += 1
    return dict(counter)
