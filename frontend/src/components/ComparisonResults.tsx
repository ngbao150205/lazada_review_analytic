import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import type { ComparisonMetric, CurrentComparison, ProductComparison } from '../services/comparisons';
import ComparisonOverview from './ComparisonOverview';
import { chartColors } from './chartColors';

const number = (value: number) => value.toLocaleString('vi-VN');
const percent = (value: number | null) => value == null ? 'Chưa có nhãn' : `${value.toLocaleString('vi-VN')}%`;
const issueChartLabels: Record<string, string> = {
  'Chất lượng sản phẩm': 'Chất lượng',
  'Giao hàng và vận chuyển': 'Giao hàng',
  'Dịch vụ khách hàng và đổi trả': 'Hỗ trợ / đổi trả',
  'Giá cả và khuyến mãi': 'Giá / ưu đãi',
};
export const comparisonDate = (value: string | null) => value ? new Date(/(?:Z|[+-]\d{2}:\d{2})$/.test(value) ? value : `${value}Z`).toLocaleString('vi-VN') : 'Chưa có';

function MetricTable({data, kind, title}: {data: CurrentComparison; kind: 'sentiment' | 'issue'; title: string}) {
  const rows: ComparisonMetric[] = kind === 'sentiment' ? data.sentiment_comparison : data.issue_comparison;
  return <section className="product-panel comparison-metrics" aria-labelledby={`${kind}-comparison-title`}>
    <h2 id={`${kind}-comparison-title`} className="product-panel__title">{title}</h2>
    <p className="product-muted">{kind === 'sentiment' ? 'Tỷ lệ tính trên các đánh giá đã có nhãn model của từng sản phẩm.' : 'Tỷ lệ tính trên tổng đánh giá của từng sản phẩm. Một đánh giá có thể thuộc nhiều nhóm issue; không ghi nhận issue không đồng nghĩa không có vấn đề.'}</p>
    <div className="comparison-table-scroll"><table className="comparison-metric-table"><caption className="sr-only">{title} của hai sản phẩm</caption>
      <thead><tr><th>{kind === 'sentiment' ? 'Sentiment' : 'Nhóm issue'}</th>{(['a', 'b'] as const).map(side => <th key={side}><span>{side === 'a' ? 'Đang xem' : 'Đối chiếu'}</span><strong>{data.products[side].name}</strong></th>)}<th>Chênh lệch</th></tr></thead>
      <tbody>{rows.map(row => <tr key={row.id}><th scope="row" data-sentiment={kind === 'sentiment' ? row.id.toLowerCase() : undefined}>{row.title}</th>{(['a', 'b'] as const).map(side => <td key={side}><strong>{percent(row[side].percentage)}</strong><span>{number(row[side].count)}/{number(kind === 'sentiment' ? data.products[side].analyzed_reviews : data.products[side].total_reviews)} đánh giá</span></td>)}
        <td><strong>{row.delta_pp == null ? 'Chưa có dữ liệu' : `${row.delta_pp > 0 ? '+' : ''}${row.delta_pp.toLocaleString('vi-VN')} đpt`}</strong><span>{row.relation === 'insufficient' ? 'Chưa đủ dữ liệu nhận xét' : row.relation === 'similar' ? 'Chênh lệch nhỏ' : row.relation === 'a_more' ? 'Đang xem cao hơn' : 'Đối chiếu cao hơn'}</span></td></tr>)}</tbody>
    </table></div>
    <p className="product-muted">Chênh lệch = sản phẩm đang xem trừ sản phẩm đối chiếu, tính bằng điểm phần trăm. Nhận xét cần tối thiểu {data.policy.min_reviews_per_product} đánh giá mỗi bên và chênh lệch từ {data.policy.difference_percentage_points} điểm phần trăm.{kind === 'issue' && ' Các đánh giá của cả hai bên cần có kết quả kiểm tra issue.'}</p>
  </section>;
}

