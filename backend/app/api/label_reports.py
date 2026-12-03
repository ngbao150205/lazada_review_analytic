"""Authenticated users can submit, view and cancel their own label reports."""

from fastapi import APIRouter, Depends

from app.api.dependencies import get_current_user, get_db
from app.schemas.label_report import (
    LabelReportResponse,
    ReportInput,
    ReportVersionInput,
    UserReportListResponse,
)
from app.services.reports.label_report_service import (
    cancel_report,
    create_report,
    list_user_reports,
)


router = APIRouter(tags=["Label reports"], dependencies=[Depends(get_current_user)])


@router.post(
    "/reviews/{review_id}/label-reports", status_code=201,
    response_model=LabelReportResponse,
    response_model_exclude_unset=True,
)
def create_label_report(review_id: int, data: ReportInput, db=Depends(get_db), user=Depends(get_current_user)):
    return create_report(db, user.id, review_id, data.proposed_label, data.reason, data.note)


@router.get("/label-reports", response_model=UserReportListResponse, response_model_exclude_unset=True)
def list_label_reports(product_id: int, db=Depends(get_db), user=Depends(get_current_user)):
    return list_user_reports(db, product_id, user.id)


@router.post(
    "/label-reports/{report_id}/cancel", response_model=LabelReportResponse,
    response_model_exclude_unset=True,
)
def cancel_label_report(report_id: int, data: ReportVersionInput, db=Depends(get_db), user=Depends(get_current_user)):
    return cancel_report(db, user.id, report_id, data.expected_created_at)
