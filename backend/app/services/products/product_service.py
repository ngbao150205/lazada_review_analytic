"""Product queries and writes; callers own the transaction and analysis workflow."""

from datetime import datetime

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.services.collection.product_url import normalize_product_url
from database.models import Product, Review


PLATFORM = "lazada"


def get_product(
    db: Session,
    platform_product_id: int,
    *,
    lock: bool = False,
    owner_id: int | None = None,
    platform: str = PLATFORM,
):
    """
    Tìm Product dựa trên:

    - platform
    - platform_product_id
    """

    query = (
        db.query(Product)
        .filter(
            Product.owner_id == owner_id,
            Product.platform == platform,
            Product.platform_product_id
            == str(platform_product_id),
        )
    )
    if lock:
        query = query.with_for_update()
    return query.first()


def create_product(
    db: Session,
    product_id: int,
    url: str,
    product_name: str | None = None,
    owner_id: int | None = None,
    platform: str = PLATFORM,
):
    """
    Tạo Product mới.
    """

    if platform == PLATFORM:
        url_product_id, url = normalize_product_url(url)
        if url_product_id != str(product_id):
            raise ValueError("Mã sản phẩm trong URL không khớp dữ liệu thu thập.")
    product = Product(
        owner_id=owner_id,
        platform_product_id=str(product_id),
        platform=platform,
        name=(
            product_name
            or f"Lazada Product {product_id}"
        ),
        url=url,
        product_type="my_product",
        total_reviews=0,
        is_active=True,
        last_crawled_at=datetime.utcnow(),
    )

    db.add(product)
    db.flush()

    return product


def update_product(
    product: Product,
    url: str,
    product_name: str | None = None,
):
    """
    Cập nhật thông tin Product
    sau mỗi lần crawl.
    """

    if product.platform == PLATFORM:
        url_product_id, url = normalize_product_url(url)
        if url_product_id != str(product.platform_product_id):
            raise ValueError("Mã sản phẩm trong URL không khớp dữ liệu thu thập.")
    product.url = url

    if product_name:
        product.name = product_name

    product.last_crawled_at = datetime.utcnow()
    product.updated_at = datetime.utcnow()


def product_belongs_to_owner(db: Session, product_id: int, owner_id: int) -> bool:
    """Check product ownership without exposing other users' product data."""
    return db.query(Product.id).filter(Product.id == product_id, Product.owner_id == owner_id).first() is not None


def list_owned_products(db: Session, owner_id: int) -> dict:
    """List saved products with actual review counts for one account."""
    review_count_subquery = (
        db.query(
            Review.product_id.label("product_id"),
            func.count(Review.id).label("review_count"),
        )
        .group_by(Review.product_id)
        .subquery()
    )

    products = (
        db.query(
            Product.id,
            Product.platform,
            Product.platform_product_id,
            Product.name,
            Product.url,
            Product.seller_name,
            Product.rating,
            Product.total_reviews,
            Product.product_type,
            Product.is_active,
            Product.created_at,
            Product.updated_at,
            Product.last_crawled_at,
            review_count_subquery.c.review_count,
        )
        .outerjoin(
            review_count_subquery,
            review_count_subquery.c.product_id == Product.id,
        )
        .filter(Product.owner_id == owner_id)
        .order_by(Product.created_at.desc())
        .all()
    )

    return {
        "products": [
            {
                "id": product.id,
                "platform": product.platform,
                "platform_product_id": product.platform_product_id,
                "name": product.name,
                "url": product.url,
                "seller_name": product.seller_name,
                "rating": product.rating,
                "total_reviews": product.review_count
                if product.review_count is not None
                else product.total_reviews,
                "stored_total_reviews": product.total_reviews,
                "product_type": product.product_type,
                "is_active": product.is_active,
                "created_at": product.created_at,
                "updated_at": product.updated_at,
                "last_crawled_at": product.last_crawled_at,
            }
            for product in products
        ]
    }
