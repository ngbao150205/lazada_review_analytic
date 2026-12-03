import { useEffect, useRef, useState } from "react";
import type { SyntheticEvent } from "react";
import { useAuth } from "../auth/AuthContext";
import { ProductPagination } from "../components/ProductPageUI";
import { reportRequest } from "../services/reports";
import "./ProductPages.css";
import "./Administration.css";

type ManagedUser = {id: number; email: string; full_name: string; is_active: boolean; is_admin: boolean; created_at: string; product_count: number; report_count: number};
type UserListing = {users: ManagedUser[]; total: number; total_pages: number; summary: {total: number; active: number; disabled: number}};

function UserEditor({user, close, saved}: {user: ManagedUser; close: () => void; saved: (user: ManagedUser) => Promise<void>}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [name, setName] = useState(user.full_name);
  const [email, setEmail] = useState(user.email);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  useEffect(() => {const previous = document.activeElement; dialog.current?.showModal(); return () => {if (previous instanceof HTMLElement && previous.isConnected) previous.focus();};}, []);
  async function submit(event: SyntheticEvent<HTMLFormElement>) {
    event.preventDefault(); if (busy) return;
    setBusy(true); setError("");
    try {
      const result = await reportRequest<{user: ManagedUser}>(`/admin/users/${user.id}`, {method: "PATCH", headers: {"Content-Type": "application/json"}, body: JSON.stringify({full_name: name.trim(), email: email.trim()})});
      await saved(result.user); close();
    } catch (err) {setError(err instanceof Error ? err.message : "Không cập nhật được người dùng.");}
    finally {setBusy(false);}
  }
  return <dialog ref={dialog} className="label-report-dialog" aria-labelledby="user-edit-title" onCancel={event => {event.preventDefault(); if (!busy) close();}}><div className="admin-toolbar"><h2 id="user-edit-title">Thông tin người dùng</h2><button type="button" className="admin-close" disabled={busy} onClick={close} aria-label="Đóng chỉnh sửa">×</button></div><form onSubmit={submit} className="admin-form">
    <label htmlFor="user-full-name">Họ tên<input id="user-full-name" required minLength={2} maxLength={100} disabled={busy} value={name} onChange={event => setName(event.target.value)} /></label>
    <label htmlFor="user-email">Email<input id="user-email" type="email" required maxLength={320} disabled={busy || user.is_admin} value={email} onChange={event => setEmail(event.target.value)} /></label>
    {!user.is_admin && <p className="admin-muted">Thay email sẽ kết thúc các phiên đăng nhập hiện tại của người dùng.</p>}
    {error && <p role="alert" className="admin-inline-error">{error}</p>}
    <div className="admin-actions"><button type="button" className="product-button product-button--outline" disabled={busy} onClick={close}>Đóng</button><button type="submit" className="product-button product-button--dark" disabled={busy}>{busy ? "Đang lưu…" : "Lưu thông tin"}</button></div>
  </form></dialog>;
}

