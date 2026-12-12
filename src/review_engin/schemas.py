import uuid
from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field
from typing import Literal


class ProductCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(..., min_length=1, max_length=255)
    category: str = Field(..., min_length=1, max_length=100)


class ProductResponse(ProductCreate):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    sku: str
    created_at: datetime


class SellerCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(..., min_length=1, max_length=255)
    city: str = Field(..., min_length=1, max_length=100)
    state: str = Field(..., min_length=1, max_length=100)


class SellerResponse(SellerCreate):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    is_verified: bool
    created_at: datetime


class ReviewAspectCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    aspect: str = Field(..., min_length=1, max_length=50)
    rating: int = Field(..., ge=1, le=5)
    sentiment: Literal["positive", "neutral", "negative"]
    snippet: str | None = None


class ReviewAspectResponse(ReviewAspectCreate):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    review_id: uuid.UUID


class ReviewCreate(BaseModel):

    model_config = ConfigDict(str_strip_whitespace=True)

    product_id: uuid.UUID
    seller_id: uuid.UUID

    reviewer_city: str = Field(..., min_length=1, max_length=100)
    reviewer_state: str = Field(..., min_length=1, max_length=100)
    pincode: str | None = Field(default=None, max_length=10)
    overall_rating: int = Field(..., ge=1, le=5)
    title: str = Field(..., min_length=1, max_length=200)
    body: str = Field(..., min_length=1)

    aspects: list[ReviewAspectCreate] = Field(default_factory=list)


class ReviewResponse(ReviewCreate):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID

    created_at: datetime

    aspects: list[ReviewAspectResponse] = Field(default_factory=list)


class ReviewSearchResult(BaseModel):
    review: ReviewResponse
    similarity: float = Field(..., ge=-1.0, le=1.0)


class AspectSummary(BaseModel):
    aspect: str
    mention_count: int
    avg_rating: float
    negative: int
    positive: int
    neutral: int


class ProductAnalyticalSummary(BaseModel):
    product_id: uuid.UUID
    total_reviews: int
    avg_rating: float | None
    rating_distribution: dict[int, int]
    aspects: list[AspectSummary]


class SellerBreakdown(BaseModel):
    seller_id: uuid.UUID
    seller_name: str
    is_verified: bool
    review_count: int
    avg_rating: float | None


class LocationBreakdown(BaseModel):
    city: str
    state: str
    review_count: int
    avg_rating: float


class ProductAskRequest(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    question: str = Field(..., min_length=3, max_length=500)
    reviewer_city: str | None = None
    seller_id: uuid.UUID | None = None
    top_k: int = Field(..., ge=5, le=20, default=5)
    min_similarity: float = Field(..., default=0.3, ge=0.0, le=1.0)


class ProductAskSource(BaseModel):
    review_id: uuid.UUID
    title: str
    overall_rating: int
    similarity: float


class ProductAskResponse(BaseModel):
    product_id: uuid.UUID
    question: str
    answer: str
    sources: list[ProductAskSource]
