import { useEffect, useState } from "react";
import { Link, useLocation, useParams, useSearchParams } from "react-router-dom";
import { ArrowRight, Clock, Loader2 } from "lucide-react";
import SentimentChart from "../components/SentimentChart";
import IssueChart from "../components/IssueChart";
import ProductInsights from "../components/ProductInsights";
import "./Dashboard.css";
import { AnalysisTrendChart, RatingChart, RiskChart } from "../components/DashboardCharts";
import { getProductAnalysis, type ProductAnalysisApiResponse } from "../services/api";

function formatDate(value?: string | null): string {
  if (!value) return "Dữ liệu hiện có";
  const date = new Date(/(?:Z|[+-]\d{2}:\d{2})$/.test(value) ? value : `${value}Z`);
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString("vi-VN", {
    hour: "2-digit", minute: "2-digit", day: "2-digit", month: "2-digit", year: "numeric",
  });
}

function Dashboard() {
  const location = useLocation();
  const crawlWarning = (location.state as { crawlWarning?: string } | null)?.crawlWarning;
  const { productId: routeProductId } = useParams();
  const [searchParams] = useSearchParams();
  const productId = routeProductId || searchParams.get("productId");
  const [data, setData] = useState<ProductAnalysisApiResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [retry, setRetry] = useState(0);
  useEffect(() => {
    let ignore = false;
    if (!productId) {
      setData(null);
      setLoading(false);
      return;
    }
    setLoading(true);
    setError("");
    getProductAnalysis(productId)
      .then((response) => {
        if (ignore) return;
        setData(response);
        localStorage.removeItem("activeProductId");
      })
      .catch((err: unknown) => {
        if (ignore) return;
        setData(null);
        setError(err instanceof Error ? err.message : "Không thể tải dữ liệu phân tích sản phẩm.");
      })
      .finally(() => { if (!ignore) setLoading(false); });
    return () => { ignore = true; };
  }, [productId, retry]);

  if (!productId || (!loading && !data)) {
    return <div className="dashboard-page dashboard-state">
      <h1>{!productId ? "Chưa chọn sản phẩm" : "Chưa thể tải dashboard"}</h1>
      <p role={error ? "alert" : undefined}>{error || "Chọn sản phẩm từ lịch sử hoặc bắt đầu một phân tích mới."}</p>
      <div className="dashboard-actions">
        {error && <button type="button" onClick={() => setRetry(value => value + 1)} className="dashboard-button dashboard-button--outline">Thử lại</button>}
        <Link to="/history" className="dashboard-button dashboard-button--dark">Chọn sản phẩm <ArrowRight aria-hidden="true" size={16} strokeWidth={1.5} /></Link>
      </div>
    </div>;
  }

  if (loading || !data) return <div role="status" className="dashboard-page dashboard-state"><Loader2 aria-hidden="true" size={26} strokeWidth={1.5} className="dashboard-spinner" /><p>Đang tải dữ liệu dashboard…</p></div>;

  const { analysis, product, sentiment_trend } = data;
  const rating = analysis.rating_summary;

  return <div className="dashboard-page">
    {crawlWarning && <p role="status" className="dashboard-notice">{crawlWarning}</p>}
    <header className="dashboard-heading">
      <div><h1>{product.name || "Sản phẩm"}</h1></div>
      <div className="dashboard-product-tags"><span>{product.platform === "import" ? "Dữ liệu từ file" : product.platform}</span></div>
    </header>

    <section aria-label="Kết quả mới nhất" className="dashboard-snapshot">
      <div className="dashboard-snapshot__identity"><span aria-hidden="true" className="dashboard-snapshot__icon"><Clock size={19} strokeWidth={1.5} /></span><div><p>Cập nhật gần nhất</p><strong>{formatDate(analysis.analyzed_at)}</strong></div></div>
    </section>

    <ProductInsights data={analysis.insights} />
    <SentimentChart positive={analysis.positive_count} negative={analysis.negative_count} neutral={analysis.neutral_count} />

    <div className="dashboard-section-heading"><p className="dashboard-eyebrow">Đi sâu vào dữ liệu</p><h2>Nhìn rõ từng khía cạnh.</h2></div>
    <div className="dashboard-chart-grid">
      <RatingChart summary={rating} source={analysis.rating_summary_source} />
      <IssueChart data={analysis.issue_summary} />
      <RiskChart summary={analysis.risk_summary} totalReviews={analysis.risk_total_reviews ?? analysis.total_reviews} productId={productId} source={analysis.risk_summary_source} />
      <AnalysisTrendChart points={sentiment_trend} />
    </div>

    <footer className="dashboard-footnote"><p>Kết quả phản ánh tập đánh giá đã thu thập. Đối chiếu với nội dung bình luận để hiểu đầy đủ trải nghiệm của khách hàng.</p></footer>
  </div>;
}

export default Dashboard;
