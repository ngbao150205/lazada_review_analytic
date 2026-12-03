"""Compare saved model sentiments and classified issues without re-reading text."""

from collections import Counter
import copy
from datetime import date, datetime, time, timedelta
import json
from pathlib import Path

from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import joinedload, selectinload

from app.errors import Conflict, InvalidInput, NotFound
from app.services.issues.issue_classifier import ISSUE_LABELS
from database.models import Product, ProductComparison, Review


RULES = json.loads((Path(__file__).resolve().parents[2] / 'rules' / 'comparison_rules.json').read_text())
LABELS = ('Positive', 'Neutral', 'Negative')
FORMAT = 'sentiment_issues'


class ComparisonNotFound(NotFound):
    pass


class ComparisonBusy(Conflict):
    pass


def percentage(count, total):
    return round(count * 100 / total, 1) if total else None


def public_comparison(row):
    payload = row.payload
    if payload.get('format') == FORMAT:
        return {'id': row.id, 'created_at': row.created_at.isoformat(), **copy.deepcopy(payload)}
    # Old aspect snapshots lack historical issue labels. Never substitute live
    # reviews or silently infer four issue groups from the old thirteen topics.
    return {'id': row.id, 'created_at': row.created_at.isoformat(), 'format': 'legacy_aspects',
            'window': copy.deepcopy(payload.get('window', {})),
            'products': {side: {key: product.get(key) for key in ('id', 'name', 'total_reviews', 'analyzed_reviews')}
                         for side, product in payload['products'].items()},
            'message': 'Lần so sánh này được lưu theo phiên bản cũ. Hãy tạo lần so sánh mới để đối chiếu sentiment và issue của hai sản phẩm.'}


def owned_comparison(db, product_id, comparison_id, owner_id):
    row = db.query(ProductComparison).filter_by(id=comparison_id, product_a_id=product_id, owner_id=owner_id).first()
    if row is None or db.query(Product.id).filter(Product.id.in_([row.product_a_id, row.product_b_id]),
                                                Product.owner_id == owner_id).count() != 2:
        raise ComparisonNotFound('Không tìm thấy lần so sánh.')
    return row


def summarize_reviews(product, reviews):
    sentiments, issues, model_versions, issue_versions = Counter(), Counter(), Counter(), Counter()
    checked, with_issues = 0, 0
    for review in reviews:
        analysis = review.analysis
        if analysis and analysis.sentiment in LABELS:
            sentiments[analysis.sentiment] += 1
            model_versions[analysis.model_version or 'unknown'] += 1
        groups = {item.issue_type for item in review.issue_analysis if item.issue_type in ISSUE_LABELS}
        issues.update(groups)  # One review counts once in each classified group.
        with_issues += bool(groups)
        assessment = review.issue_assessment
        if (isinstance(assessment, dict) and assessment) or groups:
            checked += 1
            versions = {assessment.get('rule_version')} if isinstance(assessment, dict) else set()
            versions.update((item.evidence or {}).get('rule_version') for item in review.issue_analysis
                            if item.issue_type in groups and isinstance(item.evidence, dict))
            issue_versions.update(versions - {None, ''} or {'unknown'})
    total, analyzed = len(reviews), sum(sentiments.values())
    return {'id': product.id, 'name': product.name, 'total_reviews': total,
            'analyzed_reviews': analyzed, 'unanalyzed_reviews': total - analyzed,
            'issue_analyzed_reviews': checked, 'reviews_with_issues': with_issues,
            'sentiments': {label: {'count': sentiments[label], 'percentage': percentage(sentiments[label], analyzed)}
                           for label in LABELS},
            'issues': {kind: {'count': issues[kind], 'percentage': percentage(issues[kind], total)} for kind in ISSUE_LABELS},
            'model_versions': dict(model_versions), 'issue_rule_versions': dict(issue_versions)}


def compare_metrics(products, kind):
    rows = []
    totals = {side: item['analyzed_reviews' if kind == 'sentiments' else 'total_reviews']
              for side, item in products.items()}
    sufficient = min(totals.values()) >= RULES['min_reviews_per_product']
    if kind == 'issues':
        sufficient = sufficient and all(item['issue_analyzed_reviews'] == item['total_reviews'] for item in products.values())
    titles = {label: label for label in LABELS} if kind == 'sentiments' else ISSUE_LABELS
    for key, title in titles.items():
        left, right = products['a'][kind][key], products['b'][kind][key]
        delta = (100 * left['count'] / totals['a'] - 100 * right['count'] / totals['b']) if all(totals.values()) else None
        relation = ('insufficient' if not sufficient or delta is None else 'similar'
                    if abs(delta) < RULES['difference_percentage_points'] else 'a_more' if delta > 0 else 'b_more')
        rows.append({'id': key, 'title': title, 'a': left, 'b': right,
                     'delta_pp': round(delta, 1) if delta is not None else None,
                     'sufficient': sufficient, 'relation': relation})
    return rows


