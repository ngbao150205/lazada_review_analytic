import type { CurrentComparison } from '../services/comparisons';

export default function ComparisonOverview({data}: {data: CurrentComparison}) {
  return <section className="comparison-overview" aria-labelledby="comparison-overview-title">
    <p className="comparison-overview__eyebrow">Sentiment và issue</p>
    <h2 id="comparison-overview-title">Nhận xét tổng quan giữa hai sản phẩm</h2>
    <div className="comparison-overview__products">{(['a', 'b'] as const).map(side => <div key={side}>
      <p>{side === 'a' ? 'Sản phẩm đang xem' : 'Sản phẩm đối chiếu'}</p><h3>{data.products[side].name}</h3>
      <span>{data.products[side].total_reviews.toLocaleString('vi-VN')} đánh giá · {data.products[side].analyzed_reviews.toLocaleString('vi-VN')} đã có nhãn</span>
    </div>)}</div>
    {data.findings.strengths.length > 0 && <div className="comparison-overview__findings"><div data-kind="strength">
      <h3>Điểm thuận lợi của sản phẩm đang xem</h3><ul>{data.findings.strengths.map(item => <li key={item.id}><h4>{item.title}</h4><p>{item.text}</p></li>)}</ul>
    </div></div>}
  </section>;
}
