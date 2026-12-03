# DuanCNTT — Hệ thống demo phân tích đánh giá sản phẩm

## 1. Giới thiệu dự án

DuanCNTT là ứng dụng web demo hỗ trợ người bán tổng hợp và phân tích phản hồi
của khách hàng về sản phẩm. Hệ thống tích hợp mô hình phân tích cảm xúc tiếng
Việt `DaNhanh_FastText` vào quy trình thu thập dữ liệu, xử lý
đánh giá và trình bày kết quả trên Dashboard.

Người dùng cung cấp URL sản phẩm Lazada Việt Nam hoặc file đánh giá CSV/Excel.
Mô hình dự đoán ba nhãn **Positive**, **Neutral**, **Negative**. Backend sử dụng
các bộ quy tắc riêng để nhận diện vấn đề, cảnh báo rủi ro và tạo nhận xét tổng
quan. Nhãn cảm xúc được lấy trực tiếp từ mô hình.

Bản demo sử dụng mô hình đã huấn luyện để suy luận. Chức năng báo sai nhãn phục
vụ thu thập dữ liệu đã được quản trị viên xác nhận và xuất CSV; không tự động
huấn luyện hoặc thay đổi mô hình đang chạy. Cảnh báo rủi ro phản ánh nội dung
người mua đề cập, không phải kết luận xác minh về sản phẩm hoặc người bán.

### Công nghệ và cấu trúc mã nguồn

| Thành phần | Công nghệ | Thư mục |
| --- | --- | --- |
| Giao diện | TypeScript, React, Vite, Tailwind CSS, Recharts | `frontend/` |
| Backend nghiệp vụ | Python, FastAPI, Pydantic, SQLAlchemy | `backend/` |
| Dịch vụ AI | Python, TensorFlow, Keras, NumPy, Underthesea | `ai-service/` |
| Dịch vụ thu thập | Python, FastAPI, `curl_cffi` | `crawler-service/` |
| Database | PostgreSQL; model SQLAlchemy và migration | `database/` |
| Triển khai demo | Docker, Docker Compose | `docker-compose.yml`, các `Dockerfile` |
| Email thử nghiệm | Mailpit qua SMTP | Service `mailpit` trong Compose |

Các dịch vụ trao đổi qua HTTP/JSON. Backend là nơi điều phối xử lý và truy cập
database; AI Service thực hiện dự đoán, crawler thực hiện thu thập dữ liệu.

## 2. Các chức năng cốt lõi

| Chức năng | Mô tả |
| --- | --- |
| Thu thập và nhập đánh giá | Nhập URL Lazada hoặc tải CSV/Excel; chuẩn hóa dữ liệu, đối chiếu và chống trùng review. |
| Phân tích cảm xúc | Dự đoán Positive, Neutral hoặc Negative và độ tin cậy; gửi AI theo nhóm tối đa 32 review. |
| Nhận diện vấn đề | Xác định bốn nhóm: chất lượng sản phẩm; giao hàng và vận chuyển; dịch vụ khách hàng và đổi trả; giá cả và khuyến mãi. Chỉ xét review Neutral/Negative; không xác định được thì không gán nhóm dự phòng. |
| Cảnh báo rủi ro | Nhận diện phản ánh gian lận, hàng giả, hàng nhái và các dấu hiệu tương tự theo nội dung, ngữ cảnh và phủ định. |
| Dashboard và nhận xét tổng quan | Thống kê cảm xúc, số sao, issue, risk; trình bày mức độ đón nhận, điểm mạnh, điểm yếu và việc ưu tiên. |
| Tra cứu và theo dõi xu hướng | Tìm sản phẩm đã lưu, xem/lọc review và mở Dashboard mới nhất; theo dõi các mốc thống kê cảm xúc khi cập nhật cùng sản phẩm. |
| So sánh cạnh tranh | So sánh sentiment và bốn nhóm issue của hai sản phẩm dựa trên dữ liệu đã lưu; lưu lịch sử so sánh. |
| Báo cáo sai nhãn | Người dùng gửi hoặc hủy báo cáo đang chờ duyệt; admin duyệt/từ chối, tổng hợp nhãn đúng và xuất CSV. |

Hệ thống có đăng ký, đăng nhập, khôi phục mật khẩu và API token. Dữ liệu được
giới hạn theo tài khoản. Quản trị viên có hai trang: **Quản lý người dùng** và
**Báo cáo sai nhãn**.

## 3. Luồng chính của dự án

### 3.1. Thu thập và phân tích sản phẩm

