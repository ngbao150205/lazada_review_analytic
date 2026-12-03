"""Product endpoints; services own analysis, persistence and transactions."""

from fastapi import APIRouter, Depends, Query
from requests import RequestException
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user, get_db, require_owned_product
from app.errors import ApplicationError, NotFound, OperationFailed, UpstreamUnavailable
from app.schemas.collection import CollectionConfigResponse
from app.schemas.product import (
    AnalyzeProductRequest,
    AnalyzeProductResponse,
    ProductAnalysisResponse,
    ProductListResponse,
)
from app.schemas.review import ProductReviewsResponse
from app.services.analysis import product_pipeline
from app.services.analysis.dashboard_service import get_product_analysis
from app.services.collection.crawler_client import CrawlerServiceError
from app.services.products import product_service as product_records
from app.services.products.review_service import get_product_reviews
from database.models import User


router = APIRouter(
    prefix="/products", tags=["Products"], dependencies=[Depends(get_current_user)],
)


@router.get("/collection-config", response_model=CollectionConfigResponse, response_model_exclude_unset=True)
def collection_config():
    return {"provider": "crawler"}


@router.get("", response_model=ProductListResponse, response_model_exclude_unset=True)
@router.get("/", response_model=ProductListResponse, response_model_exclude_unset=True)
def list_products(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return product_records.list_owned_products(db, owner_id=user.id)


@router.post("/analyze", response_model=AnalyzeProductResponse, response_model_exclude_unset=True)
def analyze_product(
    request: AnalyzeProductRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    try:
        return product_pipeline.analyze_product(db=db, url=request.url, owner_id=user.id)
    except (ApplicationError, CrawlerServiceError):
        raise
    except (RequestException, ValueError) as error:
        raise UpstreamUnavailable("Không thể phân tích dữ liệu từ dịch vụ thu thập hoặc AI. Vui lòng thử lại.") from error
    except Exception as error:
        raise OperationFailed("Không thể hoàn tất phân tích sản phẩm. Vui lòng thử lại.") from error


@router.get(
    "/{product_id}/analysis", response_model=ProductAnalysisResponse, response_model_exclude_unset=True,
    dependencies=[Depends(require_owned_product)],
)
def get_analysis(
    product_id: int,
    db: Session = Depends(get_db),
):
    result = get_product_analysis(db=db, product_id=product_id)
    if result is None:
        raise NotFound("Product not found")
    return result


@router.get(
    "/{product_id}/reviews", response_model=ProductReviewsResponse, response_model_exclude_unset=True,
    dependencies=[Depends(require_owned_product)],
)
def list_product_reviews(
    product_id: int,
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    rating: int | None = Query(None, ge=1, le=5),
    db: Session = Depends(get_db),
):
    result = get_product_reviews(db=db, product_id=product_id, page=page, page_size=page_size, rating=rating)
    if result is None:
        raise NotFound("Product not found")
    return result
