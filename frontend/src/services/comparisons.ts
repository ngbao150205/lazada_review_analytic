import { API_BASE_URL, apiFetch } from './http';

export type ComparisonSide = 'a' | 'b';
export type SentimentLabel = 'Positive' | 'Neutral' | 'Negative';
export type IssueType = 'PRODUCT_QUALITY' | 'SHIPPING_LOGISTICS' | 'CUSTOMER_SERVICE_RETURNS' | 'PRICING_PROMOTIONS';
export type ComparisonValue = {count: number; percentage: number | null};
export interface ComparisonMetric {
  id: string; title: string; a: ComparisonValue; b: ComparisonValue;
  delta_pp: number | null; sufficient: boolean;
  relation: 'insufficient' | 'similar' | 'a_more' | 'b_more';
}
interface ProductIdentity {id: number; name: string; total_reviews: number; analyzed_reviews: number}
interface ComparedProduct extends ProductIdentity {
  unanalyzed_reviews: number; issue_analyzed_reviews: number; reviews_with_issues: number;
  sentiments: Record<SentimentLabel, ComparisonValue>; issues: Record<IssueType, ComparisonValue>;
}
export interface ComparisonFinding {id: string; title: string; text: string; kind: 'sentiment' | 'issue'; difference: number}
interface ComparisonBase {
  id: number; created_at: string;
  window: {start_date: string | null; end_date: string | null};
}
export interface CurrentComparison extends ComparisonBase {
  format: 'sentiment_issues'; rule_version: string;
  products: Record<ComparisonSide, ComparedProduct>;
  sentiment_comparison: ComparisonMetric[]; issue_comparison: ComparisonMetric[];
  findings: {summary: string; strengths: ComparisonFinding[]; weaknesses: ComparisonFinding[]};
  counting_note: string; warnings: string[];
  policy: {min_reviews_per_product: number; difference_percentage_points: number};
}
interface LegacyComparison extends ComparisonBase {
  format: 'legacy_aspects'; products: Record<ComparisonSide, ProductIdentity>; message: string;
}
export type ProductComparison = CurrentComparison | LegacyComparison;
export interface ComparisonHistory {
  comparisons: {id: number; created_at: string; competitor_id: number; competitor_name: string; window: ComparisonBase['window']}[];
  pagination: {page: number; total: number; total_pages: number};
}
async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await apiFetch(`${API_BASE_URL}${path}`, init);
  if (!response.ok) {
    let message = `Không thể tải so sánh. HTTP ${response.status}`;
    try { const body = await response.json(); if (typeof body.detail === 'string') message = body.detail; } catch { /* use status */ }
    throw new Error(message);
  }
  return response.json();
}
export const listComparisons = (productId: string, page = 1) => request<ComparisonHistory>(`/products/${productId}/comparisons?page=${page}`);
export const getComparison = (productId: string, id: string) => request<ProductComparison>(`/products/${productId}/comparisons/${id}`);
export const createComparison = (productId: string, competitorId: string) => request<CurrentComparison>(`/products/${productId}/comparisons`, {
  method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({competitor_id: Number(competitorId)}),
});