```text
URL Lazada → Crawler lấy review ──────────┐
                                         ├→ Backend chuẩn hóa, đối chiếu trùng
CSV/Excel → Backend đọc file ─────────────┘
  → Tìm/tạo sản phẩm, lưu review trong transaction
  → Gom review mới hoặc thiếu sentiment thành nhóm tối đa 32
  → Gọi AI Service và nhận sentiment/confidence
  → Lưu kết quả từng review, phát hiện issue và risk
  → Tổng hợp toàn bộ review đã lưu và tạo nhận xét sản phẩm
  → Thay tổng quan mới nhất, thêm mốc xu hướng cảm xúc
  → Commit dữ liệu → Hiển thị Dashboard
```

- **Nhánh URL:** frontend gọi `POST /products/analyze`; backend chuẩn hóa URL
  rồi gọi `POST /crawl` của crawler. Crawler dùng cookie phía server, phân trang
  các mức 1–5 sao và trả review cùng metadata qua JSON.
- **Nhánh file:** frontend gọi `POST /collections/import`; backend đọc CSV bằng
  thư viện `csv`, `.xlsx` bằng `openpyxl`, `.xls` bằng `xlrd`, sau đó đưa dữ liệu
  vào cùng pipeline. File không cần cookie Lazada.
- Review đã hoàn thiện được tái sử dụng. Nếu AI/database lỗi, các thay đổi của
  lượt xử lý được rollback. Trường hợp không đủ văn bản cho AI được ghi nhận
  riêng, giữ review gốc và không tạo nhãn cảm xúc giả.
- Khi phân tích URL cùng sản phẩm trong cùng tài khoản, hệ thống gộp review,
  chống trùng và cập nhật kết quả. Mỗi sản phẩm chỉ lưu **một bản tổng quan đầy
  đủ mới nhất** trong `product_analysis`; `sentiment_trends` giữ các mốc thống
  kê cảm xúc. Không có chức năng chọn tổng quan cũ hoặc chạy model lại trên
  toàn bộ review đã lưu.
- URL thành công sẽ mở Dashboard. Nhánh file hiển thị thống kê nhập dữ liệu;
  bấm **Xem kết quả phân tích** để mở Dashboard.

Các điểm xử lý chính trong code:

| Bước | File/hàm chính |
| --- | --- |
| Gửi URL hoặc file | `frontend/src/pages/Analyze.tsx` |
| Nhận request | `backend/app/api/products.py`, `backend/app/api/collections.py` |
| Thu thập Lazada | `backend/app/services/collection/crawler_client.py` → `crawler-service/main.py` → `crawler-service/cookie_crawler.py` |
| Đọc và chuẩn hóa file | `backend/app/services/collection/file_parser.py`, `collection_service.py` |
| Điều phối pipeline | `backend/app/services/analysis/product_pipeline.py`: `analyze_collected_reviews()` |
| Gọi model và lưu kết quả review | `backend/app/services/analysis/ai_client.py`, `review_analysis.py` |
| Phân loại vấn đề/cảnh báo | `backend/app/services/issues/`, `backend/app/services/risk/`; cấu hình tại `backend/app/rules/` |
| Tổng hợp và lưu tổng quan | `backend/app/services/analysis/product_summary.py`, `insight_service.py`, `product_results.py` |
| Đọc và hiển thị Dashboard | `backend/app/services/analysis/dashboard_service.py` → `frontend/src/pages/Dashboard.tsx` |

### 3.2. Dự đoán cảm xúc bằng mô hình

```text
Backend: analysis/ai_client.py
  → POST /predict-batch {reviews: [{review_id, text, rating?}, ...]}
  → ai-service/main.py: kiểm tra request bằng Pydantic
  → model_loader.py: lấy predictor đã nạp
  → fasttext_predictor.py:
      chuẩn hóa văn bản → tách từ bằng Underthesea → mã hóa word/char
      → ghép tensor batch → chạy 5 checkpoint
      → trung bình xác suất → chọn nhãn và confidence
  → Trả {model_name, results: [...]}
  → Backend đối chiếu review_id, kiểm tra kết quả và lưu database
```

Mỗi request có tối đa 32 review và một response tương ứng. Review không thể
phân tích sau tiền xử lý trả `error: "unanalyzable_text"`; các phần tử hợp lệ
còn lại vẫn được dự đoán. `rating` là metadata, không dùng để đổi nhãn model.
Backend không áp dụng rule sửa sentiment.

