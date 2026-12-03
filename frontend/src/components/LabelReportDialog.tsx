import { useEffect, useRef, useState } from "react";
import type { SyntheticEvent } from "react";
import type { ProductReview } from "../services/api";
import { jsonPost, reportRequest, reportReasons, type LabelReport, type SentimentLabel } from "../services/reports";
import "../pages/Administration.css";

export default function LabelReportDialog({review, close, saved}: {review: ProductReview; close: () => void; saved: (report: LabelReport) => void}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [label, setLabel] = useState<SentimentLabel | "">("");
  const [reason, setReason] = useState<keyof typeof reportReasons>("other");
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const sentiment = typeof review.sentiment === "object" ? review.sentiment?.sentiment : review.sentiment;
  useEffect(() => {
    const element = dialog.current;
    const previous = document.activeElement;
    const overflow = document.body.style.overflow;
    element?.showModal(); document.body.style.overflow = "hidden";
    return () => { element?.close(); document.body.style.overflow = overflow; if (previous instanceof HTMLElement && previous.isConnected) previous.focus(); };
  }, []);
  async function submit(event: SyntheticEvent<HTMLFormElement>) {
    event.preventDefault(); if (busy) return;
    setBusy(true); setError("");
    try {
      const report = await reportRequest<LabelReport>(`/reviews/${review.id}/label-reports`, jsonPost({proposed_label: label || null, reason, note}));
      saved(report); close();
    } catch (err) {setError(err instanceof Error ? err.message : "Không gửi được báo cáo.");}
    finally {setBusy(false);}
  }
  return <dialog ref={dialog} className="label-report-dialog" aria-labelledby="label-report-title" onCancel={event => {event.preventDefault(); if (!busy) close();}}>
    <div className="admin-toolbar"><h2 id="label-report-title">Báo sai nhãn cảm xúc</h2><button type="button" onClick={close} disabled={busy} className="admin-close" aria-label="Đóng báo cáo">×</button></div>
    <p className="admin-muted">{review.customer_name?.trim() || "Người mua"} · Nhãn hiện tại: <strong>{sentiment}</strong></p>
    <blockquote className="admin-quote">{review.content}</blockquote>
    <form onSubmit={submit} className="admin-form" aria-busy={busy}>
      <label htmlFor="report-label">Nhãn bạn đề xuất<select id="report-label" value={label} onChange={event => setLabel(event.target.value as SentimentLabel | "")} disabled={busy}><option value="">Chưa xác định được</option>{["Positive", "Neutral", "Negative"].map(item => <option key={item}>{item}</option>)}</select></label>
      <label htmlFor="report-reason">Lý do<select id="report-reason" value={reason} onChange={event => setReason(event.target.value as keyof typeof reportReasons)} disabled={busy}>{Object.entries(reportReasons).map(([key, title]) => <option key={key} value={key}>{title}</option>)}</select></label>
      <label htmlFor="report-note">Ghi chú (không bắt buộc)<textarea id="report-note" rows={3} maxLength={2000} value={note} onChange={event => setNote(event.target.value)} disabled={busy} /></label>
      <p className="admin-muted">Quản trị viên sẽ kiểm tra nhãn và tổng hợp dữ liệu đã xác nhận để xuất CSV. Bạn có thể hủy báo cáo khi đang chờ kiểm tra.</p>
      {error && <p role="alert" className="admin-notice">{error}</p>}
      <div className="admin-actions"><button type="button" className="product-button product-button--outline" disabled={busy} onClick={close}>Đóng</button><button type="submit" className="product-button product-button--dark" disabled={busy}>{busy ? "Đang gửi…" : "Gửi báo cáo"}</button></div>
    </form>
  </dialog>;
}
