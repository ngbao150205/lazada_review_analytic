"""Collection metadata and JSON responses; uploaded files remain raw request bodies."""
from typing import Literal

from pydantic import BaseModel

from app.schemas.product import AnalyzeProductResponse


class CollectionConfigResponse(BaseModel):
    provider: Literal["crawler"]


class CollectionStatusResponse(BaseModel):
    status: Literal["ready"]
    max_bytes: int
    max_rows: int


class CollectionSummaryResponse(BaseModel):
    id: int
    source: str
    received: int
    accepted: int
    duplicates_in_batch: int
    blank: int
    generated_ids: int
    duplicates_in_database: int
    inserted: int


class CollectionResponse(AnalyzeProductResponse):
    collection: CollectionSummaryResponse