Sau dự đoán, backend phân loại issue và risk của từng review. Khi tổng hợp
sản phẩm, sentiment xác định nhóm cảm xúc chủ đạo. Điểm mạnh nêu tỷ lệ Positive
và số lượng trên tổng đánh giá đã lưu; điểm yếu nêu tỷ lệ Negative và các nhóm
issue đã ghi nhận. Tỷ lệ trong nhận xét bao gồm cả review chưa có nhãn trong
mẫu số; những review này được thông báo riêng. Việc ưu tiên xử lý risk nếu có;
nếu không có risk thì ưu tiên cải thiện điểm yếu. Nhận xét được tạo bằng logic
và mẫu câu, không gọi thêm mô hình sinh văn bản.

### 3.3. So sánh sản phẩm và báo cáo sai nhãn

- **So sánh:** chọn hai sản phẩm → backend đọc sentiment/issue đã lưu → tính
  tỷ lệ và chênh lệch → lưu kết quả vào `product_comparisons` → hiển thị biểu
  đồ và cho phép mở lại lịch sử so sánh. Luồng này không gọi model dự đoán lại.
- **Báo sai nhãn:** người dùng gửi nhãn đề xuất/lý do → báo cáo chờ duyệt và có
  thể hủy → admin kiểm tra → chấp nhận hoặc từ chối → dữ liệu được xác nhận
  đưa vào `approved_examples` → admin xuất CSV. Duyệt báo cáo không tự sửa
  kết quả phân tích hoặc cập nhật Dashboard.

## 4. Hướng dẫn chạy dự án từ source code

Các lệnh dưới thực hiện tại thư mục gốc `SrcCode/`, nơi chứa
`docker-compose.yml`. Docker Compose build trực tiếp mã nguồn của các service.

### Bước 1 — Chuẩn bị môi trường và source

- Cài và mở Docker Desktop, hoặc Docker Engine kèm Docker Compose v2 trên Linux.
- Có kết nối Internet để tải image và dependencies trong lần build đầu tiên.
- Giải nén bộ source được bàn giao; không cần cài Python, Node.js hoặc PostgreSQL
  riêng trên máy host khi chạy theo hướng dẫn Docker này.
- Các cổng `5173`, `8000`, `8001`, `8002`, `5433`, `8025` cần còn trống.

```bash
cd SrcCode
docker version
docker compose version
```

Bộ source cần có đủ model trong thư mục:

```text
ai-service/models/DaNhanh_FastText/
├── meta.json
├── artifacts.pkl
└── seed42/
    ├── fold1.keras
    ├── fold2.keras
    ├── fold3.keras
    ├── fold4.keras
    └── fold5.keras
```

`meta.json` chọn seed 42 theo OOF F1 và `n_folds=5`; service chỉ nạp 5 fold
của seed này, không gộp cả seed 43/44 hoặc dùng vocab của phiên bản cũ.
FastText embedding đã nằm trong checkpoint, không cần tải vector bên ngoài.

Nếu thiếu file, bổ sung đúng bộ model đi kèm bản nộp trước khi build. Chương
trình không tự tải weights hoặc huấn luyện lại khi khởi động. Model có thể chạy
bằng CPU; cần dành đủ bộ nhớ và dung lượng cho Docker cùng các dependencies AI.

### Bước 2 — Tạo cấu hình `.env`

macOS/Linux/WSL:

```bash
cp .env.example .env
```

Windows PowerShell:

```powershell
Copy-Item .env.example .env
```

Mở `.env` và kiểm tra các biến sau:

| Biến | Cấu hình khi chạy Docker Compose |
| --- | --- |
| `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB` | Thông tin database cho bản demo; cần khớp với `DATABASE_URL`. |
| `DATABASE_URL` | Dạng `postgresql://my_db_user:my_db_password@postgres:5432/my_database_name`, như mẫu. |
| `AI_SERVICE_URL` | `http://ai-service:8001` |
| `CRAWLER_SERVICE_URL` | `http://crawler-service:8002` |
| `AUTH_FRONTEND_URL` | `http://localhost:5173` |
| `AUTH_COOKIE_SECURE` | `false` khi dùng HTTP local |
| `SMTP_HOST`, `SMTP_PORT` | `mailpit`, `1025` |
| `ADMIN_EMAILS` | Email sẽ dùng cho tài khoản quản trị; mẫu là `admin@example.com`. |
| `LAZADA_COOKIE` | Có thể để trống để thử CSV/Excel; cần cookie hợp lệ khi dùng URL. |

