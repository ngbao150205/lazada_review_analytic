"""Saved reviews and the smaller review results returned after ingestion."""
from datetime import datetime

from pydantic import BaseModel, JsonValue

from app.schemas.common import IssueType


class ReviewSentimentResponse(BaseModel):
    sentiment: str
    confidence: float | None
    model_version: str | None
    method: str | None
    # Historical model/rule traces are versioned JSON, not a fixed public schema.
    decision_details: JsonValue


class ReviewIssueResponse(BaseModel):
    id: int
    review_id: int
    issue_type: IssueType
    issue_label: str
    matched_keyword: str | None
    evidence: JsonValue


class ReviewRiskResponse(BaseModel):
    risk_flag: bool
    risk_keyword: str | None


class ProductReviewResponse(BaseModel):
    id: int
    review_id: str
    customer_name: str | None
    content: str
    rating: int | None
    review_date: datetime | None
    sentiment: ReviewSentimentResponse | None
    issues: list[ReviewIssueResponse]
    issue_assessment: JsonValue
    risk: ReviewRiskResponse


class ReviewPaginationResponse(BaseModel):
    page: int
    page_size: int
    total_reviews: int
    total_pages: int


class ProductReviewsResponse(BaseModel):
    product_id: int
    platform_product_id: str
    pagination: ReviewPaginationResponse
    reviews: list[ProductReviewResponse]


class AnalyzedSentimentResponse(BaseModel):
    sentiment: str
    confidence: float
    model_name: str | None = None
    method: str | None = None
    sentiment_mode: str | None = None
    confidence_source: str | None = None


class AnalyzedIssueResponse(BaseModel):
    issue_type: IssueType
    matched_keyword: str | None


class AnalyzedReviewResponse(BaseModel):
    review_id: str
    content: str
    rating: int | None
    sentiment: AnalyzedSentimentResponse | None
    issues: list[AnalyzedIssueResponse]
    risk: ReviewRiskResponse
    is_analyzed: bool
