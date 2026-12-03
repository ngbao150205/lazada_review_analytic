import { useEffect, useRef, useState } from "react";
import type { SyntheticEvent } from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";
import { Activity, ArrowRight, Loader2 } from "lucide-react";
import { useAuth } from "../auth/AuthContext";
import { authRequest } from "../services/http";
import "./Auth.css";
type Mode = "login" | "register" | "forgot-password" | "reset-password";
const titles = {login: "Chào mừng trở lại", register: "Tạo tài khoản", "forgot-password": "Quên mật khẩu?", "reset-password": "Đặt lại mật khẩu"};
const descriptions = {
  login: "Đăng nhập để tiếp tục với sản phẩm và những phân tích của bạn.",
  register: "Tạo không gian riêng để lưu sản phẩm, đánh giá và kết quả phân tích.",
  "forgot-password": "Nhập email đã đăng ký. Chúng tôi sẽ gửi liên kết giúp bạn đặt lại mật khẩu.",
  "reset-password": "Chọn mật khẩu mới cho tài khoản. Liên kết có hiệu lực 15 phút và chỉ dùng một lần.",
};
const actions = {login: "Đăng nhập", register: "Tạo tài khoản", "forgot-password": "Gửi liên kết", "reset-password": "Lưu mật khẩu mới"};
export default function Auth({mode}: {mode: Mode}) {
  const {user, loading, signedIn, sessionEnded} = useAuth();
  const location = useLocation(); const navigate = useNavigate();
  const [email, setEmail] = useState(""); const [fullName, setFullName] = useState("");
  const [password, setPassword] = useState(""); const [confirm, setConfirm] = useState("");
  const [busy, setBusy] = useState(false); const [error, setError] = useState(""); const [message, setMessage] = useState("");
  const token = useRef(new URLSearchParams(window.location.hash.slice(1)).get("token") || "");
  useEffect(() => {
    if (mode === "reset-password" && window.location.hash) window.history.replaceState(null, "", window.location.pathname);
  }, [mode]);
  const from = typeof location.state?.from === "string" && location.state.from.startsWith("/") && !location.state.from.startsWith("//") ? location.state.from : "/";
  const destination = (admin: boolean | undefined) => admin ? (from.startsWith("/admin/") ? from : "/admin/users") : from;
  if (!loading && user && (mode === "login" || mode === "register")) return <Navigate to={destination(user.is_admin)} replace />;
  async function submit(event: SyntheticEvent<HTMLFormElement>) {
    event.preventDefault(); setError(""); setMessage("");
    if ((mode === "register" || mode === "reset-password") && password !== confirm) {setError("Mật khẩu xác nhận chưa khớp."); return;}
    if (mode === "reset-password" && !token.current) {setError("Thiếu liên kết đặt lại mật khẩu. Hãy yêu cầu email mới."); return;}
    setBusy(true);
    try {
      const body = mode === "register" ? {email, password, full_name: fullName} : mode === "forgot-password" ? {email} : mode === "reset-password" ? {token: token.current, password} : {email, password};
      const data = await authRequest(mode, body);
      if (mode === "login" || mode === "register") {signedIn(data.user); navigate(destination(data.user.is_admin), {replace: true});}
      else {if (mode === "reset-password") sessionEnded(); setMessage(data.message); setPassword(""); setConfirm("");}
    } catch (err) {setError(err instanceof Error ? err.message : "Không kết nối được backend.");}
    finally {setBusy(false);}
  }
  const passwordForm = mode !== "forgot-password";
  const accountMode = mode === "login" || mode === "register";
  return <main className="auth-page">
    <header className="auth-topbar">
      <div className="auth-brand"><span className="auth-brand__mark" aria-hidden="true"><Activity size={23} strokeWidth={1.5} /></span><div><p>Sentiment AI</p><span>Phân tích phản hồi khách hàng</span></div></div>
      <p className="auth-topbar__note">Từ đánh giá đến góc nhìn rõ ràng.</p>
    </header>

    <div className="auth-layout">
      <section className="auth-card" aria-labelledby="auth-title">
        <div className="auth-card__content">
          {accountMode && <nav className="auth-switch" aria-label="Tài khoản">
            <Link to="/login" state={{from}} aria-current={mode === "login" ? "page" : undefined} className={mode === "login" ? "auth-switch__active" : undefined}>Đăng nhập</Link>
            <Link to="/register" state={{from}} aria-current={mode === "register" ? "page" : undefined} className={mode === "register" ? "auth-switch__active" : undefined}>Đăng ký</Link>
          </nav>}
          <div className="auth-heading"><p className="auth-eyebrow">{accountMode ? "Không gian của bạn" : "Truy cập tài khoản"}</p><h1 id="auth-title">{titles[mode]}{mode !== "forgot-password" && "."}</h1><p>{descriptions[mode]}</p></div>

          <form onSubmit={submit} className="auth-form" aria-busy={busy}>
            {mode === "register" && <div className="auth-field"><label htmlFor="auth-name">Họ và tên</label><input id="auth-name" name="full_name" required minLength={2} maxLength={100} autoComplete="name" value={fullName} onChange={e => setFullName(e.target.value)} disabled={busy} className="auth-input" placeholder="Tên của bạn" /></div>}
            {mode !== "reset-password" && <div className="auth-field"><label htmlFor="auth-email">Địa chỉ email</label><input id="auth-email" name="email" type="email" required autoComplete="email" maxLength={320} value={email} onChange={e => setEmail(e.target.value)} disabled={busy} className="auth-input" placeholder="ban@example.com" /></div>}
            {passwordForm && <div className="auth-field"><label htmlFor="auth-password">{mode === "reset-password" ? "Mật khẩu mới" : "Mật khẩu"}</label><input id="auth-password" name="password" type="password" required minLength={mode === "login" ? 1 : 10} maxLength={128} autoComplete={mode === "login" ? "current-password" : "new-password"} aria-describedby={mode !== "login" ? "auth-password-help" : undefined} value={password} onChange={e => setPassword(e.target.value)} disabled={busy} className="auth-input" />{mode !== "login" && <p id="auth-password-help" className="auth-help">Sử dụng từ 10 đến 128 ký tự.</p>}</div>}
            {(mode === "register" || mode === "reset-password") && <div className="auth-field"><label htmlFor="auth-confirm">Xác nhận mật khẩu</label><input id="auth-confirm" name="password_confirmation" type="password" required minLength={10} maxLength={128} autoComplete="new-password" value={confirm} onChange={e => setConfirm(e.target.value)} disabled={busy} className="auth-input" /></div>}
            {mode === "login" && <div className="auth-forgot"><Link to="/forgot-password">Quên mật khẩu?</Link></div>}
            {error && <p role="alert" className="auth-notice auth-notice--error">{error}</p>}
            {message && <p role="status" className="auth-notice auth-notice--success">{message}</p>}
            {!(mode === "reset-password" && message) && <button type="submit" disabled={busy || loading} className="auth-submit">{busy ? <><Loader2 aria-hidden="true" size={18} strokeWidth={1.5} className="auth-spinner" /><span role="status">Đang xử lý…</span></> : <>{actions[mode]}<ArrowRight aria-hidden="true" size={18} strokeWidth={1.5} /></>}</button>}
            <p className="auth-form__footer">{mode === "login" ? <>Chưa có tài khoản? <Link to="/register" state={{from}}>Đăng ký ngay</Link></> : <Link to="/login" state={{from}}>Trở về đăng nhập</Link>}</p>
          </form>
        </div>
        <p className="auth-card__note">Sản phẩm, đánh giá và lịch sử được lưu riêng theo tài khoản.</p>
      </section>
    </div>
    <footer className="auth-footer"><span>Sentiment AI</span><span>Hiểu khách hàng qua từng đánh giá.</span></footer>
  </main>;
}
