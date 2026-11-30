from fastapi import FastAPI, Depends, HTTPException, status
from contextlib import asynccontextmanager
from review_engin.database import engine, get_async_session
from sqlalchemy import text
from typing import Annotated
from sqlalchemy.ext.asyncio import AsyncSession
import logging
from .routers import products,seller,review,analytics


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    await engine.dispose()


app = FastAPI(title="Review Engin Api", lifespan=lifespan)
app.include_router(products.router)
app.include_router(seller.router)
app.include_router(review.router)
app.include_router(analytics.router)


@app.get("/health", tags=["Health"])
async def health_check(
    session: Annotated[AsyncSession, Depends(get_async_session)],
) -> dict[str, str]:
    try:
        await session.execute(text("SELECT 1"))
    except Exception as exc:
        logging.exception("database health check failed")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database unavailable",
        ) from exc
    return {"status": "ok", "database": "connected"}
