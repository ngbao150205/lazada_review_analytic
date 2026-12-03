# AI Service — mô hình Đa nhánh kết hợp FastText

## 1. Trách nhiệm

Service nhận review từ backend, tiền xử lý theo bộ export DaNhanh_FastText,
chạy ensemble và trả sentiment/confidence. Không crawl, truy cập database,
phân loại issue/risk hoặc huấn luyện. Sentiment lấy trực tiếp từ model;
không có decision layer hay rule đổi nhãn theo số sao/confidence.

## 2. Bộ model đang sử dụng

`model_constants.py` cấu hình tên `DaNhanh_FastText` và thư mục
`models/DaNhanh_FastText/`.

```text
models/DaNhanh_FastText/
├── meta.json
├── artifacts.pkl
└── seed42/
    ├── fold1.keras
    ├── fold2.keras
    ├── fold3.keras
    ├── fold4.keras
    └── fold5.keras
```

- `meta.json` ghi `best_seed=42`, `n_folds=5`. Seed được chọn theo OOF F1;
  service không chọn lại theo test F1 và không gộp 15 checkpoint của cả 3 seed.
- `artifacts.pkl` cung cấp `vocab`, `char_vocab`, `classes`, `MAX_LEN`, `CHAR_LEN`,
  `NEGATORS`. Thứ tự nhãn hiện tại: Negative, Neutral, Positive.
- `seed42/fold1.keras` ... `fold5.keras` chứa kiến trúc và weights, gồm embedding
  đã huấn luyện với FastText. Không cần package fasttext hoặc tải file vector
  bên ngoài khi chạy inference.
- `predict.py` đi kèm bộ export là code tham chiếu. API dùng `fasttext_predictor.py`
  để giữ batch 32, xử lý review không đủ văn bản và response gọn.
- Seed 43/44, ảnh confusion matrix và model v3 cũ không được dùng cho inference.
  `.dockerignore` chỉ đưa 7 file model cần thiết của seed 42 vào image.

## 3. Luồng khởi động và suy luận

```text
main.py: FastAPI lifespan
  → model_loader.ModelRuntime.current()
  → fasttext_predictor.FastTextPredictor()
  → đọc meta.json và artifacts.pkl
  → kiểm tra đủ 5 fold của best_seed
  → keras.models.load_model(..., compile=False)
  → kiểm tra input word/char, embedding và số lớp
  → warm-up và giữ predictor trong bộ nhớ
```

Loader nạp trực tiếp bộ model đi kèm source; không đọc registry `active.json`
hoặc volume model cũ. Nếu thiếu/mâu thuẫn tài nguyên, service không khởi động
với model khác. Health API giữ `activation_error: null` theo hợp đồng hiện tại.

```text
Backend: app/services/analysis/ai_client.py
  → POST /predict-batch {reviews: [{review_id, text, rating?}, ...]}
  → main.py: Pydantic kiểm tra 1–32 review, ID không trùng
  → model_loader.py: lấy predictor đã nạp
  → fasttext_predictor.py:
      clean_text → Underthesea → gộp phủ định theo NEGATORS của artifact
      → mã hóa word_in [B,64] và char_in [B,160]
      → mỗi checkpoint chạy một lần cho nhóm hợp lệ, training=False
      → trung bình xác suất 5 fold → argmax → sentiment/confidence
  → trả model_name và results cho backend
  → backend lưu nhãn, xử lý issue/risk và cập nhật tổng quan sản phẩm
```

Tiền xử lý khớp `models/DaNhanh_FastText/predict.py`: Unicode NFC, lowercase,
rút gọn ký tự lặp, lọc ký tự ngoài tập cho phép, chuẩn hóa khoảng trắng.
Nhánh word dùng Underthesea và gộp phủ định; nhánh char dùng chuỗi đã clean.
Token lạ = 1, padding = 0; padding/truncating đều `post`. Độ dài và từ điển
được đọc từ artifact, không lấy từ vocab/encoder của model v3.

