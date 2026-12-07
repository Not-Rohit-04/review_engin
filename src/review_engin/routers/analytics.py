import uuid
from fastapi import HTTPException, status, APIRouter
from .products import Dbsession
from ..schemas import (
    ProductAnalyticalSummary,
    AspectSummary,
    LocationBreakdown,
    SellerBreakdown,
)
from ..models import Product, ReviewAspect, Review, Seller
from sqlalchemy import func, select

router = APIRouter(prefix="/analytics", tags=["Analytics"])


async def _ensure_product_exists(db: Dbsession, product_id: uuid.UUID) -> None:
    if not await db.get(Product, product_id):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Product not found."
        )


@router.get("/products/{product_id}/summary", response_model=ProductAnalyticalSummary)
async def get_product_summary(
    product_id: uuid.UUID,
    db: Dbsession,
):
    await _ensure_product_exists(product_id=product_id, db=db)

    # Total Reviews and Avg Rating ;

    stats_stmt = select(func.count(Review.id), func.avg(Review.overall_rating)).where(
        Review.product_id == product_id
    )
    total_reviews, avg_rating = (await db.execute(stats_stmt)).one()

    # star ratings distrubutions ;

    dist_stmt = (
        select(Review.overall_rating, func.count(Review.id))
        .where(Review.product_id == product_id)
        .group_by(Review.overall_rating)
    )

    distribution = {star: 0 for star in range(1, 6)}
    for rating, count in (await db.execute(dist_stmt)).all():
        distribution[rating] = count

    # Aspects breakdown ;

    aspect_expr = func.lower(ReviewAspect.aspect)
    aspect_stmt = (
        select(
            aspect_expr.label("aspect"),
            func.count(ReviewAspect.id).label("mention_count"),
            func.avg(ReviewAspect.rating).label("avg_rating"),
            func.count(ReviewAspect.id)
            .filter(ReviewAspect.sentiment == "positive")
            .label("positive"),
            func.count(ReviewAspect.id)
            .filter(ReviewAspect.sentiment == "negative")
            .label("negative"),
            func.count(ReviewAspect.id)
            .filter(ReviewAspect.sentiment == "neutral")
            .label("neutral"),
        )
        .join(Review, ReviewAspect.review_id == Review.id)
        .where(Review.product_id == product_id)
        .group_by(aspect_expr)
        .order_by(func.count(ReviewAspect.id).desc())
    )
    aspect_rows = (await db.execute(aspect_stmt)).all()

    return ProductAnalyticalSummary(
        product_id=product_id,
        total_reviews=total_reviews,
        avg_rating=round(float(avg_rating), 2) if avg_rating is not None else None,
        rating_distribution=distribution,
        aspects=[
            AspectSummary(
                aspect=row.aspect,
                mention_count=row.mention_count,
                avg_rating=round(float(row.avg_rating), 2),
                positive=row.positive,
                negative=row.negative,
                neutral=row.neutral,
            )
            for row in aspect_rows
        ],
    )


@router.get("/products/{product_id}/by-seller", response_model=list[SellerBreakdown])
async def get_product_by_seller(
    db: Dbsession,
    product_id: uuid.UUID,
):
    await _ensure_product_exists(product_id=product_id, db=db)

    stmt = (
        select(
            Seller.id.label("seller_id"),
            Seller.name.label("seller_name"),
            Seller.is_verified.label("is_verified"),
            func.count(Review.id).label("review_count"),
            func.avg(Review.overall_rating).label("avg_rating"),
        )
        .join(Review, Review.seller_id == Seller.id)
        .where(Review.product_id == product_id)
        .group_by(Seller.id, Seller.name, Seller.is_verified)
        .order_by(func.avg(Review.overall_rating).desc(), func.count(Review.id).desc())
    )

    rows = await db.execute(stmt)

    return [
        SellerBreakdown(
            seller_id=row.seller_id,
            seller_name=row.seller_name,
            is_verified=row.is_verified,
            review_count=row.review_count,
            avg_rating=round(float(row.avg_rating), 2),
        )
        for row in rows
    ]


@router.get(
    "/products/{product_id}/by-location", response_model=list[LocationBreakdown]
)
async def get_product_by_location(
    product_id: uuid.UUID,
    db: Dbsession,
):
    await _ensure_product_exists(product_id=product_id, db=db)
    city_expr = func.initcap(Review.reviewer_city)
    state_expr = func.initcap(Review.reviewer_state)

    stmt = (
        select(
            city_expr.label("city"),
            state_expr.label("state"),
            func.count(Review.id).label("review_count"),
            func.avg(Review.overall_rating).label("avg_rating"),
        )
        .where(Review.product_id == product_id)
        .group_by(city_expr, state_expr)
        .order_by(func.count(Review.id).desc())
    )

    rows = (await db.execute(stmt)).all()

    return [
        LocationBreakdown(
            city=row.city,
            state=row.state,
            review_count=row.review_count,
            avg_rating=round(float(row.avg_rating), 2),
        )
        for row in rows
    ]
