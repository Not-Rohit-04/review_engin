import uuid
from typing import Annotated

from fastapi import HTTPException, status, Depends, Query, APIRouter
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_async_session
from ..models import Product
from ..schemas import ProductCreate, ProductResponse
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
