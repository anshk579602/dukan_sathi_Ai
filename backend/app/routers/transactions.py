from datetime import date, datetime, time
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User, Shop, Transaction, Expense
from app.schemas import (
    TransactionCreateRequest,
    TransactionReverseRequest,
    TransactionResponse,
    ExpenseCreateRequest,
    ExpenseResponse,
    rupees_to_paise,
    paise_to_rupees,
)
from app.security import get_current_user, get_current_shop
from app.services.transaction_service import (
    create_transaction,
    reverse_transaction,
    to_transaction_response,
)

router = APIRouter(tags=["Transactions & Expenses"])


@router.post("/transactions", response_model=TransactionResponse, status_code=status.HTTP_201_CREATED)
def create_new_transaction(
    req: TransactionCreateRequest,
    current_user: User = Depends(get_current_user),
    current_shop: Shop = Depends(get_current_shop),
    db: Session = Depends(get_db),
):
    tx = create_transaction(db, current_shop, current_user.id, req)
    resp = to_transaction_response(tx)
    if tx.transaction_type in ("credit_sale", "repayment") and tx.customer is not None:
        from app.services.whatsapp_receipt_service import trigger_khata_whatsapp_receipt
        resp.whatsapp_receipt = trigger_khata_whatsapp_receipt(
            db=db,
            shop=current_shop,
            customer=tx.customer,
            entry_type=tx.transaction_type,
            amount=resp.amount,
            description=tx.description or "",
            receipt_id=tx.id,
            language=current_user.preferred_language or "hinglish",
            open_desktop_whatsapp=True,
            commit=True,
        )
    return resp


@router.get("/transactions", response_model=List[TransactionResponse])
def list_transactions(
    transaction_type: Optional[str] = Query(default=None),
    customer_id: Optional[str] = Query(default=None),
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    search: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    current_shop: Shop = Depends(get_current_shop),
    db: Session = Depends(get_db),
):
    query = db.query(Transaction).filter(Transaction.shop_id == current_shop.id)
    if transaction_type:
        query = query.filter(Transaction.transaction_type == transaction_type)
    if customer_id:
        query = query.filter(Transaction.customer_id == customer_id)
    if start_date:
        query = query.filter(Transaction.created_at >= datetime.combine(start_date, time.min))
    if end_date:
        query = query.filter(Transaction.created_at <= datetime.combine(end_date, time.max))
    if search and search.strip():
        q = f"%{search.strip()}%"
        query = query.filter(Transaction.description.ilike(q))

    txs = query.order_by(Transaction.created_at.desc()).limit(limit).all()
    return [to_transaction_response(t) for t in txs]


@router.get("/transactions/{transaction_id}", response_model=TransactionResponse)
def get_transaction_detail(
    transaction_id: str,
    current_shop: Shop = Depends(get_current_shop),
    db: Session = Depends(get_db),
):
    tx = (
        db.query(Transaction)
        .filter(Transaction.id == transaction_id, Transaction.shop_id == current_shop.id)
        .first()
    )
    if not tx:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Transaction not found in your shop.",
        )
    return to_transaction_response(tx)


@router.post("/transactions/{transaction_id}/reverse", response_model=TransactionResponse)
def reverse_existing_transaction(
    transaction_id: str,
    req: TransactionReverseRequest,
    current_user: User = Depends(get_current_user),
    current_shop: Shop = Depends(get_current_shop),
    db: Session = Depends(get_db),
):
    reversal_tx = reverse_transaction(db, current_shop, current_user.id, transaction_id, req)
    return to_transaction_response(reversal_tx)


# -------------------------
# Expenses Endpoints
# -------------------------
def _to_expense_response(e: Expense) -> ExpenseResponse:
    return ExpenseResponse(
        id=e.id,
        shop_id=e.shop_id,
        category=e.category,
        title=e.title,
        amount=paise_to_rupees(e.amount_paise),
        amount_paise=e.amount_paise,
        payment_mode=e.payment_mode,
        notes=e.notes,
        source=e.source,
        created_at=e.created_at,
    )


@router.post("/expenses", response_model=ExpenseResponse, status_code=status.HTTP_201_CREATED)
def create_expense(
    req: ExpenseCreateRequest,
    current_user: User = Depends(get_current_user),
    current_shop: Shop = Depends(get_current_shop),
    db: Session = Depends(get_db),
):
    if req.idempotency_key:
        existing = (
            db.query(Expense)
            .filter(Expense.shop_id == current_shop.id, Expense.idempotency_key == req.idempotency_key)
            .first()
        )
        if existing:
            return _to_expense_response(existing)

    expense = Expense(
        shop_id=current_shop.id,
        category=req.category.strip(),
        title=req.title.strip(),
        amount_paise=rupees_to_paise(req.amount),
        payment_mode=req.payment_mode,
        notes=req.notes.strip() if req.notes else None,
        source=req.source,
        idempotency_key=req.idempotency_key,
        created_by_user_id=current_user.id,
    )
    db.add(expense)
    db.commit()
    db.refresh(expense)
    try:
        from app.services.excel_service import sync_shop_to_excel_file
        sync_shop_to_excel_file(db, current_shop)
    except Exception:
        pass
    return _to_expense_response(expense)


@router.delete("/expenses/{expense_id}")
def delete_expense(
    expense_id: str,
    current_shop: Shop = Depends(get_current_shop),
    db: Session = Depends(get_db),
):
    exp = (
        db.query(Expense)
        .filter(Expense.id == expense_id, Expense.shop_id == current_shop.id)
        .first()
    )
    if not exp:
        raise HTTPException(status_code=404, detail="Expense not found in your shop.")
    db.delete(exp)
    db.commit()
    try:
        from app.services.excel_service import sync_shop_to_excel_file
        sync_shop_to_excel_file(db, current_shop)
    except Exception:
        pass
    return {"message": "Expense deleted."}


@router.get("/expenses", response_model=List[ExpenseResponse])
def list_expenses(
    category: Optional[str] = Query(default=None),
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    current_shop: Shop = Depends(get_current_shop),
    db: Session = Depends(get_db),
):
    query = db.query(Expense).filter(Expense.shop_id == current_shop.id)
    if category:
        query = query.filter(Expense.category == category)
    if start_date:
        query = query.filter(Expense.created_at >= datetime.combine(start_date, time.min))
    if end_date:
        query = query.filter(Expense.created_at <= datetime.combine(end_date, time.max))

    items = query.order_by(Expense.created_at.desc()).all()
    return [_to_expense_response(e) for e in items]
