import { useState } from "react";
import { jsonPost, reportReasons, reportRequest, reportStatuses, type LabelReport } from "../services/reports";
import "../pages/Administration.css";

export default function ReviewReportActions({report, canReport, open, saved}: {
  report?: LabelReport; canReport: boolean; open: () => void; saved: (report: LabelReport) => void;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function cancel() {
    if (!report || busy) return;
    setBusy(true); setError("");
    try {
      saved(await reportRequest<LabelReport>(`/label-reports/${report.id}/cancel`, jsonPost({expected_created_at: report.created_at})));
    } catch (err) {setError(err instanceof Error ? err.message : "Chưa hủy được báo cáo.");}
    finally {setBusy(false);}
  }
  if (!report && !canReport) return null;
  return <div className="admin-report-action">
    {report && <div className="admin-user-report-status"><span className="product-badge">{reportStatuses[report.status]}</span>
      {report.status === "pending" && <span className="product-muted">{report.proposed_label ? `Đề xuất: ${report.proposed_label} · ` : ""}{reportReasons[report.reason as keyof typeof reportReasons] || report.reason}</span>}
      {report.confirmed_label && <span className="product-muted">Nhãn đã xác nhận: {report.confirmed_label}</span>}
    </div>}
    {report?.review_note && <p className="product-muted">{report.review_note}</p>}
    {report?.status === "pending" && <button type="button" disabled={busy} onClick={() => void cancel()} className="product-button product-button--outline">{busy ? "Đang hủy…" : "Hủy báo cáo"}</button>}
    {(!report || report.status === "cancelled") && canReport && <button type="button" onClick={open} className="product-button product-button--outline">{report ? "Gửi lại báo cáo" : "Báo sai nhãn"}</button>}
    {error && <p role="alert" className="admin-inline-error">{error}</p>}
  </div>;
}
