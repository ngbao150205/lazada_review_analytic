"""Find and insert source reviews without calling AI or committing transactions."""

from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.services.products.product_service import PLATFORM
from database.models import Product, Review


def convert_timestamp(timestamp):
    """
    Convert ISO review dates or legacy Unix timestamps to UTC datetimes.
    """

    if timestamp is None:
        return None

    try:
        if isinstance(timestamp, str) and not timestamp.strip().replace(".", "", 1).isdigit():
            date = datetime.fromisoformat(timestamp.strip().replace("Z", "+00:00"))
            return date.astimezone(timezone.utc).replace(tzinfo=None) if date.tzinfo else date
        value = float(timestamp)
        if value >= 1e12:
            value /= 1000
        return datetime.fromtimestamp(value, timezone.utc).replace(tzinfo=None)

    except (TypeError, ValueError, OSError, OverflowError):
        return None


def get_review(
    db: Session,
    review_id,
    owner_id: int | None = None,
    platform: str = PLATFORM,
    product_id: int | None = None,
):
    """
    Tìm review dựa trên:

    - platform
    - platform_review_id
    """

    if review_id is None:
        return None

    query = (
        db.query(Review)
        .join(Product, Product.id == Review.product_id)
        .filter(
            Product.owner_id == owner_id,
            Review.platform == platform,
            Review.platform_review_id
            == str(review_id),
        )
    )
    if product_id is not None:
        query = query.filter(Review.product_id == product_id)
    return query.first()


def create_review(
    db: Session,
    product: Product,
    review_data: dict,
):
    """
    Lưu review mới vào database.
    """

    review_id = review_data.get("review_id")

    if review_id is None:
        raise ValueError(
            "Review does not contain review_id"
        )

    content = review_data.get(
        "content",
        "",
    )

    if not content:
        content = ""

    review = Review(
        product_id=product.id,
        platform_review_id=str(review_id),
        platform=product.platform,
        customer_name=review_data.get(
            "customer_name"
        ),
        content=content,
        rating=review_data.get("rating"),
        review_date=convert_timestamp(
            review_data.get("created_at")
        ),
        is_analyzed=False,
    )

    db.add(review)
    db.flush()

    return review
