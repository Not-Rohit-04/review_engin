import uuid
from fastapi import HTTPException, status, APIRouter
from .products import Dbsession
from ..schemas import (
    ProductAnalyticalSummary,
    AspectSummary,
    LocationBreakdown,
    SellerSummary,
)
from ..models import Product, ReviewAspect, Review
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
                avg_rating=round(float(avg_rating), 2),
                positive=row.positive,
                negative=row.negative,
                neutral=row.neutral,
            )
            for row in aspect_rows
        ],
    )