function ComparisonCharts({data}: {data: CurrentComparison}) {
  const sentiments = (['a', 'b'] as const).map(side => ({name: data.products[side].name, label: side === 'a' ? 'Đang xem' : 'Đối chiếu', Positive: data.products[side].sentiments.Positive.percentage, Neutral: data.products[side].sentiments.Neutral.percentage, Negative: data.products[side].sentiments.Negative.percentage}));
  const issues = data.issue_comparison.map(row => ({name: row.title, current: row.a.percentage, competitor: row.b.percentage}));
  return <div className="comparison-charts">
    <section className="product-panel"><h2 className="product-panel__title">Phân bố sentiment</h2>
      <ul className="comparison-chart-key">{(['positive', 'neutral', 'negative'] as const).map(label => <li key={label}><span aria-hidden="true" style={{background: chartColors[label]}} />{label[0].toUpperCase() + label.slice(1)}</li>)}</ul>
      {sentiments.some(row => row.Positive != null) ? <div className="comparison-chart" role="img" aria-label="Biểu đồ phân bố Positive, Neutral, Negative; số liệu đầy đủ trong bảng sentiment"><ResponsiveContainer width="100%" height="100%"><BarChart data={sentiments} layout="vertical" margin={{left:0,right:20}}><CartesianGrid strokeDasharray="3 3" horizontal={false}/><XAxis type="number" domain={[0,100]} tickFormatter={value => `${value}%`} fontSize={11}/><YAxis type="category" dataKey="label" width={75} fontSize={12}/><Tooltip labelFormatter={(_, payload) => payload?.[0]?.payload?.name || ''} formatter={value => percent(typeof value === 'number' ? value : null)} contentStyle={{maxWidth:'min(320px, 80vw)',overflowWrap:'anywhere',whiteSpace:'normal'}}/>{(['Positive','Neutral','Negative'] as const).map(label => <Bar key={label} dataKey={label} stackId="sentiment" fill={chartColors[label.toLowerCase() as 'positive' | 'neutral' | 'negative']} maxBarSize={48}/>)}</BarChart></ResponsiveContainer></div> : <p className="product-muted">Chưa có nhãn sentiment để vẽ biểu đồ.</p>}
    </section>
    <section className="product-panel"><h2 className="product-panel__title">Tỷ lệ review ghi nhận issue</h2><ul className="comparison-chart-key">{(['a','b'] as const).map(side => <li key={side}><span aria-hidden="true" style={{background: side === 'a' ? chartColors.neutral : chartColors.purple}}/>{side === 'a' ? 'Đang xem' : 'Đối chiếu'}: {data.products[side].name}</li>)}</ul>
      <div className="comparison-chart" role="img" aria-label="Biểu đồ tỷ lệ review trong bốn nhóm issue; số liệu đầy đủ trong bảng issue"><ResponsiveContainer width="100%" height="100%"><BarChart data={issues} layout="vertical" margin={{left:0,right:20}}><CartesianGrid strokeDasharray="3 3" horizontal={false}/><XAxis type="number" domain={[0,100]} tickFormatter={value => `${value}%`} fontSize={11}/><YAxis type="category" dataKey="name" width={110} fontSize={11} tickFormatter={value => issueChartLabels[value] || value}/><Tooltip formatter={value => percent(typeof value === 'number' ? value : null)} contentStyle={{maxWidth:'min(320px, 80vw)',overflowWrap:'anywhere',whiteSpace:'normal'}}/><Bar dataKey="current" name={data.products.a.name} fill={chartColors.neutral} maxBarSize={24}/><Bar dataKey="competitor" name={data.products.b.name} fill={chartColors.purple} maxBarSize={24}/></BarChart></ResponsiveContainer></div>
    </section>
  </div>;
}

export default function ComparisonResults({data}: {data: ProductComparison}) {
  if (data.format === 'legacy_aspects') return <section className="product-panel"><h2 className="product-panel__title">Kết quả so sánh phiên bản cũ</h2><p className="product-muted">{data.products.a.name} và {data.products.b.name}</p><p className="product-notice">{data.message}</p></section>;
  return <div className="comparison-results">
    <ComparisonOverview data={data} />
    <p className="product-muted">Kết quả đã lưu #{data.id} · {comparisonDate(data.created_at)} · {data.window.start_date || data.window.end_date ? `Ngày review: ${data.window.start_date || 'không giới hạn'} → ${data.window.end_date || 'không giới hạn'}` : 'Toàn bộ đánh giá đã lưu tại lúc so sánh'}</p>
    {data.warnings.length > 0 && <div role="status" className="product-notice"><ul className="comparison-data-notes">{data.warnings.map(note => <li key={note}>{note}</li>)}</ul></div>}
    <MetricTable data={data} kind="sentiment" title="So sánh sentiment" />
    <MetricTable data={data} kind="issue" title="So sánh nhóm issue" />
    <ComparisonCharts data={data} />
  </div>;
}
