"""SQLAlchemy schema for accounts, products, review analysis and manual reports."""
from datetime import datetime

from sqlalchemy import (
    JSON, Boolean, Column, DateTime, Float, ForeignKey, Index, Integer,
    String, Text, UniqueConstraint,
)
from sqlalchemy.orm import relationship

from .base import Base


class User(Base):
    """Application account; sessions, reset links and API keys are stored separately."""
    __tablename__ = 'users'

    id = Column(Integer, primary_key=True)
    email = Column(String(320), nullable=False, unique=True, index=True)
    full_name = Column(String(100), nullable=False)
    password_hash = Column(String(255), nullable=False)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)


class LabelReport(Base):
    """A user report with frozen prediction data and manual moderation state."""
    __tablename__ = 'label_reports'

    id = Column(Integer, primary_key=True)
    review_id = Column(Integer, ForeignKey('reviews.id', ondelete='SET NULL'), nullable=True, index=True)
    product_id = Column(Integer, ForeignKey('products.id', ondelete='SET NULL'), nullable=True, index=True)
    reporter_id = Column(Integer, ForeignKey('users.id'), nullable=False, index=True)
    prediction_hash = Column(String(64), nullable=False)
    content = Column(Text, nullable=False)
    rating = Column(Integer, nullable=True)
    prediction = Column(JSON, nullable=False)
    proposed_label = Column(String(10), nullable=True)
    reason = Column(String(80), nullable=False)
    note = Column(String(2000), nullable=False, default='')
    status = Column(String(20), nullable=False, default='pending', index=True)
    confirmed_label = Column(String(10), nullable=True)
    reviewer_id = Column(Integer, ForeignKey('users.id'), nullable=True)
    review_note = Column(String(2000), nullable=False, default='')
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    reviewed_at = Column(DateTime, nullable=True)

    __table_args__ = (UniqueConstraint('reporter_id', 'review_id', 'prediction_hash', name='uq_report_prediction'),)


class ApprovedExample(Base):
    """Deduplicated, approved labels available for CSV export."""
    __tablename__ = 'approved_examples'

    id = Column(Integer, primary_key=True)
    text_hash = Column(String(64), nullable=False, unique=True)
    content = Column(Text, nullable=False)
    label = Column(String(10), nullable=False)
    report_id = Column(Integer, ForeignKey('label_reports.id'), nullable=False)
    approved_by = Column(Integer, ForeignKey('users.id'), nullable=False)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)


class ProductComparison(Base):
    """Immutable sentiment/issue comparison stored in a JSON snapshot."""
    __tablename__ = 'product_comparisons'

    id = Column(Integer, primary_key=True)
    owner_id = Column(Integer, ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True)
    product_a_id = Column(Integer, ForeignKey('products.id', ondelete='CASCADE'), nullable=False, index=True)
    product_b_id = Column(Integer, ForeignKey('products.id', ondelete='CASCADE'), nullable=False)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    payload = Column(JSON, nullable=False)


class AuthSession(Base):
    """Revocable login session identified by a hashed opaque token."""
    __tablename__ = 'auth_sessions'

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True)
    token_hash = Column(String(64), nullable=False, unique=True)
    expires_at = Column(DateTime, nullable=False, index=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)


class PasswordResetToken(Base):
    """Expiring, single-use password reset token stored as a hash."""
    __tablename__ = 'password_reset_tokens'

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True)
    token_hash = Column(String(64), nullable=False, unique=True)
    expires_at = Column(DateTime, nullable=False)
    used_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)


class UserApiToken(Base):
    """Personal API credential stored as a hash and revocable by its owner."""
    __tablename__ = 'user_api_tokens'

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True)
    token_hash = Column(String(64), nullable=False, unique=True)
    expires_at = Column(DateTime, nullable=False)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)


class AuthThrottle(Base):
    """Persistent counters for authentication rate limits."""
    __tablename__ = 'auth_throttles'

    key = Column(String(64), primary_key=True)
    window_start = Column(DateTime, nullable=False)
    attempts = Column(Integer, nullable=False)


