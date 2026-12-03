"""Product overview from saved sentiment percentages, concrete issues and risk."""

from collections import Counter
import copy
import json
from pathlib import Path

from app.services.risk.risk_service import serialize_risk


RULE_FILE = Path(__file__).resolve().parents[2] / 'rules' / 'insight_rules.json'
INSIGHT_RULES = json.loads(RULE_FILE.read_text(encoding='utf-8'))
INSIGHT_RULE_VERSION = INSIGHT_RULES['rule_version']
PUBLIC_FIELDS = ('rule_version', 'overview', 'assessment', 'strengths', 'weaknesses', 'priorities', 'priority_source')
LABELS = ('Positive', 'Neutral', 'Negative')


def collection_context(previous, result):
    """Keep source descriptions, never credentials or request headers."""
    previous = previous if isinstance(previous, dict) else {}
    source = str(result.get('crawl_source') or result.get('collection_provider') or 'unknown')[:80]
    return {'sources': sorted(set(previous.get('sources', []) + [source])),
            'last_source': source, 'last_status': str(result.get('crawl_status') or 'UNKNOWN')[:20],
            'last_batch_reviews': len(result.get('reviews') or []),
            'incomplete_stars': [s for s in result.get('incomplete_stars', []) if type(s) is int and 1 <= s <= 5],
            'scope': 'collected_reviews_only'}


def _number(value):
    return f'{value:,}'.replace(',', '.')


def _percentage(count, total):
    value = count / total * 100 if total else 0
    if 0 < value < .01:
        return '<0,01%'
    return f'{value:.2f}'.rstrip('0').rstrip('.').replace('.', ',') + '%'


def _assessment(counts, total):
    positive, neutral, negative = (counts[label] for label in LABELS)
    analyzed = positive + neutral + negative
    if not analyzed:
        return {'level': 'insufficient', 'label': 'Chưa đủ dữ liệu'}
    if positive > max(neutral, negative):
        if positive / total >= INSIGHT_RULES['very_positive_share']:
            return {'level': 'very_positive', 'label': 'Đón nhận rất tích cực'}
        return {'level': 'positive', 'label': 'Nghiêng về Positive'}
    if negative > max(positive, neutral):
        return {'level': 'negative', 'label': 'Nghiêng về Negative'}
    if neutral > max(positive, negative):
        return {'level': 'neutral', 'label': 'Nghiêng về Neutral'}
    return {'level': 'mixed', 'label': 'Phản hồi chưa đồng nhất'}