export default function AdminUsers() {
  const {user: currentUser, reload} = useAuth();
  const [listing, setListing] = useState<UserListing | null>(null);
  const [search, setSearch] = useState("");
  const [query, setQuery] = useState("");
  const [status, setStatus] = useState("all");
  const [page, setPage] = useState(1);
  const [revision, setRevision] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const [editing, setEditing] = useState<ManagedUser | null>(null);
  useEffect(() => {const timer = setTimeout(() => {setQuery(search); setPage(1);}, 300); return () => clearTimeout(timer);}, [search]);
  useEffect(() => {
    let ignore = false; setLoading(true);
    reportRequest<UserListing>(`/admin/users?${new URLSearchParams({search: query, status, page: String(page)})}`)
      .then(data => {if (!ignore) {setListing(data); setError(""); const pages = Math.max(1, data.total_pages); if (page > pages) setPage(pages);}})
      .catch(err => {if (!ignore) setError(err instanceof Error ? err.message : "Không tải được người dùng.");})
      .finally(() => {if (!ignore) setLoading(false);});
    return () => {ignore = true;};
  }, [query, status, page, revision]);
  async function toggle(target: ManagedUser) {
    if (busy) return;
    setBusy(true); setError(""); setMessage("");
    try {
      await reportRequest(`/admin/users/${target.id}`, {method: "PATCH", headers: {"Content-Type": "application/json"}, body: JSON.stringify({is_active: !target.is_active})});
      setMessage(target.is_active ? "Đã khóa tài khoản và kết thúc các phiên truy cập của người dùng." : "Đã mở khóa tài khoản.");
      setRevision(value => value + 1);
    } catch (err) {setError(err instanceof Error ? err.message : "Không cập nhật được trạng thái.");}
    finally {setBusy(false);}
  }
  async function updated(target: ManagedUser) {
    setMessage("Đã cập nhật thông tin người dùng."); setRevision(value => value + 1);
    if (target.id === currentUser?.id) await reload();
  }
  return <div className="admin-page product-page">
    <header className="admin-heading"><p className="admin-eyebrow">Quản trị hệ thống</p><h1>Người dùng.</h1><p>Theo dõi tài khoản, cập nhật thông tin và kiểm soát quyền truy cập hệ thống.</p></header>
    {error && <p role="alert" className="admin-notice admin-notice--error">{error}</p>}
    {message && <p role="status" className="admin-notice">{message}</p>}
    {listing && <div className="admin-stats"><div><span>Tổng tài khoản</span><strong>{listing.summary.total}</strong></div><div><span>Đang hoạt động</span><strong>{listing.summary.active}</strong></div><div><span>Đã khóa</span><strong>{listing.summary.disabled}</strong></div></div>}
    <section className="admin-panel" aria-labelledby="users-title"><div className="admin-toolbar"><h2 id="users-title">Danh sách người dùng</h2><div className="admin-filters"><label className="sr-only" htmlFor="user-search">Tìm người dùng</label><input id="user-search" className="product-input" placeholder="Tìm theo họ tên hoặc email…" maxLength={200} value={search} onChange={event => setSearch(event.target.value)} /><label className="sr-only" htmlFor="user-status">Trạng thái tài khoản</label><select id="user-status" className="product-select" value={status} onChange={event => {setStatus(event.target.value); setPage(1);}}><option value="all">Tất cả trạng thái</option><option value="active">Đang hoạt động</option><option value="disabled">Đã khóa</option></select></div></div>
      <p role="status" className="admin-muted">{loading ? "Đang tải người dùng…" : `${listing?.total || 0} tài khoản phù hợp`}</p>
      <div className="admin-table-scroll"><table className="admin-table"><thead><tr><th>Người dùng</th><th>Vai trò</th><th>Trạng thái</th><th>Sản phẩm</th><th>Báo cáo</th><th>Ngày tham gia</th><th>Thao tác</th></tr></thead><tbody>{listing?.users.map(target => <tr key={target.id}><td><strong>{target.full_name}</strong><span>{target.email}</span></td><td>{target.is_admin ? "Quản trị viên" : "Người dùng"}</td><td><span className="product-badge">{target.is_active ? "Đang hoạt động" : "Đã khóa"}</span></td><td>{target.product_count}</td><td>{target.report_count}</td><td>{new Date(target.created_at).toLocaleDateString("vi-VN")}</td><td><div className="admin-table-actions"><button type="button" disabled={busy} className="product-button product-button--outline" onClick={() => setEditing(target)}>Chỉnh sửa</button>{!target.is_admin && <button type="button" disabled={busy} className="product-button product-button--outline" onClick={() => void toggle(target)}>{target.is_active ? "Khóa" : "Mở khóa"}</button>}</div></td></tr>)}</tbody></table></div>
      {!loading && !listing?.users.length && !error && <p className="admin-empty">Không có tài khoản phù hợp.</p>}
      <ProductPagination page={page} totalPages={Math.max(1, listing?.total_pages || 1)} onChange={setPage} disabled={busy} label="Phân trang người dùng" />
    </section>
    {editing && <UserEditor key={editing.id} user={editing} close={() => setEditing(null)} saved={updated} />}
  </div>;
}