`rating` là metadata, không đưa vào tensor và không sửa nhãn. Confidence là
xác suất trung bình ở lớp được chọn, không phải accuracy của một review.
Review rỗng sau clean trả lỗi riêng; lỗi model bất ngờ không được đổi thành
nhãn giả. Backend gọi các nhóm tuần tự tối đa 32, không gửi cả sản phẩm một lần.

## 4. Hợp đồng API

### GET / và GET /health

Trả `status`, `model_name`, `checkpoints`, `activation_error`; `/` có thêm
thông tin service. Các checkpoint có đường dẫn tương đối `seed42/fold1.keras`, ...

### POST /predict-batch

Request:

```json
{"reviews": [
  {"review_id": "101", "text": "Sản phẩm tốt", "rating": 5},
  {"review_id": "102", "text": "Chất lượng kém", "rating": 1},
  {"review_id": "103", "text": "😀"}
]}
```

Response (nhãn/confidence chỉ minh họa):

```json
{
  "model_name": "DaNhanh_FastText",
  "results": [
    {"review_id": "101", "sentiment": "Positive", "confidence": 0.9},
    {"review_id": "102", "sentiment": "Negative", "confidence": 0.85},
    {"review_id": "103", "error": "unanalyzable_text"}
  ]
}
```

`review_id` là ID nội bộ database dạng chuỗi. Backend kiểm tra số lượng,
ID, nhãn hợp lệ và confidence hữu hạn trong [0,1], sau đó ghép kết quả theo ID.
Schema không đổi khi chuyển model; chỉ `model_name` đổi thành DaNhanh_FastText.

### POST /predict

Nhận `{text, rating?}`, trả `{model_name, sentiment, confidence}`.
Text rỗng sau tiền xử lý trả 422. Lỗi inference trả 500 với thông báo chung;
chi tiết được ghi ở log server.

## 5. Ý nghĩa các file

| File | Vai trò |
| --- | --- |
| `main.py` | Schema request, giới hạn batch, route dự đoán/health, xử lý lỗi HTTP. |
| `model_constants.py` | Tên và đường dẫn bộ FastText mặc định. |
| `model_loader.py` | Nạp một predictor, warm-up và dùng chung cho các request; không đọc registry cũ. |
| `fasttext_predictor.py` | Đọc export, chọn seed, kiểm tra checkpoint, tiền xử lý, chạy batch và gộp xác suất. |
| `requirements.txt` | TensorFlow/Keras, NumPy, Underthesea và dependencies API. |
| `Dockerfile` | Image Python 3.12, chạy Uvicorn cổng 8001. |
| `tests/test_predictor_contract.py` | Kiểm tra tiền xử lý, batch, xác suất trung bình và tính độc lập với rating. |
| `tests/test_fasttext_resources.py` | Kiểm tra chọn seed, tài nguyên, thứ tự lớp, thiếu fold và loại registry cũ. |
| `tests/test_inference_api.py` | Kiểm tra schema/response, startup, lỗi và giới hạn 32. |

## 6. Áp dụng bản mới

Từ thư mục gốc SrcCode:

```bash
docker compose up -d --build --no-deps ai-service backend
docker compose logs --tail=100 ai-service
curl -fsS http://localhost:8001/health
```

Health phải trả `model_name: DaNhanh_FastText` và đúng 5 checkpoint seed42.
Compose không mount `sentiment_models` vào AI Service nữa; volume cũ nếu có
không bị xóa khỏi Docker. Review mới/thiếu sentiment dùng model mới; review
đã hoàn thiện vẫn giữ kết quả và model_version cũ theo nghiệp vụ hiện tại.
Không chạy migration sửa hàng loạt nhãn cũ khi chuyển model.

Kiểm thử adapter/API không cần tải weights:

```bash
cd ai-service
python -m unittest discover -s tests -p 'test_*.py' -v
```

Đối chiếu weights thật cần môi trường TensorFlow/Keras đúng requirements và
bộ model đầy đủ. Không dùng kiểm thử bằng checkpoint giả để kết luận accuracy.
