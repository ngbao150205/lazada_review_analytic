import type { ProductInsights as Insights, ProductOverviewItem } from "../services/api";

function SummaryItems({items, empty}: {items: ProductOverviewItem[]; empty: string}) {
  if (!items.length) return <p className="dashboard-insights__empty-note">{empty}</p>;
  return <ul className="dashboard-insights__items">{items.map(item => <li key={item.id}>
    <span className="dashboard-insights__item-title">{item.title}.</span>{" "}
    {item.text}{item.text && item.action ? " " : ""}{item.action}
  </li>)}</ul>;
}

export default function ProductInsights({data}: {data?: Insights | null}) {
  return <section aria-labelledby="product-insights-title" className="dashboard-panel dashboard-insights">
    <header className="flex flex-wrap items-center justify-between gap-3">
      <h2 id="product-insights-title" className="dashboard-panel__title">Nhận xét tổng quan về sản phẩm</h2>
      {data && <span className="dashboard-insights__assessment" data-level={data.assessment.level}>{data.assessment.label}</span>}
    </header>
    {!data ? <p className="dashboard-insights__empty">Chưa có nhận xét tổng quan cho sản phẩm.</p> : <>
      <p className="dashboard-insights__overview">{data.overview}</p>
      <p className="dashboard-insights__basis">Tỷ lệ trong nhận xét tính trên tổng đánh giá đã lưu. Các nhóm vấn đề được tổng hợp từ kết quả issue của review Neutral/Negative.</p>
      <dl className="dashboard-insights__summary">
        <div className="sm:flex sm:gap-5" data-kind="strength"><dt className="sm:shrink-0">Điểm mạnh</dt>
          <dd className="min-w-0"><SummaryItems items={data.strengths} empty={data.assessment.level === "insufficient" ? "Chưa có kết quả cảm xúc để xác định điểm mạnh." : "Chưa ghi nhận đánh giá Positive."} /></dd></div>
        <div className="sm:flex sm:gap-5" data-kind="weakness"><dt className="sm:shrink-0">Điểm yếu</dt>
          <dd className="min-w-0"><SummaryItems items={data.weaknesses} empty={data.assessment.level === "insufficient" ? "Chưa có kết quả cảm xúc để xác định điểm yếu." : "Chưa ghi nhận đánh giá Negative hoặc nhóm vấn đề cần chú ý."} /></dd></div>
        <div className="sm:flex sm:gap-5" data-kind="priority"><dt className="sm:shrink-0">Ưu tiên xử lý</dt>
          <dd className="min-w-0"><SummaryItems items={data.priorities} empty={data.assessment.level === "insufficient"
            ? "Hoàn tất phân tích đánh giá để xác định hướng xử lý."
            : data.assessment.level === "negative" || data.assessment.level === "mixed"
            ? "Rà soát các phản hồi chưa hài lòng để xác định hướng cải thiện cụ thể."
            : "Tiếp tục duy trì trải nghiệm hiện tại và theo dõi phản hồi mới."} /></dd></div>
      </dl>
    </>}
  </section>;
}