def _findings(sentiments, issues, products):
    strengths, weaknesses = [], []
    names = {side: product['name'] for side, product in products.items()}
    for kind, rows in [('sentiment', sentiments), ('issue', issues)]:
        for row in rows:
            if row['relation'] not in {'a_more', 'b_more'} or kind == 'sentiment' and row['id'] == 'Neutral':
                continue
            higher = row['relation'] == 'a_more'
            favorable = higher if row['id'] == 'Positive' else not higher
            direction = 'cao hơn' if higher else 'thấp hơn'
            subject = f"review {row['id']}" if kind == 'sentiment' else f"review ghi nhận vấn đề {row['title'].lower()}"
            item = {'id': f"{kind}.{row['id']}", 'title': row['title'], 'kind': kind,
                    'difference': abs(row['delta_pp']),
                    'text': f"{names['a']} có tỷ lệ {subject} {direction} {names['b']} {abs(row['delta_pp']):g} điểm phần trăm trong dữ liệu đã lưu."}
            (strengths if favorable else weaknesses).append(item)
    for items in (strengths, weaknesses):
        items.sort(key=lambda item: (-item['difference'], item['id']))
    summary = []
    for side, item in products.items():
        if item['analyzed_reviews']:
            summary.append(f"{item['name']}: Positive {item['sentiments']['Positive']['percentage']:g}%, Negative {item['sentiments']['Negative']['percentage']:g}% trên các đánh giá đã có nhãn.")
        else:
            summary.append(f"{item['name']} chưa có kết quả sentiment.")
        recorded = [key for key, value in item['issues'].items() if value['count']]
        if recorded:
            largest = max(item['issues'][key]['count'] for key in recorded)
            top = [ISSUE_LABELS[key].lower() for key in recorded if item['issues'][key]['count'] == largest]
            summary.append('Nhóm vấn đề được ghi nhận nhiều nhất: ' + ', '.join(top) + '.')
        else:
            summary.append('Chưa ghi nhận nhóm issue cụ thể trong dữ liệu đã lưu.')
    return {'summary': ' '.join(summary), 'strengths': strengths[:RULES['max_findings']],
            'weaknesses': weaknesses[:RULES['max_findings']]}


