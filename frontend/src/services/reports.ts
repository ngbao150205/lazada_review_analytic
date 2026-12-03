import { API_BASE_URL, apiFetch } from "./http";
import type { ProductReview } from "./api";

export type SentimentLabel = "Positive" | "Neutral" | "Negative";
export type LabelReport = {
  id: number; review_id: number | null; product_id: number | null; content: string; rating: number | null;
  prediction: {sentiment: string; confidence: number; model_name?: string; method?: string};
  proposed_label: SentimentLabel | null; reason: string; note: string;
  status: "pending" | "approved" | "rejected" | "cancelled"; confirmed_label: SentimentLabel | null;
  review_note: string; created_at: string; reviewed_at: string | null;
  reporter_name?: string; reporter_email?: string;
};
export type ReportSummary = {pending: number; approved: number; rejected: number; curated_examples: number; labels: Record<string, number>};
export const reportStatuses = {pending: "Chờ kiểm tra", approved: "Đã xác nhận", rejected: "Không chấp nhận", cancelled: "Đã hủy"};
export const reportReasons = {negation: "Hiểu sai phủ định", mixed: "Có cả khen và chê", no_experience: "Chưa trải nghiệm / quảng cáo", slang: "Viết tắt, tiếng lóng, mỉa mai", other: "Lý do khác"};
export async function reportRequest<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await apiFetch(API_BASE_URL + path, init);
  const data = await response.json().catch(() => null);
  if (!response.ok) throw new Error(typeof data?.detail === "string" ? data.detail : `Không thể thực hiện. HTTP ${response.status}`);
  return data;
}
export const jsonPost = (body: unknown): RequestInit => ({method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)});
export function currentReport(review: ProductReview, reports: LabelReport[]): LabelReport | undefined {
  const sentiment = typeof review.sentiment === "object" ? review.sentiment : null;
  return reports.find(report => report.review_id === review.id && report.content === review.content &&
    report.rating === review.rating && report.prediction.sentiment === sentiment?.sentiment &&
    report.prediction.model_name === sentiment?.model_version && report.prediction.method === sentiment?.method &&
    report.prediction.confidence === sentiment?.confidence);
}
export async function downloadApprovedCsv() {
  const response = await apiFetch(API_BASE_URL + "/admin/reports/export.csv");
  if (!response.ok) {
    const data = await response.json().catch(() => null);
    throw new Error(typeof data?.detail === "string" ? data.detail : "Không xuất được CSV.");
  }
  const url = URL.createObjectURL(await response.blob());
  const link = document.createElement("a");
  link.href = url; link.download = "approved-review-labels.csv";
  document.body.appendChild(link); link.click(); link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
