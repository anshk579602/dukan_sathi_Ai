from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User, Shop, Product, StockMovement
from app.schemas import (
    ProductCreateRequest,
    ProductUpdateRequest,
    StockAdjustmentRequest,
    ProductResponse,
    StockMovementResponse,
    rupees_to_paise,
    qty_to_milli,
    milli_to_qty,
)
from app.security import get_current_user, get_current_shop
from app.services.inventory_service import (
    create_product,
    adjust_product_stock,
    to_product_response,
)

router = APIRouter(tags=["Inventory & Products"])


@router.post("/products", response_model=ProductResponse, status_code=status.HTTP_201_CREATED)
def add_product(
    req: ProductCreateRequest,
    current_user: User = Depends(get_current_user),
    current_shop: Shop = Depends(get_current_shop),
    db: Session = Depends(get_db),
):
    product = create_product(db, current_shop.id, current_user.id, req)
    return to_product_response(product)


@router.get("/products", response_model=List[ProductResponse])
def list_products(
    search: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    low_stock_only: bool = Query(default=False),
    current_shop: Shop = Depends(get_current_shop),
    db: Session = Depends(get_db),
):
    query = db.query(Product).filter(Product.shop_id == current_shop.id, Product.is_active == True)
    if search and search.strip():
        q = f"%{search.strip()}%"
        query = query.filter((Product.name.ilike(q)) | (Product.aliases.ilike(q)) | (Product.category.ilike(q)))
    if category and category.strip():
        query = query.filter(Product.category == category.strip())

    products = query.order_by(Product.name.asc()).all()
    responses = [to_product_response(p) for p in products]
    if low_stock_only:
        responses = [r for r in responses if r.is_low_stock]
    return responses


@router.patch("/products/{product_id}", response_model=ProductResponse)
def update_product(
    product_id: str,
    req: ProductUpdateRequest,
    current_shop: Shop = Depends(get_current_shop),
    db: Session = Depends(get_db),
):
    product = (
        db.query(Product)
        .filter(Product.id == product_id, Product.shop_id == current_shop.id)
        .first()
    )
    if not product:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Product not found in your shop.",
        )

    if req.name is not None:
        product.name = req.name.strip()
    if req.aliases is not None:
        product.aliases = req.aliases.strip()
    if req.category is not None:
        product.category = req.category.strip()
    if req.unit is not None:
        product.unit = req.unit
    if req.min_stock_threshold is not None:
        product.min_stock_milli = qty_to_milli(req.min_stock_threshold)
    if req.purchase_price is not None:
        product.purchase_price_paise = rupees_to_paise(req.purchase_price)
    if req.selling_price is not None:
        product.selling_price_paise = rupees_to_paise(req.selling_price)
    if req.manual_low_stock_flag is not None:
        product.manual_low_stock_flag = req.manual_low_stock_flag

    db.commit()
    db.refresh(product)
    try:
        from app.services.excel_service import sync_shop_to_excel_file
        sync_shop_to_excel_file(db, current_shop)
    except Exception:
        pass
    return to_product_response(product)


@router.delete("/products/{product_id}")
def delete_product(
    product_id: str,
    current_shop: Shop = Depends(get_current_shop),
    db: Session = Depends(get_db),
):
    product = (
        db.query(Product)
        .filter(Product.id == product_id, Product.shop_id == current_shop.id)
        .first()
    )
    if not product:
        raise HTTPException(status_code=404, detail="Product not found in your shop.")
    product.is_active = False
    db.commit()
    try:
        from app.services.excel_service import sync_shop_to_excel_file
        sync_shop_to_excel_file(db, current_shop)
    except Exception:
        pass
    return {"message": f"Product '{product.name}' removed from active inventory."}


@router.post("/products/{product_id}/stock-adjustment", response_model=ProductResponse)
def adjust_stock(
    product_id: str,
    req: StockAdjustmentRequest,
    current_user: User = Depends(get_current_user),
    current_shop: Shop = Depends(get_current_shop),
    db: Session = Depends(get_db),
):
    product = (
        db.query(Product)
        .filter(Product.id == product_id, Product.shop_id == current_shop.id)
        .first()
    )
    if not product:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Product not found in your shop.",
        )
    updated = adjust_product_stock(db, current_shop.id, current_user.id, product, req)
    return to_product_response(updated)


@router.get("/products/{product_id}/movements", response_model=List[StockMovementResponse])
def get_product_movements(
    product_id: str,
    current_shop: Shop = Depends(get_current_shop),
    db: Session = Depends(get_db),
):
    product = (
        db.query(Product)
        .filter(Product.id == product_id, Product.shop_id == current_shop.id)
        .first()
    )
    if not product:
        raise HTTPException(status_code=404, detail="Product not found.")

    movements = (
        db.query(StockMovement)
        .filter(StockMovement.shop_id == current_shop.id, StockMovement.product_id == product.id)
        .order_by(StockMovement.created_at.desc())
        .limit(50)
        .all()
    )
    return [
        StockMovementResponse(
            id=m.id,
            product_id=m.product_id,
            product_name=product.name,
            movement_type=m.movement_type,
            delta_quantity=milli_to_qty(m.delta_milli),
            previous_stock=milli_to_qty(m.previous_stock_milli),
            new_stock=milli_to_qty(m.new_stock_milli),
            unit=m.unit,
            reason=m.reason,
            created_at=m.created_at,
        )
        for m in movements
    ]


@router.get("/inventory/low-stock", response_model=List[ProductResponse])
def get_low_stock_products(
    current_shop: Shop = Depends(get_current_shop),
    db: Session = Depends(get_db),
):
    products = (
        db.query(Product)
        .filter(Product.shop_id == current_shop.id, Product.is_active == True)
        .order_by(Product.current_stock_milli.asc())
        .all()
    )
    responses = [to_product_response(p) for p in products]
    return [r for r in responses if r.is_low_stock]
