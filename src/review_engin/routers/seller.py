import uuid
from fastapi import  HTTPException,status,Query,APIRouter
from sqlalchemy.exc import IntegrityError
from sqlalchemy import select

from .products import Dbsession
from ..schemas import SellerCreate,SellerResponse
from ..models import Seller 

router = APIRouter(prefix="/seller",tags=["Sellers"])

@router.post('/',response_model=SellerResponse,status_code=status.HTTP_201_CREATED)
async def create_seller(
    playload : SellerCreate,
    db : Dbsession,
):
    seller = Seller(**playload.model_dump())
    db.add(seller)
    
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Seller '{playload.name}' already exists."
        )
    
    await db.refresh(seller)
    return seller

@router.get('/',response_model=list[SellerResponse])
async def list_seller(
    db : Dbsession,
    city : str | None = None,
    state : str | None = None,
    is_verified : bool | None = None,
    limit : int = Query(default=20,ge=1,le=100),
    offset : int = Query(default=0,ge=0)
):
    stmt = select(Seller).order_by(Seller.created_at.desc()).limit(limit).offset(offset)
    if city :
        stmt = stmt.where(Seller.city.ilike(city))
    if state : 
        stmt = stmt.where(Seller.state.ilike(state))
    if is_verified is not None:
        stmt = stmt.where(Seller.is_verified == is_verified)
    
    result = await db.execute(statement=stmt)
    return result.scalars().all()

@router.get('/{seller_id}',response_model=SellerResponse)
async def get_seller_by_id(
    db:Dbsession,
    seller_id : uuid.UUID,
):
    seller = await db.get(Seller,seller_id)
    if not seller_id :
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Seller not found"
        )
    return seller
    
@router.patch('/{seller_id}/verify',response_model=SellerResponse)
async def verify_seller(
    db : Dbsession,
    seller_id : uuid.UUID,
):
    seller = await db.get(Seller,seller_id)
    if not seller:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Seller not found"
        )
    seller.is_verified = True
    await db.commit()
    await db.refresh(seller)
    
    return seller