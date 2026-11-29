from typing import Optional, List, Tuple
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models import Product, StockMovement
from app.schemas import (
    ProductCreateRequest,
    ProductUpdateRequest,
    StockAdjustmentRequest,
    ProductResponse,
    StockMovementResponse,
    rupees_to_paise,
    paise_to_rupees,
    qty_to_milli,
    milli_to_qty,
)

# Built-in Hindi/Hinglish/English synonym dictionary for smart matching
COMMON_PRODUCT_SYNONYMS: dict[str, list[str]] = {
    "chini": ["chini", "sugar", "shakkar", "cheeni", "चीनी"],
    "dal": ["dal", "daal", "toor dal", "arhar dal", "moong dal", "masoor dal", "दाल"],
    "pyaj": ["pyaj", "pyaaz", "onion", "kanda", "प्याज"],
    "aloo": ["aloo", "alu", "potato", "batata", "आलू"],
    "milk": ["milk", "doodh", "dudh", "amul milk", "दूध"],
    "atta": ["atta", "aata", "wheat flour", "gehu atta", "आटा"],
    "chawal": ["chawal", "rice", "basmati", "चावल"],
    "tel": ["tel", "oil", "mustard oil", "sunflower oil", "तेल"],
    "namak": ["namak", "salt", "tata salt", "नमक"],
    "chai": ["chai", "tea", "chai patti", "चाय"],
    "biscuit": ["biscuit", "parle g", "britannia", "बिस्किट"],
    "sabun": ["sabun", "soap", "dettol", "lifebuoy", "साबुन"],
}


def compute_product_status(product: Product) -> Tuple[bool, str]:
    if product.current_stock_milli <= 0:
        return True, "out_of_stock"
    if product.current_stock_milli <= product.min_stock_milli:
        return True, "low_stock"
    if product.manual_low_stock_flag:
        return True, "flagged_low"
    return False, "in_stock"


def to_product_response(product: Product) -> ProductResponse:
    is_low, status_label = compute_product_status(product)
    return ProductResponse(
        id=product.id,
        shop_id=product.shop_id,
        name=product.name,
        aliases=product.aliases,
        category=product.category,
        unit=product.unit,
        current_stock=milli_to_qty(product.current_stock_milli),
        current_stock_milli=product.current_stock_milli,
        min_stock_threshold=milli_to_qty(product.min_stock_milli),
        purchase_price=paise_to_rupees(product.purchase_price_paise),
        selling_price=paise_to_rupees(product.selling_price_paise),
        manual_low_stock_flag=product.manual_low_stock_flag,
        is_low_stock=is_low,
        stock_status=status_label,  # type: ignore[arg-type]
        created_at=product.created_at,
        updated_at=product.updated_at,
    )


def convert_to_product_unit_milli(quantity: float, from_unit: Optional[str], product_unit: str) -> int:
    """Validate unit compatibility and convert quantity into product's base milli-units."""
    if not from_unit:
        return qty_to_milli(quantity)

    norm_from = ProductCreateRequest.validate_unit(from_unit)
    norm_target = product_unit.lower()

    if norm_from == norm_target:
        return qty_to_milli(quantity)

    # Compatible weight conversion: kg <-> gram
    if norm_target == "kg" and norm_from == "gram":
        return qty_to_milli(quantity / 1000.0)
    if norm_target == "gram" and norm_from == "kg":
        return qty_to_milli(quantity * 1000.0)

    # Compatible volume conversion: litre <-> ml
    if norm_target == "litre" and norm_from == "ml":
        return qty_to_milli(quantity / 1000.0)
    if norm_target == "ml" and norm_from == "litre":
        return qty_to_milli(quantity * 1000.0)

    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail=f"Incompatible unit '{norm_from}' for product measured in '{norm_target}'. Do not mix incompatible units.",
    )


def find_product_by_name_or_alias(db: Session, shop_id: str, query_name: str) -> Optional[Product]:
    q = query_name.strip().lower()
    if not q:
        return None

    products = db.query(Product).filter(Product.shop_id == shop_id, Product.is_active == True).all()
    # 1. Exact name match
    for p in products:
        if p.name.strip().lower() == q:
            return p

    # 2. Alias match or substring match
    expanded_terms = {q}
    for canonical, syns in COMMON_PRODUCT_SYNONYMS.items():
        if q == canonical or q in syns:
            expanded_terms.update(syns)
            expanded_terms.add(canonical)

    for p in products:
        p_name_lower = p.name.lower()
        p_aliases = [a.strip().lower() for a in (p.aliases or "").split(",") if a.strip()]
        for term in expanded_terms:
            if term == p_name_lower or term in p_aliases or term in p_name_lower.split():
                return p
            if len(term) >= 3 and (term in p_name_lower or p_name_lower in term):
                return p

    return None


