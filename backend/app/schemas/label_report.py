"""Label-report inputs, frozen reports and moderation JSON responses."""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.common import SentimentLabel


class ReportInput(BaseModel):
    proposed_label: SentimentLabel | None = None
    reason: Literal["negation", "mixed", "no_experience", "slang", "other"]
    note: str = Field(default="", max_length=2000)


class ReportVersionInput(BaseModel):
    expected_created_at: datetime


class ApprovalInput(ReportVersionInput):
    action: Literal["approve", "reject"]
    confirmed_label: SentimentLabel | None = None
    note: str = Field(default="", max_length=2000)


class ReportPredictionResponse(BaseModel):
    sentiment: str
    confidence: float | None
    model_name: str | None = None
    method: str | None = None
    # Older frozen reports may contain these fields; do not invent them on new reports.
    raw_sentiment: str | None = None
    raw_confidence: float | None = None


class LabelReportResponse(BaseModel):
    id: int
    review_id: int | None
    product_id: int | None
    reporter_id: int
    content: str
    rating: int | None
    prediction: ReportPredictionResponse
    proposed_label: SentimentLabel | None
    reason: str
    note: str
    status: Literal["pending", "approved", "rejected", "cancelled"]
    confirmed_label: SentimentLabel | None
    review_note: str
    created_at: datetime
    reviewed_at: datetime | None


class UserReportListResponse(BaseModel):
    reports: list[LabelReportResponse]


class AdminReportResponse(LabelReportResponse):
    reporter_name: str
    reporter_email: str


class AdminReportListResponse(BaseModel):
    reports: list[AdminReportResponse]
    page: int
    total: int
    total_pages: int


class ReportSummaryResponse(BaseModel):
    pending: int
    approved: int
    rejected: int
    curated_examples: int
    labels: dict[SentimentLabel, int]
