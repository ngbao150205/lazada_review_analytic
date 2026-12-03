"""Product requests, listing/dashboard responses and analysis operation results."""
from datetime import datetime

from pydantic import BaseModel

from app.schemas.analysis import SentimentTrendPointResponse, AnalysisSummaryResponse, DashboardAnalysisResponse
from app.schemas.review import AnalyzedReviewResponse


class AnalyzeProductRequest(BaseModel):
    url: str


class ProductResponse(BaseModel):
    id: int
    platform_product_id: str
    platform: str
    name: str | None
    url: str | None
    seller_name: str | None
    rating: float | None
    product_type: str | None
    total_reviews: int
    is_active: bool
    created_at: datetime | None
    updated_at: datetime | None
    last_crawled_at: datetime | None


class ProductListItemResponse(ProductResponse):
    stored_total_reviews: int


class ProductListResponse(BaseModel):
    products: list[ProductListItemResponse]


class ProductAnalysisResponse(BaseModel):
    product: ProductResponse
    analysis: DashboardAnalysisResponse
    sentiment_trend: list[SentimentTrendPointResponse]


class AnalyzeProductResponse(BaseModel):
    product_id: str
    platform: str
    product_db_id: int
    product_name: str
    product_type: str | None
    is_new_product: bool
    existing_reviews: int
    inserted_reviews: int
    crawl_status: str | None
    crawl_source: str | None
    collection_provider: str
    browser_error: str | None
    crawl_error: str | None
    crawl_error_code: str | None
    curl_error_code: int | None
    upstream_status: int | None
    request_attempts: int | None
    total_reviews_available: int | None
    pages_attempted: int | None
    pages_fetched: int | None
    missing_pages: list[int]
    completed_stars: list[int]
    incomplete_stars: list[int]
    requires_verification: bool
    resume_from_page: int | None
    cached_reviews: int
    newly_fetched_reviews: int
    cache_hit: bool
    cache_reason: str | None
    retry_after_seconds: int
    crawled_reviews: int
    new_reviews: int
    processed_existing_reviews: int
    skipped_reviews: int
    failed_reviews: int
    unanalyzable_reviews: int
    unanalyzable_review_ids: list[str]
    analysis: AnalysisSummaryResponse
    reviews: list[AnalyzedReviewResponse]