Giữ hostname nội bộ `postgres`, `ai-service`, `crawler-service` như mẫu. Chúng
là tên service trong mạng Docker, khác với địa chỉ truy cập từ trình duyệt.
Bản nộp dùng `.env.example`; mật khẩu và cookie thật chỉ lưu trong `.env` cục bộ.

### Bước 3 — Build và khởi chạy

```bash
docker compose config --quiet
docker compose up -d --build
docker compose ps
```

Lần đầu có thể mất nhiều phút để tải dependencies, build image và nạp model.
Backend đợi các dịch vụ phụ thuộc sẵn sàng rồi tự tạo bảng/chạy migration.
Không cần tạo bảng bằng tay hoặc có database backup để chạy từ đầu.

Compose lưu dữ liệu PostgreSQL trong volume `postgres_data`. Nếu bộ source có
`backups/sentiment_ai_backup.sql`, script khởi tạo PostgreSQL sẽ thử nạp file này
khi volume còn mới. Để demo với database trống, giữ file backup đó ngoài đường
dẫn trên trước lần khởi chạy đầu tiên. Volume đã có dữ liệu không tự nạp lại.

Theo dõi khi dịch vụ chưa sẵn sàng:

```bash
docker compose logs -f --tail=100 backend ai-service crawler-service
```

Nhấn `Ctrl+C` để thoát xem log; các container vẫn chạy.

### Bước 4 — Truy cập ứng dụng

| Dịch vụ | Địa chỉ từ máy host |
| --- | --- |
| Giao diện | http://localhost:5173 |
| Tài liệu API backend | http://localhost:8000/docs |
| Trạng thái AI | http://localhost:8001/health |
| Trạng thái crawler | http://localhost:8002/ |
| Hộp thư khôi phục mật khẩu thử nghiệm | http://localhost:8025 |
| PostgreSQL, nếu dùng công cụ quản lý database | Host `localhost`, port `5433`; tài khoản theo `.env` |

Mở giao diện và đăng ký tài khoản người dùng bằng email khác `ADMIN_EMAILS`.
Mật khẩu đăng ký dài **10–128 ký tự**. Dùng thống nhất `localhost` khi truy cập
frontend và backend để phiên đăng nhập hoạt động đúng.

### Bước 5 — Thử chức năng bằng CSV/Excel

Có thể thử toàn bộ luồng phân tích từ file mà không cần cookie hoặc truy cập
Lazada. Tạo file UTF-8 tên `reviews-demo.csv` với nội dung:

```csv
content,rating,customer_name
"Sản phẩm tốt, sử dụng ổn định",5,Khách hàng A
"Giao hàng quá chậm, đóng gói sơ sài",2,Khách hàng B
"Shop bán hàng giả",1,Khách hàng C
```

1. Đăng nhập, vào **Bắt đầu phân tích** và chọn **Tải file CSV / Excel**.
2. Nhập tên sản phẩm, chọn file rồi bấm **Tải file và phân tích**.
3. Khi nhập thành công, bấm **Xem kết quả phân tích**.
4. Xem Dashboard, đánh giá khách hàng, vấn đề và cảnh báo rủi ro.
5. Để thử so sánh, nhập thêm một sản phẩm với tên khác rồi chọn ở trang
   **Phân tích cạnh tranh**.

Có thể dùng nút **Tải mẫu CSV** ngay trong ứng dụng. File cần cột `content`
(hoặc tên tương đương như `Nội dung`/`Bình luận`); rating, tên khách và ngày
đánh giá là tùy chọn. Định dạng giao diện hỗ trợ: `.csv`, `.xlsx`, `.xls`;
dung lượng tối đa **5 MiB/file**. Excel đọc sheet đầu tiên; các ô công thức
cần chuyển thành giá trị trước khi tải lên. Kết quả sentiment do model dự đoán,
không được đặt sẵn theo các câu ví dụ.

### Bước 6 — Thử thu thập bằng URL Lazada

1. Mở sản phẩm trên Lazada Việt Nam trong trình duyệt.
2. Mở Developer Tools → **Network**, mở/chuyển trang đánh giá và tìm request
   `getReviewList` trả về dữ liệu JSON thành công.
3. Trong **Request Headers**, sao chép giá trị header `Cookie`.
4. Điền vào `.env` trên một dòng, trong dấu nháy đơn:

   ```dotenv
   LAZADA_COOKIE='ten_cookie=gia_tri; ten_cookie_khac=gia_tri_khac'
   ```

   Thay nội dung ví dụ bằng cookie của phiên đang sử dụng; chỉ dán giá trị,
   không kèm tiền tố `Cookie:` hoặc cả lệnh cURL.