class ReviewCollection(Base):
    """Receipt for an authenticated review import."""
    __tablename__ = 'review_collections'

    id = Column(Integer, primary_key=True)
    product_id = Column(Integer, ForeignKey('products.id'), nullable=False, index=True)
    source = Column(String(30), nullable=False)
    received_count = Column(Integer, nullable=False)
    accepted_count = Column(Integer, nullable=False)
    duplicate_count = Column(Integer, nullable=False)
    blank_count = Column(Integer, nullable=False)
    generated_id_count = Column(Integer, nullable=False)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)


class Product(Base):
    """Saved product owned by an account, identified by platform and source ID."""
    __tablename__ = 'products'

    # Source and completeness metadata shared by imports and URL collection.
    collection_context = Column(JSON, nullable=True)
    # NULL supports older products awaiting explicit assignment to an account.
    owner_id = Column(Integer, ForeignKey('users.id'), nullable=True, index=True)
    id = Column(Integer, primary_key=True, index=True)
    platform = Column(String(50), nullable=False, default='lazada', index=True)
    platform_product_id = Column(String(255), nullable=False)
    name = Column(String(500), nullable=False)
    url = Column(String(1000), nullable=False)
    seller_name = Column(String(255), nullable=True)
    rating = Column(Float, nullable=True)
    total_reviews = Column(Integer, nullable=False, default=0)
    product_type = Column(String(50), nullable=False, default='my_product', index=True)
    is_active = Column(Boolean, nullable=False, default=True, index=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)
    last_crawled_at = Column(DateTime, nullable=True)

    reviews = relationship('Review', back_populates='product', cascade='all, delete-orphan')

    analysis = relationship('ProductAnalysis', back_populates='product', uselist=False, cascade='all, delete-orphan')
    sentiment_trends = relationship('SentimentTrend', cascade='all, delete-orphan', passive_deletes=True)

    # Source IDs are unique within an owner; legacy unowned rows remain nullable.
    __table_args__ = (
        UniqueConstraint(
            'owner_id',
            'platform',
            'platform_product_id',
            name='uq_product_owner_platform_product',
        ),
        Index('ix_products_platform_product_id', 'platform', 'platform_product_id'),
    )