def _summary(sentiments, issues, risk_count, total):
    counts = {label: max(0, int(sentiments.get(label, 0))) for label in LABELS}
    analyzed = sum(counts.values())
    total = max(int(total or 0), analyzed)
    assessment = _assessment(counts, total)
    shares = {label: _percentage(counts[label], total) for label in LABELS}
    if analyzed:
        highest = [label for label in LABELS if counts[label] == max(counts.values())]
        lead = (f'{highest[0]} là nhóm cảm xúc chiếm tỷ lệ cao nhất.' if len(highest) == 1 else
                'Chưa có nhóm cảm xúc chiếm ưu thế rõ rệt.')
        overview = (f'{lead} Trên tổng {_number(total)} đánh giá đã lưu: '
                    f'Positive {shares["Positive"]}, Neutral {shares["Neutral"]}, Negative {shares["Negative"]}.')
        if analyzed < total:
            overview += f' Còn {_number(total - analyzed)}/{_number(total)} đánh giá chưa có kết quả cảm xúc.'
    else:
        overview = (f'Chưa có kết quả cảm xúc cho {_number(total)} đánh giá đã lưu.' if total else
                    'Chưa có đánh giá để nhận định tổng quan về sản phẩm.')

    positive, negative = counts['Positive'], counts['Negative']
    strengths = []
    if positive:
        strength_text = f'Tương ứng {_number(positive)}/{_number(total)} đánh giá đã lưu.'
        if positive / total > .5:
            strength_text += ' Phản hồi tích cực chiếm hơn một nửa tổng đánh giá.'
        elif positive > max(counts['Neutral'], negative):
            strength_text += ' Positive là nhóm cảm xúc phổ biến nhất.'
        strengths = [{'id': 'positive_sentiment', 'title': f'{shares["Positive"]} đánh giá tích cực (Positive)',
                      'text': strength_text}]

    groups = {row['id']: row for row in INSIGHT_RULES['groups']}
    issue_keys = sorted((key for key, value in issues.items() if key in groups and value > 0),
                        key=lambda key: (-issues[key], key))
    weaknesses = []
    if negative or issue_keys:
        weakness_text = (f'Tương ứng {_number(negative)}/{_number(total)} đánh giá đã lưu.' if analyzed else
                         'Chưa đủ kết quả cảm xúc để xác định tỷ lệ Negative.')
        if issue_keys:
            # Issues may come from Neutral as well as Negative reviews. Keep
            # these facts separate rather than attributing every issue to Negative.
            topics = ', '.join(groups[key]['title'].lower() for key in issue_keys)
            weakness_text += f' Các nhóm vấn đề đã ghi nhận gồm: {topics}.'
        elif negative:
            weakness_text += ' Kết quả issue đã lưu chưa xác định được nhóm vấn đề cụ thể.'
        weaknesses = [{'id': 'negative_sentiment',
                       'title': f'{shares["Negative"]} đánh giá tiêu cực (Negative)' if analyzed else 'Vấn đề đã ghi nhận',
                       'text': weakness_text}]

    if risk_count:
        priorities = [{'id': 'verify_risk', 'title': f'Xác minh {_number(risk_count)} đánh giá có cảnh báo rủi ro',
                       'text': f'Chiếm {_percentage(risk_count, total)} tổng đánh giá ({_number(risk_count)}/{_number(total)}).',
                       'action': 'Đối chiếu đơn hàng và nguồn gốc sản phẩm, liên hệ những khách hàng có phản ánh để làm rõ và xử lý.'}]
        source = 'risk'
    else:
        priorities = [{'id': 'improve.' + key, 'title': 'Cải thiện ' + groups[key]['title'].lower(),
                       'text': f'Nhóm này được ghi nhận trong {_number(issues[key])} đánh giá.',
                       'action': groups[key]['action']}
                      for key in issue_keys[:INSIGHT_RULES['max_items']]]
        if not priorities and negative:
            priorities = [{'id': 'review_negative', 'title': 'Rà soát các đánh giá Negative',
                           'text': f'Có {_number(negative)} đánh giá tiêu cực ({shares["Negative"]} tổng đánh giá) nhưng chưa xác định được nhóm vấn đề cụ thể.',
                           'action': 'Đọc lại các phản hồi này và liên hệ khách hàng để xác định nội dung cần cải thiện.'}]
        source = 'weakness' if priorities else 'none'
    return {'rule_version': INSIGHT_RULE_VERSION, 'overview': overview, 'assessment': assessment,
            'strengths': strengths, 'weaknesses': weaknesses, 'priorities': priorities, 'priority_source': source}


def build_product_insights(reviews, *, context=None):
    """Summarize saved labels/issues/risk; never reparse text to infer strengths."""
    reviews = list(reviews)
    sentiments, issues = Counter(), Counter()
    risk_count = 0
    valid_groups = {row['id'] for row in INSIGHT_RULES['groups']}
    for review in reviews:
        label = review.analysis.sentiment if review.analysis else None
        if label in LABELS:
            sentiments[label] += 1
        if label in {'Neutral', 'Negative'}:
            issues.update({item.issue_type for item in getattr(review, 'issue_analysis', ()) or ()
                           if item.issue_type in valid_groups})
        risk = getattr(review, 'risk_detection', None)
        if risk is not None and serialize_risk(risk, review.content)['risk_flag']:
            risk_count += 1
    return _summary(sentiments, issues, risk_count, len(reviews))


def public_insights(snapshot, *, sentiment_counts=None, issue_counts=None, risk_counts=None, total=None):
    """Render saved aggregates with the current formula, without inference/writes.

    Dashboard callers supply the saved totals, so old generic prose is replaced
    immediately. Other callers can project newly built overviews as-is.
    """
    if not isinstance(snapshot, dict):
        return None
    if sentiment_counts is not None:
        return _summary(sentiment_counts, issue_counts or {}, (risk_counts or {}).get('FLAGGED', 0), total)
    if snapshot.get('rule_version') == INSIGHT_RULE_VERSION:
        return {key: copy.deepcopy(snapshot[key]) for key in PUBLIC_FIELDS}
    return None
