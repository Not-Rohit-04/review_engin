from sqlalchemy.orm import mapped_column, Mapped, relationship
import uuid
from datetime import datetime
from .database import Base
from sqlalchemy import (
    DateTime,
    String,
    Uuid,
    text,
    func,
    Boolean,
    CheckConstraint,
    SmallInteger,
    Index,
    ForeignKey,
    Text,
    UniqueConstraint,
)
from pgvector.sqlalchemy import Vector


class Product(Base):
    __tablename__ = "products"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    sku: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(255))
    category: Mapped[str] = mapped_column(String(100), index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    reviews: Mapped[list["Review"]] = relationship(
        back_populates="product", cascade="all, delete-orphan"
    )


class Seller(Base):
    __tablename__ = "sellers"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    name: Mapped[str] = mapped_column(String(255), index=True, unique=True)
    city: Mapped[str] = mapped_column(String(100), index=True)
    state: Mapped[str] = mapped_column(String(100), index=True)
    is_verified: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=text("false")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    reviews: Mapped[list["Review"]] = relationship(
        back_populates="seller", cascade="all, delete-orphan"
    )


class Review(Base):
    __tablename__ = "reviews"
    __table_args__ = (
        CheckConstraint(
            "overall_rating >=1 AND overall_rating <=5",
            name="ck_reviews_overall_rating_range",
        ),
        Index("ix_reviews_product_seller", "product_id", "seller_id"),
        Index(
            "ix_reviews_product_location",
            "product_id",
            "reviewer_state",
            "reviewer_city",
        ),
        Index("ix_reviews_product_seller", "product_id", "seller_id"),
        Index(
            "ix_reviews_product_location",
            "product_id",
            "reviewer_state",
            "reviewer_city",
        ),
        Index(
            "ix_reviews_embedding_hnsw",
            "embedding",
            postgresql_using="hnsw",
            postgresql_with={"m": 16, "ef_construction": 64},
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    product_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("products.id", ondelete="CASCADE"), index=True
    )
    seller_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("sellers.id", ondelete="CASCADE"), index=True
    )

    reviewer_city: Mapped[str] = mapped_column(String(100), index=True)
    reviewer_state: Mapped[str] = mapped_column(String(100), index=True)
    pincode: Mapped[str | None] = mapped_column(String(10), nullable=True, index=True)

    overall_rating: Mapped[int] = mapped_column(SmallInteger)
    title: Mapped[str] = mapped_column(String(200))
    body: Mapped[str] = mapped_column(Text)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    product: Mapped["Product"] = relationship(back_populates="reviews")
    seller: Mapped["Seller"] = relationship(back_populates="reviews")
    aspects: Mapped[list["ReviewAspect"]] = relationship(
        back_populates="review", cascade="all,delete-orphan"
    )

    embedding: Mapped[list[float] | None] = mapped_column(Vector(768), nullable=True)


class ReviewAspect(Base):
    __tablename__ = "review_aspects"
    __table_args__ = (
        UniqueConstraint("review_id", "aspect", name="uq_review_aspects_review_aspect"),
        CheckConstraint(
            "rating >=1 AND rating <=5", name="ck_review_aspects_rating_range"
        ),
        CheckConstraint(
            "sentiment IN ('positive', 'neutral', 'negative')",
            name="ck_review_aspects_sentiment",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    review_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("reviews.id", ondelete="CASCADE"), index=True
    )
    aspect: Mapped[str] = mapped_column(String(50), index=True)
    rating: Mapped[int] = mapped_column(SmallInteger)
    sentiment: Mapped[str] = mapped_column(String(20))
    snippet: Mapped[str | None] = mapped_column(Text, nullable=True)

    review: Mapped["Review"] = relationship(back_populates="aspects")
