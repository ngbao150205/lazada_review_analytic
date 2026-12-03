"""Cancelable label reports, manual moderation and curated CSV export only."""

import csv
from datetime import datetime
import hashlib
import io
import json
import re
import unicodedata

from sqlalchemy import func, or_, text
from sqlalchemy.exc import IntegrityError

from app.errors import Conflict, InvalidInput, NotFound
from database.models import ApprovedExample, LabelReport, Product, Review, User


LABELS = {"Positive", "Neutral", "Negative"}


def text_hash(content):
    # Preserve the normalization used by previously approved examples.
    keep = ("0-9a-záàảãạâấầẩẫậăắằẳẵặéèẻẽẹêếềểễệíìỉĩị"
            "óòỏõọôốồổỗộơớờởỡợúùủũụưứừửữựýỳỷỹỵđ")
    value = unicodedata.normalize("NFC", content).lower()
    value = re.sub(r"(.)\1{2,}", r"\1\1", value)
    value = " ".join(re.sub(fr"[^{keep}\s]", " ", value).split())
    if not value:
        raise InvalidInput("Nội dung không có văn bản sử dụng được để tổng hợp dữ liệu.")
    return hashlib.sha256(value.encode()).hexdigest()


def owned_product(db, product_id, owner_id):
    product = db.query(Product).filter_by(id=product_id, owner_id=owner_id).first()
    if not product:
        raise NotFound("Không tìm thấy sản phẩm.")
    return product


def report_json(row):
    return {key: getattr(row, key) for key in (
        "id", "review_id", "product_id", "reporter_id", "content", "rating", "prediction",
        "proposed_label", "reason", "note", "status", "confirmed_label", "review_note", "created_at", "reviewed_at")}


def _existing_submission(db, row, proposed_label, reason, note):
    if row.status == "cancelled":
        row.status, row.proposed_label, row.reason, row.note = "pending", proposed_label, reason, note
        row.confirmed_label, row.reviewer_id, row.review_note, row.reviewed_at = None, None, "", None
        row.created_at = datetime.utcnow()
        db.commit()
    return report_json(row)


def create_report(db, user_id, review_id, proposed_label, reason, note):
    review = db.query(Review).join(Product).filter(Review.id == review_id, Product.owner_id == user_id).first()
    if not review:
        raise NotFound("Không tìm thấy đánh giá.")
    if not review.analysis or review.analysis.sentiment not in LABELS:
        raise InvalidInput("Đánh giá chưa có nhãn cảm xúc để báo sai.")
    prediction = {"sentiment": review.analysis.sentiment, "confidence": review.analysis.confidence,
                  "model_name": review.analysis.model_version, "method": review.analysis.analysis_method}
    # Include legacy raw fields when they exist so old reports remain idempotent.
    details = review.analysis.decision_details or {}
    fingerprint = {**prediction, "raw_sentiment": details.get("raw_sentiment", prediction["sentiment"]),
                   "raw_confidence": details.get("raw_confidence", prediction["confidence"])}
    digest = hashlib.sha256(json.dumps([review.content, review.rating, fingerprint], sort_keys=True).encode()).hexdigest()
    query = db.query(LabelReport).filter_by(reporter_id=user_id, review_id=review.id, prediction_hash=digest)
    existing = query.with_for_update().first()
    if existing:
        return _existing_submission(db, existing, proposed_label, reason, note)
    row = LabelReport(review_id=review.id, product_id=review.product_id, reporter_id=user_id,
                      prediction_hash=digest, content=review.content, rating=review.rating,
                      prediction=prediction, proposed_label=proposed_label, reason=reason, note=note)
    db.add(row)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        existing = query.with_for_update().first()
        if not existing:
            raise
        return _existing_submission(db, existing, proposed_label, reason, note)
    return report_json(row)


def cancel_report(db, user_id, report_id, expected_created_at):
    row = db.query(LabelReport).filter_by(id=report_id, reporter_id=user_id).with_for_update().first()
    if not row:
        raise NotFound("Không tìm thấy báo cáo.")
    if row.created_at != expected_created_at:
        raise Conflict("Báo cáo đã được gửi lại. Hãy tải lại trạng thái trước khi hủy.")
    if row.status == "cancelled":
        return report_json(row)
    if row.status != "pending":
        raise Conflict("Báo cáo đã được quản trị viên xử lý, không thể hủy.")
    row.status, row.reviewed_at = "cancelled", datetime.utcnow()
    db.commit()
    return report_json(row)


