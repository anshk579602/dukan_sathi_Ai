from typing import List, Optional, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User, Shop, Customer, Transaction
from app.schemas import (
    CustomerCreateRequest,
    CustomerUpdateRequest,
    CustomerResponse,
    rupees_to_paise,
    paise_to_rupees,
)
from app.security import get_current_user, get_current_shop
from app.services.transaction_service import to_transaction_response

router = APIRouter(prefix="/customers", tags=["Customers & Udhaar Khata"])


def _to_customer_response(c: Customer) -> CustomerResponse:
    return CustomerResponse(
        id=c.id,
        shop_id=c.shop_id,
        name=c.name,
        phone=c.phone,
        address=c.address,
        notes=c.notes,
        current_balance=paise_to_rupees(c.current_balance_paise),
        current_balance_paise=c.current_balance_paise,
        credit_limit=paise_to_rupees(c.credit_limit_paise) if c.credit_limit_paise is not None else None,
        total_credit=paise_to_rupees(c.total_credit_paise),
        total_repaid=paise_to_rupees(c.total_repaid_paise),
        is_active=c.is_active,
        created_at=c.created_at,
        updated_at=c.updated_at,
    )


@router.post("", response_model=CustomerResponse, status_code=status.HTTP_201_CREATED)
def create_customer(
    req: CustomerCreateRequest,
    current_user: User = Depends(get_current_user),
    current_shop: Shop = Depends(get_current_shop),
    db: Session = Depends(get_db),
):
    clean_name = req.name.strip()
    clean_phone = req.phone.strip() if req.phone and req.phone.strip() else None

    if clean_phone:
        dup_phone = (
            db.query(Customer)
            .filter(Customer.shop_id == current_shop.id, Customer.phone == clean_phone, Customer.is_active == True)
            .first()
        )
        if dup_phone:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"A customer with phone number {clean_phone} ({dup_phone.name}) already exists in this shop.",
            )

    opening_paise = rupees_to_paise(req.opening_balance) if req.opening_balance > 0 else 0
    credit_limit_paise = rupees_to_paise(req.credit_limit) if req.credit_limit is not None else None

    customer = Customer(
        shop_id=current_shop.id,
        name=clean_name,
        phone=clean_phone,
        address=req.address.strip() if req.address else None,
        notes=req.notes.strip() if req.notes else None,
        current_balance_paise=opening_paise,
        total_credit_paise=opening_paise,
        total_repaid_paise=0,
        credit_limit_paise=credit_limit_paise,
    )
    db.add(customer)
    db.flush()

    if opening_paise > 0:
        opening_tx = Transaction(
            shop_id=current_shop.id,
            customer_id=customer.id,
            transaction_type="credit_sale",
            amount_paise=opening_paise,
            payment_mode="khata",
            payment_status="credit_due",
            description="Opening udhaar balance",
            source="manual",
            customer_balance_after_paise=opening_paise,
            created_by_user_id=current_user.id,
        )
        db.add(opening_tx)

    db.commit()
    db.refresh(customer)
    try:
        from app.services.excel_service import sync_shop_to_excel_file
        sync_shop_to_excel_file(db, current_shop)
    except Exception:
        pass

    resp = _to_customer_response(customer)
    if opening_paise > 0:
        from app.services.whatsapp_receipt_service import trigger_khata_whatsapp_receipt
        resp.whatsapp_receipt = trigger_khata_whatsapp_receipt(
            db=db,
            shop=current_shop,
            customer=customer,
            entry_type="credit_sale",
            amount=paise_to_rupees(opening_paise),
            description="Opening udhaar balance",
            receipt_id=customer.id,
            language=current_user.preferred_language or "hinglish",
            open_desktop_whatsapp=True,
            commit=True,
        )
    return resp


@router.get("", response_model=List[CustomerResponse])
def list_customers(
    search: Optional[str] = Query(default=None),
    only_with_balance: bool = Query(default=False),
    current_shop: Shop = Depends(get_current_shop),
    db: Session = Depends(get_db),
):
    query = db.query(Customer).filter(Customer.shop_id == current_shop.id, Customer.is_active == True)
    if search and search.strip():
        q = f"%{search.strip()}%"
        query = query.filter((Customer.name.ilike(q)) | (Customer.phone.ilike(q)))
    if only_with_balance:
        query = query.filter(Customer.current_balance_paise > 0)

    customers = query.order_by(Customer.current_balance_paise.desc(), Customer.name.asc()).all()
    return [_to_customer_response(c) for c in customers]


@router.get("/{customer_id}", response_model=CustomerResponse)
def get_customer(
    customer_id: str,
    current_shop: Shop = Depends(get_current_shop),
    db: Session = Depends(get_db),
):
    customer = (
        db.query(Customer)
        .filter(Customer.id == customer_id, Customer.shop_id == current_shop.id)
        .first()
    )
    if not customer:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Customer not found in your shop.",
        )
    return _to_customer_response(customer)


@router.patch("/{customer_id}", response_model=CustomerResponse)
def update_customer(
    customer_id: str,
    req: CustomerUpdateRequest,
    current_shop: Shop = Depends(get_current_shop),
    db: Session = Depends(get_db),
):
    customer = (
        db.query(Customer)
        .filter(Customer.id == customer_id, Customer.shop_id == current_shop.id)
        .first()
    )
    if not customer:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Customer not found in your shop.",
        )

    if req.name is not None:
        customer.name = req.name.strip()
    if req.phone is not None:
        customer.phone = req.phone.strip() or None
    if req.address is not None:
        customer.address = req.address.strip() or None
    if req.notes is not None:
        customer.notes = req.notes.strip() or None
    if req.credit_limit is not None:
        customer.credit_limit_paise = rupees_to_paise(req.credit_limit)
    if req.is_active is not None:
        customer.is_active = req.is_active

    db.commit()
    db.refresh(customer)
    try:
        from app.services.excel_service import sync_shop_to_excel_file
        sync_shop_to_excel_file(db, current_shop)
    except Exception:
        pass
    return _to_customer_response(customer)


@router.delete("/{customer_id}")
def delete_customer(
    customer_id: str,
    current_shop: Shop = Depends(get_current_shop),
    db: Session = Depends(get_db),
):
    customer = (
        db.query(Customer)
        .filter(Customer.id == customer_id, Customer.shop_id == current_shop.id)
        .first()
    )
    if not customer:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Customer not found in your shop.",
        )
    customer.is_active = False
    db.commit()
    try:
        from app.services.excel_service import sync_shop_to_excel_file
        sync_shop_to_excel_file(db, current_shop)
    except Exception:
        pass
    return {"message": f"Customer '{customer.name}' removed from active khata."}


@router.get("/{customer_id}/ledger", response_model=Dict[str, Any])
def get_customer_ledger(
    customer_id: str,
    current_shop: Shop = Depends(get_current_shop),
    db: Session = Depends(get_db),
):
    customer = (
        db.query(Customer)
        .filter(Customer.id == customer_id, Customer.shop_id == current_shop.id)
        .first()
    )
    if not customer:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Customer not found in your shop.",
        )

    txs = (
        db.query(Transaction)
        .filter(Transaction.shop_id == current_shop.id, Transaction.customer_id == customer.id)
        .order_by(Transaction.created_at.desc())
        .all()
    )

    return {
        "customer": _to_customer_response(customer),
        "transactions": [to_transaction_response(t, customer_name=customer.name) for t in txs],
    }
