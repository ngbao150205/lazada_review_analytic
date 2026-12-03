import { useEffect, useMemo, useRef, useState } from "react";
import { ArrowRight, ArrowUpRight, ChevronLeft, ChevronRight, History as HistoryIcon, Loader2, Search, X } from "lucide-react";
import { Link } from "react-router-dom";
import { getProductHistory, type ProductHistoryItem } from "../services/api";
import "./History.css";

const PRODUCTS_PER_PAGE = 6;

function HistoryPagination({ page, total, pageSize, label, onChange }: {
  page: number; total: number; pageSize: number; label: string; onChange: (page: number) => void;
}) {
  const totalPages = Math.max(1, Math.ceil(total / pageSize));
  const pages = [...new Set([1, page - 1, page, page + 1, totalPages])]
    .filter(value => value >= 1 && value <= totalPages).sort((left, right) => left - right);
  if (total <= pageSize) return null;

  return <nav className="history-pagination" aria-label={label}>
    <p>Trang {formatNumber(page)} / {formatNumber(totalPages)}</p>
    <div className="history-pagination__buttons">
      <button type="button" disabled={page <= 1} onClick={() => onChange(page - 1)} aria-label="Trang trước"><ChevronLeft aria-hidden="true" size={17} strokeWidth={1.5} /></button>
      {pages.map((value, index) => <span key={value} className="history-pagination__item">
        {index > 0 && value - pages[index - 1] > 1 && <span className="history-pagination__gap" aria-hidden="true">…</span>}
        <button type="button" aria-label={`Trang ${value}`} aria-current={value === page ? "page" : undefined} onClick={() => { if (value !== page) onChange(value); }}>{formatNumber(value)}</button>
      </span>)}
      <button type="button" disabled={page >= totalPages} onClick={() => onChange(page + 1)} aria-label="Trang sau"><ChevronRight aria-hidden="true" size={17} strokeWidth={1.5} /></button>
    </div>
  </nav>;
}

function formatDate(value?: string | null): string {
  if (!value) return "Chưa có thông tin";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleString("vi-VN", {
    hour: "2-digit", minute: "2-digit", day: "2-digit", month: "2-digit", year: "numeric",
  });
}

function formatNumber(value = 0): string {
  return value.toLocaleString("vi-VN");
}