def review_report(db, report_id, admin_id, action, confirmed_label, note, expected_created_at):
    row = db.query(LabelReport).filter_by(id=report_id).with_for_update().first()
    if not row:
        raise NotFound("Không tìm thấy báo cáo.")
    if row.status != "pending":
        raise Conflict("Báo cáo đã bị hủy hoặc đã được xử lý. Hãy tải lại danh sách.")
    if row.created_at != expected_created_at:
        raise Conflict("Người dùng đã gửi lại báo cáo. Hãy tải lại nội dung trước khi xác nhận.")
    if action == "approve":
        if confirmed_label not in LABELS:
            raise InvalidInput("Chọn nhãn đúng trước khi xác nhận.")
        if confirmed_label == row.prediction.get("sentiment"):
            raise InvalidInput("Nhãn xác nhận phải khác nhãn bị báo sai; nếu nhãn model đúng, chọn Không chấp nhận.")
        if not row.content.strip() or len(row.content) > 5000:
            raise InvalidInput("Nội dung tổng hợp phải có từ 1 đến 5.000 ký tự.")
        digest = text_hash(row.content)
        if db.bind.dialect.name == "postgresql":
            lock = int(digest[:16], 16)
            if lock >= 2**63:
                lock -= 2**64
            db.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": lock})
        example = db.query(ApprovedExample).filter_by(text_hash=digest).first()
        if example and example.label != confirmed_label:
            raise Conflict("Nội dung này đã được xác nhận với nhãn khác. Cần đối chiếu lại nhãn trước khi tổng hợp.")
        if not example:
            db.add(ApprovedExample(text_hash=digest, content=row.content, label=confirmed_label,
                                   report_id=row.id, approved_by=admin_id))
        row.confirmed_label, row.status = confirmed_label, "approved"
    else:
        row.status = "rejected"
    row.reviewer_id, row.review_note, row.reviewed_at = admin_id, note, datetime.utcnow()
    db.commit()
    return report_json(row)


def report_summary(db):
    counts = dict(db.query(LabelReport.status, func.count(LabelReport.id))
                  .filter(LabelReport.status != "cancelled").group_by(LabelReport.status).all())
    examples = dict(db.query(ApprovedExample.label, func.count(ApprovedExample.id)).group_by(ApprovedExample.label).all())
    return {"pending": counts.get("pending", 0), "approved": counts.get("approved", 0),
            "rejected": counts.get("rejected", 0), "curated_examples": sum(examples.values()),
            "labels": examples}


def admin_reports(db, status, page, search):
    query = db.query(LabelReport, User).join(User, User.id == LabelReport.reporter_id).filter(
        LabelReport.status != "cancelled")
    if status != "all":
        query = query.filter(LabelReport.status == status)
    if search.strip():
        pattern = "%" + search.strip() + "%"
        query = query.filter(or_(LabelReport.content.ilike(pattern),
            User.email.ilike(pattern), User.full_name.ilike(pattern)))
    total = query.count()
    items = [{**report_json(row), "reporter_name": user.full_name, "reporter_email": user.email}
             for row, user in query.order_by(LabelReport.created_at.desc(), LabelReport.id.desc())
             .offset((page - 1) * 20).limit(20)]
    return {"reports": items, "page": page, "total": total, "total_pages": (total + 19) // 20}


def export_csv(db):
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(["text", "label_final", "sample_weight"])
    for row in db.query(ApprovedExample).order_by(ApprovedExample.id):
        writer.writerow([row.content, row.label, 1.0])
    return ("\ufeff" + output.getvalue()).encode("utf-8")


def list_user_reports(db, product_id, user_id):
    """Return the caller's reports, including cancelled reports, for an owned product."""
    owned_product(db, product_id, user_id)
    rows = db.query(LabelReport).filter_by(product_id=product_id, reporter_id=user_id).order_by(LabelReport.id.desc()).all()
    return {'reports': [report_json(row) for row in rows]}
