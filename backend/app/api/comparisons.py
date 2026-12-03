"""Authenticated, immutable comparisons scoped to the base product's owner."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user, get_db, require_owned_product
from app.errors import ApplicationError, OperationFailed
from app.schemas.comparison import (
    ComparisonHistoryResponse,
    ComparisonRequest,
    ComparisonResponse,
    CurrentComparisonResponse,
)
from app.services.comparison import comparison_service
from database.models import User


router = APIRouter(prefix="/products/{product_id}/comparisons", tags=["Product comparisons"])


@router.post("", status_code=201, response_model=CurrentComparisonResponse, response_model_exclude_unset=True)
def create_comparison(
    product_id: int,
    request: ComparisonRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    try:
        return comparison_service.create_comparison(
            db, product_id, request.competitor_id, owner_id=user.id,
            start_date=request.start_date, end_date=request.end_date,
        )
    except ApplicationError:
        raise
    except Exception as error:
        raise OperationFailed("Không thể lưu so sánh. Vui lòng thử lại.") from error


@router.get(
    "", response_model=ComparisonHistoryResponse, response_model_exclude_unset=True,
    dependencies=[Depends(require_owned_product)],
)
def list_comparisons(
    product_id: int,
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=50),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return comparison_service.list_comparisons(db, product_id, owner_id=user.id, page=page, page_size=page_size)


@router.get("/{comparison_id}", response_model=ComparisonResponse, response_model_exclude_unset=True)
def get_comparison(
    product_id: int,
    comparison_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    row = comparison_service.owned_comparison(db, product_id, comparison_id, user.id)
    return comparison_service.public_comparison(row)