export default function History() {
  const [products, setProducts] = useState<ProductHistoryItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [retry, setRetry] = useState(0);
  const [searchText, setSearchText] = useState("");
  const [productPage, setProductPage] = useState(1);
  const searchInput = useRef<HTMLInputElement>(null);
  const library = useRef<HTMLElement>(null);
  useEffect(() => {
    let ignore = false;
    async function fetchHistory() {
      setLoading(true);
      setError("");
      try {
        const response = await getProductHistory();
        if (!ignore) setProducts(response.products || []);
      } catch (err) {
        if (!ignore) {
          setError(err instanceof Error ? err.message : "Không thể tải lịch sử phân tích.");
          setProducts([]);
        }
      } finally {
        if (!ignore) setLoading(false);
      }
    }
    void fetchHistory();
    return () => { ignore = true; };
  }, [retry]);

  const filteredProducts = useMemo(() => {
    const query = searchText.trim().toLowerCase();
    if (!query) return products;
    return products.filter(product => [product.name, product.url, product.platform_product_id, String(product.id)]
      .some(value => value?.toLowerCase().includes(query)));
  }, [products, searchText]);
  const page = Math.min(productPage, Math.max(1, Math.ceil(filteredProducts.length / PRODUCTS_PER_PAGE)));
  const productOffset = (page - 1) * PRODUCTS_PER_PAGE;
  const pageProducts = filteredProducts.slice(productOffset, productOffset + PRODUCTS_PER_PAGE);

  function changeSearch(value: string) {
    setSearchText(value);
    setProductPage(1);
  }

  function changeProductPage(next: number) {
    setProductPage(next);
    library.current?.focus({ preventScroll: true });
    library.current?.scrollIntoView({ block: "start", behavior: "instant" });
  }

  function clearSearch() {
    changeSearch("");
    searchInput.current?.focus();
  }

  return (
    <div className="history-page">
      <header className="history-heading">
        <div>
          <h1>Lịch sử phân tích.</h1>
        </div>
      </header>

      <section ref={library} tabIndex={-1} className="history-library" aria-labelledby="history-library-title">
        <div className="history-toolbar">
          <div className="history-search">
            <label htmlFor="history-search" className="sr-only">Tìm theo tên, URL, mã sản phẩm</label>
            <Search aria-hidden="true" size={18} strokeWidth={1.5} />
            <input ref={searchInput} id="history-search" type="text" value={searchText} disabled={loading || !!error} onChange={event => changeSearch(event.target.value)} placeholder="Tên, URL, mã…" autoComplete="off" />
            {searchText && <button type="button" onClick={clearSearch} aria-label="Xóa từ khóa tìm kiếm"><X aria-hidden="true" size={16} strokeWidth={1.5} /></button>}
          </div>
        </div>

        {loading ? <div role="status" className="history-state"><span aria-hidden="true" className="history-state__icon"><Loader2 size={24} strokeWidth={1.5} className="history-spinner" /></span><h3>Đang tải lịch sử phân tích…</h3><p>Các sản phẩm và kết quả đã lưu sẽ xuất hiện tại đây.</p></div>
          : error ? <div role="alert" className="history-state history-state--error"><h3>Chưa thể tải lịch sử</h3><p>{error}</p><button type="button" onClick={() => setRetry(value => value + 1)} className="history-button history-button--dark">Thử lại <ArrowRight aria-hidden="true" size={16} strokeWidth={1.5} /></button></div>
          : products.length === 0 ? <div className="history-state"><span aria-hidden="true" className="history-state__icon"><HistoryIcon size={26} strokeWidth={1.5} /></span><p className="history-eyebrow">Khởi đầu từ một sản phẩm</p><h3>Góc nhìn đầu tiên đang chờ bạn.</h3><p>Phân tích một sản phẩm bằng URL hoặc file đánh giá. Kết quả được lưu tại đây để bạn có thể xem lại bất cứ lúc nào.</p><Link to="/analyze" className="history-button history-button--dark">Bắt đầu phân tích <ArrowUpRight aria-hidden="true" size={17} strokeWidth={1.5} /></Link></div>
          : <>
            <p role="status" className="history-result-count">{filteredProducts.length > 0 ? `Hiển thị ${formatNumber(productOffset + 1)}–${formatNumber(productOffset + pageProducts.length)} / ${formatNumber(filteredProducts.length)} sản phẩm` : "Không có sản phẩm phù hợp"}{searchText.trim() && ` · Tổng ${formatNumber(products.length)} sản phẩm đã lưu`}</p>
            {filteredProducts.length === 0 ? <div className="history-state"><span aria-hidden="true" className="history-state__icon"><Search size={24} strokeWidth={1.5} /></span><h3>Chưa tìm thấy sản phẩm phù hợp.</h3><p>Thử một tên sản phẩm, mã, URL khác.</p><button type="button" onClick={clearSearch} className="history-button history-button--outline">Xóa tìm kiếm</button></div>
              : <div className="history-product-list">{pageProducts.map(product => {
                return (
                  <article key={product.id} className="history-product" aria-labelledby={`history-product-${product.id}`}>
                    <div className="history-product__header">
                      <div className="history-product__info">
                        <div className="history-product__tags"><span className="history-product__id">#{product.id}</span><span>{product.platform === "import" ? "Tải từ file" : product.platform}</span></div>
                        <h3 id={`history-product-${product.id}`} title={product.name}><Link to={`/products/${product.id}/dashboard`}>{product.name}</Link></h3>
                      </div>
                      <div className="history-product__actions">
                        <Link to={`/products/${product.id}/dashboard`} className="history-button history-button--dark" aria-label={`Mở dashboard: ${product.name}`}>Mở dashboard <ArrowUpRight aria-hidden="true" size={16} strokeWidth={1.5} /></Link>
                      </div>
                    </div>
                    <dl className="history-product__meta">
                      <div><dt>Đánh giá đã lưu</dt><dd>{formatNumber(product.total_reviews)}</dd></div>
                      <div><dt>Cập nhật gần nhất</dt><dd>{formatDate(product.updated_at || product.created_at)}</dd></div>
                    </dl>

                  </article>
                );
              })}</div>}
            <HistoryPagination page={page} total={filteredProducts.length} pageSize={PRODUCTS_PER_PAGE} label="Phân trang sản phẩm" onChange={changeProductPage} />
          </>}
      </section>
      <footer className="history-footnote"><span aria-hidden="true" /><p>Mở dashboard để xem kết quả mới nhất của sản phẩm.</p></footer>
    </div>
  );
}
