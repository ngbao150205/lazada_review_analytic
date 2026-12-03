"""Comparison inputs and separate contracts for current and legacy snapshots."""
from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, model_validator

from app.schemas.common import IssueType, PaginationResponse, SentimentLabel


class ComparisonRequest(BaseModel):
    competitor_id: int = Field(gt=0)
    start_date: date | None = None
    end_date: date | None = None

    @model_validator(mode="after")
    def check_window(self):
        if self.start_date and self.end_date and self.start_date > self.end_date:
            raise ValueError("Ngày bắt đầu phải trước hoặc bằng ngày kết thúc.")
        if self.end_date == date.max:
            raise ValueError("Ngày kết thúc vượt phạm vi hỗ trợ.")
        return self


class ComparisonWindowResponse(BaseModel):
    # Some legacy snapshots have no date-window metadata.
    start_date: date | None = None
    end_date: date | None = None
    source: str | None = None


class ComparisonValueResponse(BaseModel):
    count: int
    percentage: float | None


class ComparedProductResponse(BaseModel):
    id: int
    name: str
    total_reviews: int
    analyzed_reviews: int
    unanalyzed_reviews: int
    issue_analyzed_reviews: int
    reviews_with_issues: int
    sentiments: dict[SentimentLabel, ComparisonValueResponse]
    issues: dict[IssueType, ComparisonValueResponse]
    model_versions: dict[str, int]
    issue_rule_versions: dict[str, int]


class ComparedProductsResponse(BaseModel):
    a: ComparedProductResponse
    b: ComparedProductResponse


class ComparisonMetricResponse(BaseModel):
    id: SentimentLabel | IssueType
    title: str
    a: ComparisonValueResponse
    b: ComparisonValueResponse
    delta_pp: float | None
    sufficient: bool
    relation: Literal["insufficient", "similar", "a_more", "b_more"]


class ComparisonFindingResponse(BaseModel):
    id: str
    title: str
    kind: Literal["sentiment", "issue"]
    difference: float
    text: str


class ComparisonFindingsResponse(BaseModel):
    summary: str
    strengths: list[ComparisonFindingResponse]
    weaknesses: list[ComparisonFindingResponse]


class ComparisonPolicyResponse(BaseModel):
    rule_version: str
    min_reviews_per_product: int
    difference_percentage_points: float
    max_findings: int


class CurrentComparisonResponse(BaseModel):
    id: int
    created_at: datetime
    format: Literal["sentiment_issues"]
    rule_version: str
    window: ComparisonWindowResponse
    products: ComparedProductsResponse
    sentiment_comparison: list[ComparisonMetricResponse]
    issue_comparison: list[ComparisonMetricResponse]
    findings: ComparisonFindingsResponse
    policy: ComparisonPolicyResponse
    warnings: list[str]
    counting_note: str


class LegacyComparedProductResponse(BaseModel):
    id: int | None
    name: str | None
    total_reviews: int | None
    analyzed_reviews: int | None


class LegacyComparedProductsResponse(BaseModel):
    a: LegacyComparedProductResponse
    b: LegacyComparedProductResponse


class LegacyComparisonResponse(BaseModel):
    id: int
    created_at: datetime
    format: Literal["legacy_aspects"]
    window: ComparisonWindowResponse
    products: LegacyComparedProductsResponse
    message: str


ComparisonResponse = Annotated[CurrentComparisonResponse | LegacyComparisonResponse, Field(discriminator="format")]


class ComparisonHistoryItemResponse(BaseModel):
    id: int
    created_at: datetime
    competitor_name: str
    competitor_id: int
    window: ComparisonWindowResponse


class ComparisonHistoryResponse(BaseModel):
    comparisons: list[ComparisonHistoryItemResponse]
    pagination: PaginationResponse
