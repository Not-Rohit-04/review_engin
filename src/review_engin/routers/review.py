import uuid
from typing import Literal

from fastapi import HTTPException, status, Query, APIRouter
from sqlalchemy import select, and_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import selectinload
import asyncio

from ..models import Product, Seller, Review, ReviewAspect
from .products import Dbsession
from ..schemas import ReviewCreate, ReviewResponse
from ..services.aspect_extractor import (
    extract_aspects,
    generate_embedding,
    review_embedding_text,
)

router = APIRouter(prefix="/reviews", tags=["Reviews"])


@router.post("/", response_model=ReviewResponse, status_code=status.HTTP_201_CREATED)
async def create_review(
    db: Dbsession,
    playload: ReviewCreate,
):
    if not await db.get(Product, playload.product_id):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Product Not Found."
        )
    if not await db.get(Seller, playload.seller_id):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Seller Not Found."
        )

    embedding_text = review_embedding_text(title=playload.title, body=playload.body)

    aspects_to_save = playload.aspects

    if not aspects_to_save:
        aspects_to_save, embedding = await asyncio.gather(
            extract_aspects(title=playload.title, body=playload.body),
            generate_embedding(embedding_text, task_type="RETRIEVAL_DOCUMENT"),
        )

    else:
        embedding = await generate_embedding(
            embedding_text, task_type="RETRIEVAL_DOCUMENT"
        )

    review_data = playload.model_dump(exclude={"aspects"})
    review = Review(
        **review_data,
        embedding=embedding,
        aspects=[ReviewAspect(**a.model_dump()) for a in aspects_to_save],
    )
    db.add(review)

    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Duplicate aspects found."
        )

    stmt = (
        select(Review)
        .options(selectinload(Review.aspects))
        .where(Review.id == review.id)
    )

    result = await db.execute(stmt)
    return result.scalar_one()


@router.get("/", response_model=list[ReviewResponse])
async def get_reviews(
    db: Dbsession,
    product_id: uuid.UUID | None = None,
    seller_id: uuid.UUID | None = None,
    city: str | None = None,
    state: str | None = None,
    pincode: str | None = None,
    min_rating: int | None = Query(default=None, ge=1, le=5),
    max_rating: int | None = Query(default=None, ge=1, le=5),
    aspect: str | None = None,
    sentiment: Literal["positive", "neutral", "negative"] | None = None,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    stmt = (
        select(Review)
        .options(selectinload(Review.aspects))
        .order_by(Review.created_at.desc())
        .limit(limit)
        .offset(offset)
    )

    if product_id:
        stmt = stmt.where(Review.product_id == product_id)
    if seller_id:
        stmt = stmt.where(Review.seller_id == seller_id)
    if city:
        stmt = stmt.where(Review.reviewer_city.ilike(city))
    if state:
        stmt = stmt.where(Review.reviewer_state.ilike(state))
    if pincode:
        stmt = stmt.where(Review.pincode == pincode)
    if min_rating is not None:
        stmt = stmt.where(Review.overall_rating >= min_rating)
    if max_rating is not None:
        stmt = stmt.where(Review.overall_rating <= max_rating)

    aspects_filter = []

    if aspect:
        aspects_filter.append(ReviewAspect.aspect.ilike(aspect))

    if sentiment:
        aspects_filter.append(ReviewAspect.sentiment == sentiment)
    if aspects_filter:
        stmt = stmt.where(Review.aspects.any(and_(*aspects_filter)))

    result = await db.execute(stmt)

    return result.scalars().all()


@router.get("/{review_id}", response_model=ReviewResponse)
async def get_review_by_id(db: Dbsession, review_id: uuid.UUID):
    stmt = (
        select(Review)
        .options(selectinload(Review.aspects))
        .where(Review.id == review_id)
    )

    result = await db.execute(stmt)
    review = result.scalar_one_or_none()

    if not review:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Review not found."
        )

    return review