class Review(Base):
    """Original customer review and its one-to-one or multi-label analysis results."""
    __tablename__ = 'reviews'

    id = Column(Integer, primary_key=True, index=True)
    product_id = Column(Integer, ForeignKey('products.id', ondelete='CASCADE'), nullable=False, index=True)
    platform = Column(String(50), nullable=False, default='lazada', index=True)
    platform_review_id = Column(String(255), nullable=False)
    customer_name = Column(String(255), nullable=True)
    content = Column(Text, nullable=False)
    rating = Column(Integer, nullable=True)
    review_date = Column(DateTime, nullable=True)
    is_analyzed = Column(Boolean, nullable=False, default=False, index=True)
    # Issue eligibility and rule-check metadata, independent of model sentiment.
    issue_assessment = Column(JSON, nullable=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    product = relationship('Product', back_populates='reviews')

    analysis = relationship('ReviewAnalysis', back_populates='review', uselist=False, cascade='all, delete-orphan')

    issue_analysis = relationship('IssueAnalysis', back_populates='review', cascade='all, delete-orphan')

    risk_detection = relationship('RiskDetection', back_populates='review', uselist=False, cascade='all, delete-orphan')

    # A source review ID is unique within its product and platform.
    __table_args__ = (
        UniqueConstraint(
            'product_id',
            'platform',
            'platform_review_id',
            name='uq_review_product_platform_review',
        ),
        Index('ix_reviews_product_date', 'product_id', 'review_date'),
        Index('ix_reviews_platform_review_id', 'platform', 'platform_review_id'),
    )


class ReviewAnalysis(Base):
    """Model sentiment and confidence, with model version and prediction metadata."""
    __tablename__ = 'review_analysis'

    id = Column(Integer, primary_key=True, index=True)
    review_id = Column(Integer, ForeignKey('reviews.id', ondelete='CASCADE'), nullable=False, unique=True)
    sentiment = Column(String(50), nullable=False, index=True)
    confidence = Column(Float, nullable=True)
    model_version = Column(String(100), nullable=True)
    # Current inference uses model_only; saved historical methods are retained.
    analysis_method = Column(String(100), nullable=True)
    # Persist model metadata without changing the model label or confidence.
    decision_details = Column(JSON, nullable=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)

    review = relationship('Review', back_populates='analysis')


class IssueAnalysis(Base):
    """One concrete issue per row; a review can belong to multiple issue groups."""
    __tablename__ = 'issue_analysis'

    id = Column(Integer, primary_key=True, index=True)
    review_id = Column(Integer, ForeignKey('reviews.id', ondelete='CASCADE'), nullable=False, index=True)
    # PRODUCT_QUALITY, SHIPPING_LOGISTICS, CUSTOMER_SERVICE_RETURNS, PRICING_PROMOTIONS.
    issue_type = Column(String(100), nullable=False, index=True)
    matched_keyword = Column(String(255), nullable=True)
    # Internal phrase/context trace used to explain classification decisions.
    evidence = Column(JSON, nullable=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)

    review = relationship('Review', back_populates='issue_analysis')


class RiskDetection(Base):
    """Binary fraud/counterfeit alert with the rule version used to detect it."""
    __tablename__ = 'risk_detection'

    id = Column(Integer, primary_key=True, index=True)
    review_id = Column(Integer, ForeignKey('reviews.id', ondelete='CASCADE'), nullable=False, unique=True)
    risk_flag = Column(Boolean, nullable=False, default=False, index=True)
    rule_version = Column(String(64), nullable=True)
    risk_keyword = Column(String(255), nullable=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)

    review = relationship('Review', back_populates='risk_detection')


class ProductAnalysis(Base):
    """Only the latest complete aggregate for each product."""
    __tablename__ = 'product_analysis'

    id = Column(Integer, primary_key=True, index=True)
    product_id = Column(Integer, ForeignKey('products.id', ondelete='CASCADE'), nullable=False, unique=True)
    total_reviews = Column(Integer, nullable=False, default=0)
    analyzed_reviews = Column(Integer, nullable=False, default=0)
    positive_count = Column(Integer, nullable=False, default=0)
    negative_count = Column(Integer, nullable=False, default=0)
    neutral_count = Column(Integer, nullable=False, default=0)
    positive_rate = Column(Float, nullable=False, default=0)
    negative_rate = Column(Float, nullable=False, default=0)
    neutral_rate = Column(Float, nullable=False, default=0)
    issue_summary = Column(Text, nullable=True)
    risk_summary = Column(Text, nullable=True)
    rating_summary = Column(Text, nullable=True)
    insights = Column(JSON, nullable=True)
    analyzed_at = Column(DateTime, nullable=False, default=datetime.utcnow, index=True)

    product = relationship('Product', back_populates='analysis')


class SentimentTrend(Base):
    """Small sentiment-only points; never a historical dashboard."""
    __tablename__ = 'sentiment_trends'

    id = Column(Integer, primary_key=True)
    product_id = Column(Integer, ForeignKey('products.id', ondelete='CASCADE'), nullable=False)
    total_reviews = Column(Integer, nullable=False)
    analyzed_reviews = Column(Integer, nullable=False)
    positive_count = Column(Integer, nullable=False)
    negative_count = Column(Integer, nullable=False)
    neutral_count = Column(Integer, nullable=False)
    analyzed_at = Column(DateTime, nullable=False, default=datetime.utcnow)

    __table_args__ = (Index('ix_sentiment_trends_product_date', 'product_id', 'analyzed_at', 'id'),)
