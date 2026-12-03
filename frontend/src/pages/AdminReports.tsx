import { useEffect, useState } from "react";
import { ProductPagination } from "../components/ProductPageUI";
import { downloadApprovedCsv, jsonPost, reportReasons, reportRequest, reportStatuses,
  type LabelReport, type ReportSummary, type SentimentLabel } from "../services/reports";
import "./ProductPages.css";
import "./Administration.css";

const statuses = {pending: reportStatuses.pending, approved: reportStatuses.approved, rejected: reportStatuses.rejected, all: "Tất cả báo cáo"};
const stamp = (report: LabelReport) => `${report.id}-${report.created_at}`;

export default function AdminReports() {
  const [summary, setSummary] = useState<ReportSummary | null>(null);
  const [reports, setReports] = useState<LabelReport[]>([]);
  const [status, setStatus] = useState("pending");
  const [search, setSearch] = useState("");
  const [query, setQuery] = useState("");
  const [page, setPage] = useState(1);
  const [pages, setPages] = useState(1);
  const [total, setTotal] = useState(0);
  const [revision, setRevision] = useState(0);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const [labels, setLabels] = useState<Record<string, string>>({});
  const [notes, setNotes] = useState<Record<string, string>>({});
  useEffect(() => {const timer = window.setTimeout(() => {setQuery(search); setPage(1);}, 300); return () => clearTimeout(timer);}, [search]);
  useEffect(() => {
    let ignore = false;
    setLoading(true);
    async function load() {
      try {
        const [overview, listing] = await Promise.all([
          reportRequest<ReportSummary>("/admin/reports/summary"),
          reportRequest<{reports: LabelReport[]; total: number; total_pages: number}>(`/admin/reports?${new URLSearchParams({status, search: query, page: String(page)})}`),
        ]);
        if (!ignore) {
          setSummary(overview); setReports(listing.reports); setTotal(listing.total);
          const count = Math.max(1, listing.total_pages); setPages(count); if (page > count) setPage(count);
          setLoadError("");
        }
      } catch (err) {if (!ignore) setLoadError(err instanceof Error ? err.message : "Không tải được báo cáo.");}
      finally {if (!ignore) setLoading(false);}
    }
    void load(); const timer = window.setInterval(() => void load(), 10000);
    return () => {ignore = true; clearInterval(timer);};
  }, [status, query, page, revision]);
  async function action(work: () => Promise<unknown>, success: string) {
    if (busy) return;
    setBusy(true); setError(""); setMessage("");
    try {await work(); setMessage(success);}
    catch (err) {setError(err instanceof Error ? err.message : "Không thực hiện được thao tác.");}
    finally {setBusy(false); setRevision(value => value + 1);}
  }
  function decide(report: LabelReport, actionName: "approve" | "reject") {
    const key = stamp(report);
    const label = labels[key] ?? report.proposed_label ?? "";
    if (actionName === "approve" && !label) {setError("Chọn nhãn đúng trước khi xác nhận."); return;}
    void action(() => reportRequest(`/admin/reports/${report.id}/review`, jsonPost({
      action: actionName, confirmed_label: label || null, note: notes[key] || "", expected_created_at: report.created_at,
    })), actionName === "approve" ? "Đã xác nhận nhãn và lưu vào tập dữ liệu để xuất CSV." : "Đã lưu kết quả kiểm tra báo cáo.");
  }
  return <div className="admin-page product-page">
    <header className="admin-heading"><p className="admin-eyebrow">Quản trị hệ thống</p><h1>Báo cáo sai nhãn.</h1><p>Kiểm tra phản hồi, xác nhận nhãn đúng và tổng hợp dữ liệu để nâng cấp model trong tương lai.</p></header>
    {loadError && <p role="alert" className="admin-notice admin-notice--error">{loadError}</p>}
    {error && <p role="alert" className="admin-notice admin-notice--error">{error}</p>}
    {message && <p role="status" className="admin-notice">{message}</p>}
    {summary && <div className="admin-stats"><div><span>Chờ kiểm tra</span><strong>{summary.pending}</strong></div><div><span>Báo cáo đã xác nhận</span><strong>{summary.approved}</strong></div><div><span>Nội dung đã tổng hợp</span><strong>{summary.curated_examples}</strong></div></div>}
    <section className="admin-panel" aria-labelledby="curated-title"><div className="admin-toolbar"><div><h2 id="curated-title">Dữ liệu đã duyệt</h2><p className="admin-muted">Chỉ xuất nội dung có nhãn đã được quản trị viên xác nhận. Các nội dung trùng được tổng hợp thành một mẫu.</p></div><button type="button" className="product-button product-button--dark" disabled={busy || !summary?.curated_examples} onClick={() => void action(downloadApprovedCsv, "Đã xuất CSV các nhãn được xác nhận.")}>Xuất CSV đã duyệt</button></div>
      <div className="admin-label-counts">{(["Positive", "Neutral", "Negative"] as const).map(label => <span key={label}>{label}<strong>{summary?.labels[label] || 0}</strong></span>)}</div>
      <p className="admin-muted">Duyệt báo cáo chỉ lưu nhãn để xuất dữ liệu; kết quả model và dashboard hiện tại được giữ nguyên.</p>
    </section>
    <section className="admin-panel" aria-labelledby="reports-title"><div className="admin-toolbar"><h2 id="reports-title">Báo cáo từ người dùng</h2><div className="admin-filters"><label className="sr-only" htmlFor="admin-report-status">Trạng thái báo cáo</label><select id="admin-report-status" className="product-select" value={status} onChange={event => {setStatus(event.target.value); setPage(1);}}>{Object.entries(statuses).map(([key, title]) => <option key={key} value={key}>{title}</option>)}</select><label className="sr-only" htmlFor="admin-report-search">Tìm báo cáo</label><input id="admin-report-search" className="product-input" placeholder="Nội dung, tên hoặc email người gửi…" maxLength={200} value={search} onChange={event => setSearch(event.target.value)} /></div></div>
      <p role="status" className="admin-muted">{loading && !summary ? "Đang tải báo cáo…" : `${total} báo cáo phù hợp`}</p>
      {!loading && !reports.length && !loadError && <p className="admin-empty">Không có báo cáo trong danh sách này. Báo cáo người dùng đã hủy không được đưa vào danh sách duyệt.</p>}
      <div className="admin-report-list">{reports.map(report => {
        const key = stamp(report);
        return <article key={key} className="admin-report"><div className="admin-toolbar"><div><h3>{report.reporter_name || "Người dùng"}</h3><p className="admin-muted">{report.reporter_email} · {new Date(report.created_at).toLocaleString("vi-VN")}</p></div><span className="product-badge">{reportStatuses[report.status]}</span></div>
          <p className="admin-quote">{report.content}</p>
          <dl className="admin-report-meta"><div><dt>Nhãn model</dt><dd>{report.prediction.sentiment}</dd></div><div><dt>Người dùng đề xuất</dt><dd>{report.proposed_label || "Chưa xác định"}</dd></div><div><dt>Lý do</dt><dd>{reportReasons[report.reason as keyof typeof reportReasons] || report.reason}</dd></div><div><dt>Phiên bản model</dt><dd>{report.prediction.model_name || "Chưa rõ"}</dd></div></dl>
          {report.note && <p className="admin-muted">Ghi chú người gửi: {report.note}</p>}
          {report.status === "pending" ? <div className="admin-form"><label htmlFor={`confirmed-${report.id}`}>Nhãn đúng<select id={`confirmed-${report.id}`} value={labels[key] ?? report.proposed_label ?? ""} disabled={busy} onChange={event => setLabels(previous => ({...previous, [key]: event.target.value as SentimentLabel}))}><option value="">Chọn nhãn để xác nhận</option>{["Positive", "Neutral", "Negative"].map(label => <option key={label}>{label}</option>)}</select></label><label htmlFor={`note-${report.id}`}>Nhận xét khi kiểm tra<textarea id={`note-${report.id}`} rows={2} maxLength={2000} value={notes[key] || ""} disabled={busy} onChange={event => setNotes(previous => ({...previous, [key]: event.target.value}))} /></label><div className="admin-actions"><button type="button" className="product-button product-button--outline" disabled={busy} onClick={() => decide(report, "reject")}>Không chấp nhận</button><button type="button" className="product-button product-button--dark" disabled={busy} onClick={() => decide(report, "approve")}>Xác nhận và tổng hợp</button></div></div>
            : <p className="admin-muted">{report.confirmed_label && `Nhãn xác nhận: ${report.confirmed_label}. `}{report.review_note}</p>}
        </article>;
      })}</div>
      <ProductPagination page={page} totalPages={pages} onChange={setPage} label="Phân trang báo cáo" disabled={busy} />
    </section>
  </div>;
}