def create_comparison(db, product_id, competitor_id, *, owner_id, start_date=None, end_date=None):
    if product_id == competitor_id:
        raise InvalidInput('Hãy chọn hai sản phẩm khác nhau.')
    if start_date and end_date and start_date > end_date:
        raise InvalidInput('Ngày bắt đầu phải trước hoặc bằng ngày kết thúc.')
    if end_date == date.max:
        raise InvalidInput('Ngày kết thúc vượt phạm vi hỗ trợ.')
    try:
        # Ordered shared product locks prevent concurrent collection from
        # replacing one side while this snapshot is assembled.
        try:
            products = db.query(Product).filter(Product.id.in_([product_id, competitor_id]), Product.owner_id == owner_id).order_by(
                Product.id).with_for_update(read=True, nowait=True).all()
        except OperationalError as error:
            if getattr(error.orig, 'sqlstate', None) == '55P03':
                raise ComparisonBusy('Sản phẩm đang được cập nhật. Vui lòng thử so sánh khi hoàn tất.') from error
            raise
        if len(products) != 2:
            raise ComparisonNotFound('Không tìm thấy sản phẩm.')
        by_id = {product.id: product for product in products}
        selected = {'a': by_id[product_id], 'b': by_id[competitor_id]}
        query = db.query(Review).options(joinedload(Review.analysis), selectinload(Review.issue_analysis)).filter(
            Review.product_id.in_([product_id, competitor_id]))
        if start_date:
            query = query.filter(Review.review_date >= datetime.combine(start_date, time.min))
        if end_date:
            query = query.filter(Review.review_date < datetime.combine(end_date, time.min) + timedelta(days=1))
        reviews = {'a': [], 'b': []}
        for review in query.order_by(Review.id):
            if review.content and review.content.strip():
                reviews['a' if review.product_id == product_id else 'b'].append(review)
        if not all(reviews.values()):
            raise InvalidInput('Mỗi sản phẩm cần ít nhất một review có bình luận trong phạm vi đã chọn.')
        metrics = {side: summarize_reviews(product, reviews[side]) for side, product in selected.items()}
        sentiment_rows, issue_rows = compare_metrics(metrics, 'sentiments'), compare_metrics(metrics, 'issues')
        warnings = []
        if any(item['analyzed_reviews'] < RULES['min_reviews_per_product'] for item in metrics.values()):
            warnings.append(f"Cần ít nhất {RULES['min_reviews_per_product']} review có nhãn mỗi sản phẩm để nhận xét chênh lệch sentiment.")
        if any(item['unanalyzed_reviews'] for item in metrics.values()):
            warnings.append('Một phần review chưa có nhãn. Tỷ lệ sentiment chỉ tính trên review đã có nhãn hợp lệ.')
        if any(item['issue_analyzed_reviews'] < item['total_reviews'] for item in metrics.values()):
            warnings.append('Một phần review chưa có kết quả kiểm tra issue. Số liệu issue chỉ phản ánh các vấn đề đã lưu; chưa đưa ra nhận xét chênh lệch issue.')
        if any(item['total_reviews'] < RULES['min_reviews_per_product'] for item in metrics.values()):
            warnings.append(f"Cần ít nhất {RULES['min_reviews_per_product']} review mỗi sản phẩm để nhận xét chênh lệch issue.")
        for key, title in [('model_versions', 'model sentiment'), ('issue_rule_versions', 'rule issue')]:
            versions = [set(item[key]) for item in metrics.values()]
            if versions[0] != versions[1] or any(len(value) != 1 or 'unknown' in value for value in versions):
                warnings.append(f'Phiên bản {title} khác nhau hoặc chưa rõ; cần cân nhắc khi đối chiếu kết quả đã lưu.')
        if start_date or end_date:
            warnings.append('Bộ lọc dùng ngày review; review thiếu ngày được loại khỏi cả hai bên.')
        for side, product in selected.items():
            context = product.collection_context or {}
            if context.get('last_status') not in {None, 'FULL'}:
                warnings.append(f"{product.name}: lượt thu thập gần nhất chỉ có một phần dữ liệu.")
        payload = {'format': FORMAT, 'rule_version': RULES['rule_version'],
                   'window': {'start_date': start_date.isoformat() if start_date else None,
                              'end_date': end_date.isoformat() if end_date else None, 'source': 'current_saved_reviews'},
                   'products': metrics, 'sentiment_comparison': sentiment_rows, 'issue_comparison': issue_rows,
                   'findings': _findings(sentiment_rows, issue_rows, metrics),
                   'policy': RULES, 'warnings': warnings,
                   'counting_note': 'Sentiment tính trên review đã có nhãn; issue tính trên tổng review có nội dung của từng sản phẩm. Mỗi review tính một lần trong mỗi nhóm issue, có thể thuộc nhiều nhóm. Không ghi nhận issue không đồng nghĩa sản phẩm không có vấn đề.'}
        snapshot = ProductComparison(owner_id=owner_id, product_a_id=product_id, product_b_id=competitor_id, payload=payload)
        db.add(snapshot)
        db.commit()
        return public_comparison(snapshot)
    except Exception:
        db.rollback()
        raise


def list_comparisons(db, product_id, owner_id, page, page_size):
    """Return paginated snapshots while both products belong to the caller."""
    query = db.query(ProductComparison).filter_by(owner_id=owner_id, product_a_id=product_id).join(
        Product, Product.id == ProductComparison.product_b_id).filter(Product.owner_id == owner_id)
    total = query.count()
    rows = query.order_by(ProductComparison.created_at.desc(), ProductComparison.id.desc()).offset(
        (page - 1) * page_size).limit(page_size).all()
    return {'comparisons': [{'id': row.id, 'created_at': row.created_at,
                            'competitor_name': row.payload['products']['b']['name'],
                            'competitor_id': row.product_b_id, 'window': row.payload['window']} for row in rows],
            'pagination': {'page': page, 'page_size': page_size, 'total': total,
                           'total_pages': (total + page_size - 1) // page_size}}