5. Vào **Bắt đầu phân tích → URL sản phẩm**, nhập URL đầy đủ của sản phẩm
   Lazada Việt Nam và bấm **Phân tích sản phẩm**.
6. Giữ trang mở đến khi hoàn tất. Dashboard tự mở khi xử lý thành công.
7. Sau đó nhập lại URL cùng sản phẩm để kiểm tra gộp review và thêm mốc xu hướng.

Crawler đọc lại cookie ở mỗi lượt thu thập, không cần restart sau khi thay cookie
trong `.env` với cấu hình Compose hiện tại. Truy cập Lazada phụ thuộc phiên và
cơ chế xác minh của nguồn; cookie hợp lệ không bảo đảm lấy được mọi review.
Khi thu thập một phần, giao diện hiển thị cảnh báo `PARTIAL` cùng dữ liệu đã lấy.

### Bước 7 — Tạo tài khoản quản trị và thử báo cáo

Sau khi backend đã chạy, tạo tài khoản admin bằng terminal tương tác:

```bash
docker compose exec backend python -m scripts.bootstrap_admin
```

Chọn email có trong `ADMIN_EMAILS`, nhập và xác nhận mật khẩu dài 10–128 ký tự.
Mật khẩu không hiển thị khi gõ. `ADMIN_EMAILS` chỉ xác định quyền, không tự tạo
mật khẩu. Nếu tài khoản đã tồn tại, script giữ nguyên mật khẩu tài khoản đó.

Đăng nhập admin bằng cửa sổ riêng hoặc đăng xuất tài khoản người dùng trước.
Hai trang quản trị là `/admin/users` và `/admin/reports`.

Để thử luồng báo sai nhãn: dùng tài khoản người dùng mở **Đánh giá khách hàng**,
gửi báo cáo cho review đã có sentiment → admin mở **Báo cáo sai nhãn** để duyệt
hoặc từ chối → xuất CSV các mẫu đã xác nhận. Người dùng có thể hủy khi báo cáo
còn chờ duyệt. Đây là dữ liệu phục vụ nâng cấp model về sau.

### Lệnh vận hành và xử lý lỗi thường gặp

```bash
# Xem trạng thái và log
docker compose ps
docker compose logs --tail=100 backend ai-service crawler-service

# Build lại khi sửa source
docker compose up -d --build --no-deps backend frontend

# Nếu sửa code/model AI
docker compose up -d --build --no-deps ai-service

# Dừng hệ thống, giữ dữ liệu trong volume
docker compose down

# Chạy lại
docker compose up -d
```

| Hiện tượng | Cách kiểm tra |
| --- | --- |
| Docker không kết nối được daemon | Mở Docker Desktop hoặc khởi động Docker Engine rồi chạy lại `docker version`. |
| Build lỗi DNS/kết nối registry | Kiểm tra mạng, DNS hoặc proxy Docker và thử lại; lỗi này xảy ra trước khi chạy code ứng dụng. |
| AI không khởi động | Xem log `ai-service`; kiểm tra đủ 7 file model và bộ nhớ Docker. |
| Backend chưa sẵn sàng | Xem `docker compose ps` và log; kiểm tra PostgreSQL, AI, crawler, Mailpit và các biến kết nối. |
| Cổng đã bị sử dụng | Dừng ứng dụng chiếm cổng hoặc điều chỉnh mapping cùng cấu hình URL liên quan. |
| URL Lazada báo thiếu cookie/xác minh | Kiểm tra cookie từ request thành công, cập nhật `.env`; có thể dùng nhánh file để tiếp tục demo. |
| Email admin không đăng ký được | Tạo bằng `scripts.bootstrap_admin`; trang đăng ký công khai không cấp quyền admin. |
| Thay `ADMIN_EMAILS` chưa có hiệu lực | Chạy `docker compose up -d --no-deps backend` để container nhận cấu hình mới. |
| Đổi tài khoản database trong `.env` nhưng không kết nối được | Thông tin đã tạo trong volume cũ không tự thay đổi theo `.env`; dùng cấu hình khớp với database hiện có. |

Dữ liệu được giữ sau `docker compose down`. Không thêm tùy chọn `-v` khi muốn
giữ dữ liệu demo. Bản source và model đủ để khởi tạo database mới; backup chỉ
cần khi muốn phục hồi dữ liệu đã có.