def create_product(db: Session, shop_id: str, user_id: str, req: ProductCreateRequest) -> Product:
    existing = (
        db.query(Product)
        .filter(Product.shop_id == shop_id, Product.name.ilike(req.name.strip()), Product.is_active == True)
        .first()
    )
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Product '{req.name}' already exists in your inventory.",
        )

    init_milli = qty_to_milli(req.current_stock)
    min_milli = qty_to_milli(req.min_stock_threshold)

    # Auto-populate helpful Hindi/Hinglish aliases if none provided
    aliases = req.aliases
    if not aliases:
        name_l = req.name.lower()
        for key, syns in COMMON_PRODUCT_SYNONYMS.items():
            if key in name_l or any(s in name_l for s in syns):
                aliases = ",".join(syns)
                break

    product = Product(
        shop_id=shop_id,
        name=req.name.strip(),
        aliases=aliases,
        category=req.category.strip(),
        unit=req.unit,
        current_stock_milli=init_milli,
        min_stock_milli=min_milli,
        purchase_price_paise=rupees_to_paise(req.purchase_price),
        selling_price_paise=rupees_to_paise(req.selling_price),
        manual_low_stock_flag=False,
    )
    db.add(product)
    db.flush()

    if init_milli > 0:
        movement = StockMovement(
            shop_id=shop_id,
            product_id=product.id,
            movement_type="initial_stock",
            delta_milli=init_milli,
            previous_stock_milli=0,
            new_stock_milli=init_milli,
            unit=product.unit,
            reason="Initial opening stock",
            created_by_user_id=user_id,
        )
        db.add(movement)

    db.commit()
    db.refresh(product)
    try:
        from app.models import Shop
        from app.services.excel_service import sync_shop_to_excel_file
        shop_obj = db.query(Shop).filter(Shop.id == shop_id).first()
        if shop_obj:
            sync_shop_to_excel_file(db, shop_obj)
    except Exception:
        pass
    return product


def adjust_product_stock(
    db: Session,
    shop_id: str,
    user_id: str,
    product: Product,
    req: StockAdjustmentRequest,
    commit: bool = True,
) -> Product:
    prev_milli = product.current_stock_milli

    if req.operation == "flag_low_stock":
        product.manual_low_stock_flag = True
        movement = StockMovement(
            shop_id=shop_id,
            product_id=product.id,
            movement_type="low_stock_flag",
            delta_milli=0,
            previous_stock_milli=prev_milli,
            new_stock_milli=prev_milli,
            unit=product.unit,
            reason=req.reason or "Flagged low stock via voice/alert",
            created_by_user_id=user_id,
        )
        db.add(movement)
    elif req.operation == "clear_low_stock":
        product.manual_low_stock_flag = False
    else:
        if req.quantity is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Quantity is required for stock add, subtract, or set operations.",
            )
        qty_milli = convert_to_product_unit_milli(req.quantity, req.unit, product.unit)

        if req.operation == "add":
            new_milli = prev_milli + qty_milli
            delta = qty_milli
            m_type = "restock"
        elif req.operation == "subtract":
            if prev_milli < qty_milli:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Insufficient stock for '{product.name}'. Available: {milli_to_qty(prev_milli)} {product.unit}, requested: {milli_to_qty(qty_milli)} {product.unit}.",
                )
            new_milli = prev_milli - qty_milli
            delta = -qty_milli
            m_type = "adjustment"
        elif req.operation == "set":
            new_milli = qty_milli
            delta = new_milli - prev_milli
            m_type = "adjustment"
        else:
            raise HTTPException(status_code=400, detail="Unsupported stock operation.")

        product.current_stock_milli = new_milli
        if new_milli > product.min_stock_milli:
            product.manual_low_stock_flag = False

        movement = StockMovement(
            shop_id=shop_id,
            product_id=product.id,
            movement_type=m_type,
            delta_milli=delta,
            previous_stock_milli=prev_milli,
            new_stock_milli=new_milli,
            unit=product.unit,
            reason=req.reason or f"Stock {req.operation}",
            created_by_user_id=user_id,
        )
        db.add(movement)

    if commit:
        db.commit()
        db.refresh(product)
        try:
            from app.models import Shop
            from app.services.excel_service import sync_shop_to_excel_file
            shop_obj = db.query(Shop).filter(Shop.id == shop_id).first()
            if shop_obj:
                sync_shop_to_excel_file(db, shop_obj)
        except Exception:
            pass
    else:
        db.flush()
    return product
