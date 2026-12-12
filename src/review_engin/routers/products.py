import uuid
from typing import Annotated

from fastapi import HTTPException, status, Depends, Query, APIRouter
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_async_session
from ..models import Product, Review
from ..schemas import (
    ProductCreate,
    ProductResponse,
    ProductAskSource,
    ProductAskRequest,
    ProductAskResponse,
)
from ..services.aspect_extractor import generate_embedding
from ..services.rag import answer_product_question
import re
import secrets

router = APIRouter(prefix="/product", tags=["Products"])
Dbsession = Annotated[AsyncSession, Depends(get_async_session)]


def generate_sku(category: str):
    prefix = re.sub(r"[^A-Za-z0-9]", "", category).upper()[:3] or "PRD"
    return f"{prefix}-{secrets.token_hex(4).upper()}"


@router.post("/", response_model=ProductResponse, status_code=status.HTTP_201_CREATED)
async def create_product(payload: ProductCreate, db: Dbsession):
    product = Product(**payload.model_dump(), sku=generate_sku(payload.category))
    db.add(product)

    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Product with SKU '{product.sku}' already existed.",
        )

    await db.refresh(product)

    return product


@router.get("/", response_model=list[ProductResponse])
async def get_product(
    db: Dbsession,
    category: str | None = None,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    stmt = (
        select(Product).order_by(Product.created_at.desc()).limit(limit).offset(offset)
    )
    if category:
        stmt = stmt.where(Product.category.ilike(category))

    result = await db.execute(stmt)

    return result.scalars().all()


@router.get("/{product_id}", response_model=ProductResponse)
async def get_product_by_id(product_id: uuid.UUID, db: Dbsession):
    product = await db.get(Product, product_id)
    if not product:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Product not found."
        )
    return product


@router.post("/{product_id}/ask", response_model=ProductAskResponse)
async def ask_product(
    product_id: uuid.UUID,
    payload: ProductAskRequest,
    db: Dbsession,
):
    product = await db.get(Product, product_id)
    if not product:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Product not found."
        )

    query_embedding = await generate_embedding(
        text=payload.question, task_type="RETRIEVAL_DOCUMENT"
    )

    if query_embedding is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Embedding service unavailable at the moment.",
        )

    distance_expr = Review.embedding.cosine_distance(query_embedding)
    max_distance = 1.0 - payload.min_similarity

    stmt = (
        select(Review, distance_expr.label("distance"))
        .where(
            Review.product_id == product_id,
            Review.embedding.is_not(None),
            distance_expr <= max_distance,
        )
        .order_by(distance_expr)
        .limit(payload.top_k)
    )

    if payload.reviewer_city:
        stmt = stmt.where(Review.reviewer_city.ilike(payload.reviewer_city))
    if payload.seller_id:
        stmt = stmt.where(Review.seller_id == payload.seller_id)

    result = await db.execute(stmt)
    rows = result.all()

    if not rows:
        return ProductAskResponse(
            product_id=product_id,
            question=payload.question,
            answer="Not enough matching reviews to answer this question.",
            sources=[],
        )

    matched_review = [review for review, _ in rows]
    answer = await answer_product_question(
        question=payload.question, reviews=matched_review
    )

    if answer is None:
        raise HTTPException(status_code=503, detail="AI service unavailable")

    return ProductAskResponse(
        product_id=product_id,
        question=payload.question,
        answer=answer,
        sources=[
            ProductAskSource(
                review_id=review.id,
                title=review.title,
                overall_rating=review.overall_rating,
                similarity=round(1.0 - float(distance), 4),
            )
            for review, distance in rows
        ],
    )
