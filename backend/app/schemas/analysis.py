"""Latest dashboard aggregates and lightweight sentiment trends."""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from app.schemas.common import DataSource, IssueType


class RatingSummaryResponse(BaseModel):
    counts: dict[str, int]
    rated_reviews: int
    unrated_reviews: int
    average_rating: float | None


class OverviewAssessmentResponse(BaseModel):
    level: Literal["insufficient", "very_positive", "positive", "neutral", "negative", "mixed"]
    label: str


class OverviewItemResponse(BaseModel):
    id: str
    title: str
    text: str | None = None
    action: str | None = None


class ProductInsightsResponse(BaseModel):
    rule_version: str
    overview: str
    assessment: OverviewAssessmentResponse
    strengths: list[OverviewItemResponse]
    weaknesses: list[OverviewItemResponse]
    priorities: list[OverviewItemResponse]
    priority_source: Literal["risk", "weakness", "none"]


class SentimentSummaryResponse(BaseModel):
    total_reviews: int
    analyzed_reviews: int
    positive_count: int
    negative_count: int
    neutral_count: int
    positive_rate: float
    negative_rate: float
    neutral_rate: float
    issue_summary: dict[IssueType, int]
    risk_summary: dict[str, int]
    rating_summary: RatingSummaryResponse | None


class AnalysisSummaryResponse(SentimentSummaryResponse):
    insights: ProductInsightsResponse | None


class DashboardAnalysisResponse(AnalysisSummaryResponse):
    risk_summary_source: DataSource
    risk_total_reviews: int
    analyzed_at: datetime | None
    rating_summary_source: DataSource
    insights_source: DataSource


class SentimentTrendPointResponse(BaseModel):
    id: int
    analyzed_at: datetime
    total_reviews: int
    analyzed_reviews: int
    positive_rate: float
    negative_rate: float
    neutral_rate: float
