"""Session-authenticated admin APIs for report moderation and CSV export."""

from typing import Literal

from fastapi import APIRouter, Depends, Query, Response

from app.api.dependencies import get_admin_user, get_db
from app.schemas.label_report import (
    AdminReportListResponse,
    ApprovalInput,
    LabelReportResponse,
    ReportSummaryResponse,
)
from app.services.reports.label_report_service import (
    admin_reports,
    export_csv,
    report_summary,
    review_report,
)


router = APIRouter(
    prefix="/admin/reports",
    tags=["Report administration"],
    dependencies=[Depends(get_admin_user)],
)


@router.get("", response_model=AdminReportListResponse, response_model_exclude_unset=True)
def list_reports(status: Literal["all", "pending", "approved", "rejected"] = "pending",
            page: int = Query(1, ge=1), search: str = Query("", max_length=200),
            db=Depends(get_db), user=Depends(get_admin_user)):
    return admin_reports(db, status, page, search)


@router.get("/summary", response_model=ReportSummaryResponse)
def get_report_summary(db=Depends(get_db), user=Depends(get_admin_user)):
    return report_summary(db)


@router.post(
    "/{report_id}/review", response_model=LabelReportResponse,
    response_model_exclude_unset=True,
)
def review_label_report(report_id: int, data: ApprovalInput, db=Depends(get_db), user=Depends(get_admin_user)):
    return review_report(db, report_id, user.id, data.action, data.confirmed_label, data.note, data.expected_created_at)


@router.get("/export.csv", response_class=Response, responses={
    200: {"description": "Approved review labels as a downloadable CSV file",
          "content": {"text/csv": {"schema": {"type": "string", "format": "binary"}}}},
})
def export_reports(db=Depends(get_db), user=Depends(get_admin_user)):
    return Response(export_csv(db), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": 'attachment; filename="approved-review-labels.csv"'})
