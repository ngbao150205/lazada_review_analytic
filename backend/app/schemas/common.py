"""Small shared types for the public JSON API."""
from typing import Literal

from pydantic import BaseModel

SentimentLabel = Literal["Positive", "Neutral", "Negative"]
IssueType = Literal["PRODUCT_QUALITY", "SHIPPING_LOGISTICS", "CUSTOMER_SERVICE_RETURNS", "PRICING_PROMOTIONS"]
DataSource = Literal["snapshot", "current", "unavailable"]


class MessageResponse(BaseModel):
    message: str


class PaginationResponse(BaseModel):
    page: int
    page_size: int
    total: int
    total_pages: int
