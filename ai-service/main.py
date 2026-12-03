"""Inference API: backend review -> model preprocessing -> model prediction."""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field, model_validator

from model_loader import ModelRuntime

logger = logging.getLogger(__name__)


class ReviewRequest(BaseModel):
    text: str = Field(min_length=1, max_length=5000, description="Customer review text")
    rating: float | None = Field(default=None, ge=1, le=5, description="Metadata only; never changes the model label")


class BatchReviewRequest(ReviewRequest):
    review_id: str = Field(min_length=1, max_length=255)


class BatchRequest(BaseModel):
    reviews: list[BatchReviewRequest] = Field(min_length=1, max_length=32)

    @model_validator(mode="after")
    def unique_ids(self):
        if len({review.review_id for review in self.reviews}) != len(self.reviews):
            raise ValueError("review_id must be unique within a batch")
        return self


def create_app(runtime=None):
    serving = runtime if runtime is not None else ModelRuntime()

    @asynccontextmanager
    async def lifespan(app):
        # Fail startup when initial artifacts are invalid, rather than serving
        # requests without a model. Subsequent requests reuse the loaded model.
        serving.current()
        yield

    app = FastAPI(title="Sentiment AI Service", description="Model inference for backend reviews",
                  version="1.0.0", lifespan=lifespan)

    @app.get("/")
    def home():
        return {"service": "Sentiment AI Service", "version": "1.0.0", **serving.health()}

    @app.get("/health")
    def health():
        return serving.health()

    @app.post("/predict")
    def predict(review: ReviewRequest):
        try:
            return serving.predict(text=review.text, rating=review.rating)
        except ValueError as error:
            if str(error) == "Review text is empty after preprocessing":
                # Keep the backend's explicit 'unanalyzable review' contract.
                raise HTTPException(status_code=422, detail=str(error)) from error
            logger.exception("Invalid model output")
            raise HTTPException(status_code=500, detail="Model inference failed") from error
        except Exception as error:
            logger.exception("Model inference failed")
            raise HTTPException(status_code=500, detail="Model inference failed") from error

    @app.post("/predict-batch")
    def predict_batch(batch: BatchRequest):
        try:
            return serving.predict_batch([review.model_dump() for review in batch.reviews])
        except Exception as error:
            logger.exception("Batch model inference failed")
            raise HTTPException(status_code=500, detail="Model inference failed") from error

    return app


app = create_app()
