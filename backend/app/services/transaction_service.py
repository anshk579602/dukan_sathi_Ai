from typing import Optional, List
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models import (
    Shop,
    Customer,
    Product,
    Transaction,
    TransactionItem,
    Repayment,
    StockMovement,
)
from app.schemas import (
    TransactionCreateRequest,
    TransactionReverseRequest,
    TransactionResponse,
    TransactionItemResponse,
    rupees_to_paise,
    paise_to_rupees,
    milli_to_qty,
)
from app.services.inventory_service import (
    find_product_by_name_or_alias,
    convert_to_product_unit_milli,
)


def to_transaction_response(tx: Transaction, customer_name: Optional[str] = None) -> TransactionResponse:
    c_name = customer_name or (tx.customer.name if tx.customer else None)
    items_resp = [
        TransactionItemResponse(
            id=item.id,
            product_id=item.product_id,
            product_name=item.product_name,
            quantity=milli_to_qty(item.quantity_milli) if item.quantity_milli is not None else None,
            unit=item.unit,
            unit_price=paise_to_rupees(item.unit_price_paise) if item.unit_price_paise is not None else None,
            line_total=paise_to_rupees(item.line_total_paise) if item.line_total_paise is not None else None,
            stock_deducted=item.stock_deducted,
        )
        for item in tx.items
    ]
    return TransactionResponse(
        id=tx.id,
        shop_id=tx.shop_id,
        customer_id=tx.customer_id,
        customer_name=c_name,
        transaction_type=tx.transaction_type,
        amount=paise_to_rupees(tx.amount_paise),
        amount_paise=tx.amount_paise,
        payment_mode=tx.payment_mode,
        payment_status=tx.payment_status,
        description=tx.description,
        source=tx.source,
        is_reversed=tx.is_reversed,
        reversed_by_id=tx.reversed_by_id,
        reverses_transaction_id=tx.reverses_transaction_id,
        customer_balance_after=paise_to_rupees(tx.customer_balance_after_paise)
        if tx.customer_balance_after_paise is not None
        else None,
        items=items_resp,
        created_at=tx.created_at,
    )


def create_transaction(
    db: Session,
    shop: Shop,
    user_id: str,
    req: TransactionCreateRequest,
    commit: bool = True,
) -> Transaction:
    # 1. Check idempotency key to prevent duplicate financial submissions
    if req.idempotency_key:
        existing_tx = (
            db.query(Transaction)
            .filter(
                Transaction.shop_id == shop.id,
                Transaction.idempotency_key == req.idempotency_key,
            )
            .first()
        )
        if existing_tx:
            return existing_tx

    amount_paise = rupees_to_paise(req.amount)
    if amount_paise <= 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Transaction amount must be greater than zero.",
        )

    customer: Optional[Customer] = None
    if req.customer_id:
        customer = (
            db.query(Customer)
            .filter(Customer.id == req.customer_id, Customer.shop_id == shop.id)
            .first()
        )
        if not customer:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Customer not found in this shop.",
            )

    # 2. Validate rules per transaction_type
    if req.transaction_type in ("credit_sale", "repayment") and not customer:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"A valid customer is required for a {req.transaction_type.replace('_', ' ')}.",
        )

    if req.transaction_type == "credit_sale" and customer:
        new_balance = customer.current_balance_paise + amount_paise
        if customer.credit_limit_paise is not None and customer.credit_limit_paise > 0:
            if new_balance > customer.credit_limit_paise:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=(
                        f"Credit sale exceeds {customer.name}'s credit limit of "
                        f"₹{paise_to_rupees(customer.credit_limit_paise):.2f} "
                        f"(Current balance: ₹{paise_to_rupees(customer.current_balance_paise):.2f})."
                    ),
                )

    if req.transaction_type == "repayment" and customer:
        if not shop.allow_overpayment and amount_paise > customer.current_balance_paise:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    f"Repayment of ₹{paise_to_rupees(amount_paise):.2f} exceeds {customer.name}'s "
                    f"outstanding udhaar balance of ₹{paise_to_rupees(customer.current_balance_paise):.2f}."
                ),
            )

    payment_status = "credit_due" if req.transaction_type == "credit_sale" else "completed"
    if req.transaction_type == "credit_sale":
        payment_mode = "khata"
    elif req.transaction_type == "repayment" and req.payment_mode == "khata":
        # Repayment always reduces udhaar via real settlement mode (cash/upi), never khata credit
        payment_mode = "cash"
    else:
        payment_mode = req.payment_mode

    tx = Transaction(
        shop_id=shop.id,
        customer_id=customer.id if customer else None,
        transaction_type=req.transaction_type,
        amount_paise=amount_paise,
        payment_mode=payment_mode,
        payment_status=payment_status,
        description=req.description,
        source=req.source,
        voice_command_id=req.voice_command_id,
        idempotency_key=req.idempotency_key,
        created_by_user_id=user_id,
    )
    db.add(tx)
    db.flush()

    # 3. Update customer balance deterministically
    if req.transaction_type == "credit_sale" and customer:
        customer.current_balance_paise += amount_paise
        customer.total_credit_paise += amount_paise
        tx.customer_balance_after_paise = customer.current_balance_paise

    elif req.transaction_type == "repayment" and customer:
        prev_bal = customer.current_balance_paise
        new_bal = prev_bal - amount_paise
        customer.current_balance_paise = new_bal
        customer.total_repaid_paise += amount_paise
        tx.customer_balance_after_paise = new_bal

        repayment_record = Repayment(
            shop_id=shop.id,
            customer_id=customer.id,
            transaction_id=tx.id,
            amount_paise=amount_paise,
            payment_mode=payment_mode,
            previous_balance_paise=prev_bal,
            new_balance_paise=new_bal,
            notes=req.description,
        )
        db.add(repayment_record)

    # 4. Process items & deduct stock ONLY when product exists and known quantity is provided
    for item_in in req.items:
        product: Optional[Product] = None
        if item_in.product_id:
            product = (
                db.query(Product)
                .filter(Product.id == item_in.product_id, Product.shop_id == shop.id)
                .first()
            )
        if not product and item_in.name:
            product = find_product_by_name_or_alias(db, shop.id, item_in.name)

        qty_milli: Optional[int] = None
        stock_deducted = False
        resolved_unit = item_in.unit

        if item_in.quantity is not None and item_in.quantity > 0:
            if product:
                qty_milli = convert_to_product_unit_milli(item_in.quantity, item_in.unit, product.unit)
                resolved_unit = product.unit

                if req.transaction_type in ("credit_sale", "cash_sale"):
                    if product.current_stock_milli < qty_milli:
                        raise HTTPException(
                            status_code=status.HTTP_400_BAD_REQUEST,
                            detail=(
                                f"Insufficient stock for '{product.name}'. "
                                f"Available: {milli_to_qty(product.current_stock_milli)} {product.unit}, "
                                f"Requested: {milli_to_qty(qty_milli)} {product.unit}."
                            ),
                        )
                    prev_stock = product.current_stock_milli
                    product.current_stock_milli = prev_stock - qty_milli
                    stock_deducted = True
                    db.add(
                        StockMovement(
                            shop_id=shop.id,
                            product_id=product.id,
                            movement_type="sale_deduction",
                            delta_milli=-qty_milli,
                            previous_stock_milli=prev_stock,
                            new_stock_milli=product.current_stock_milli,
                            unit=product.unit,
                            reference_transaction_id=tx.id,
                            reason=f"Sold via {req.transaction_type.replace('_', ' ')}",
                            created_by_user_id=user_id,
                        )
                    )
                elif req.transaction_type == "purchase":
                    prev_stock = product.current_stock_milli
                    product.current_stock_milli = prev_stock + qty_milli
                    stock_deducted = True
                    db.add(
                        StockMovement(
                            shop_id=shop.id,
                            product_id=product.id,
                            movement_type="restock",
                            delta_milli=qty_milli,
                            previous_stock_milli=prev_stock,
                            new_stock_milli=product.current_stock_milli,
                            unit=product.unit,
                            reference_transaction_id=tx.id,
                            reason="Purchase stock addition",
                            created_by_user_id=user_id,
                        )
                    )
            else:
                from app.schemas import qty_to_milli
                qty_milli = qty_to_milli(item_in.quantity)

        unit_price_paise = rupees_to_paise(item_in.unit_price) if item_in.unit_price is not None else None
        line_total_paise = None
        if unit_price_paise is not None and item_in.quantity is not None:
            line_total_paise = rupees_to_paise(item_in.unit_price * item_in.quantity)  # type: ignore[operator]

        tx_item = TransactionItem(
            shop_id=shop.id,
            transaction_id=tx.id,
            product_id=product.id if product else None,
            product_name=product.name if product else item_in.name.strip(),
            quantity_milli=qty_milli,
            unit=resolved_unit,
            unit_price_paise=unit_price_paise,
            line_total_paise=line_total_paise,
            stock_deducted=stock_deducted,
        )
        db.add(tx_item)

    if commit:
        db.commit()
        db.refresh(tx)
        try:
            from app.services.excel_service import sync_shop_to_excel_file
            sync_shop_to_excel_file(db, shop)
        except Exception:
            pass
    else:
        db.flush()

    return tx


def reverse_transaction(
    db: Session,
    shop: Shop,
    user_id: str,
    transaction_id: str,
    req: TransactionReverseRequest,
) -> Transaction:
    """Create an immutable reversal record without overwriting historical transactions."""
    original = (
        db.query(Transaction)
        .filter(Transaction.id == transaction_id, Transaction.shop_id == shop.id)
        .first()
    )
    if not original:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Transaction not found.",
        )
    if original.is_reversed or original.transaction_type == "reversal":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This transaction has already been reversed or is a reversal entry.",
        )

    customer: Optional[Customer] = None
    if original.customer_id:
        customer = (
            db.query(Customer)
            .filter(Customer.id == original.customer_id, Customer.shop_id == shop.id)
            .first()
        )

    # Restore customer balance
    new_balance_after: Optional[int] = None
    if original.transaction_type == "credit_sale" and customer:
        customer.current_balance_paise = max(0, customer.current_balance_paise - original.amount_paise)
        customer.total_credit_paise = max(0, customer.total_credit_paise - original.amount_paise)
        new_balance_after = customer.current_balance_paise
    elif original.transaction_type == "repayment" and customer:
        customer.current_balance_paise += original.amount_paise
        customer.total_repaid_paise = max(0, customer.total_repaid_paise - original.amount_paise)
        new_balance_after = customer.current_balance_paise
        rep = db.query(Repayment).filter(Repayment.transaction_id == original.id).first()
        if rep:
            rep.is_reversed = True

    # Create reversal transaction record
    reversal_tx = Transaction(
        shop_id=shop.id,
        customer_id=original.customer_id,
        transaction_type="reversal",
        amount_paise=original.amount_paise,
        payment_mode=original.payment_mode,
        payment_status="completed",
        description=f"Reversal of {original.transaction_type} ({original.id[:8]}): {req.reason}",
        source="manual",
        idempotency_key=req.idempotency_key,
        reverses_transaction_id=original.id,
        customer_balance_after_paise=new_balance_after,
        created_by_user_id=user_id,
    )
    db.add(reversal_tx)
    db.flush()

    original.is_reversed = True
    original.reversed_by_id = reversal_tx.id
    original.payment_status = "reversed"

    # Restore deducted stock if any
    for item in original.items:
        if item.stock_deducted and item.product_id and item.quantity_milli:
            product = (
                db.query(Product)
                .filter(Product.id == item.product_id, Product.shop_id == shop.id)
                .first()
            )
            if product:
                prev_stock = product.current_stock_milli
                if original.transaction_type in ("credit_sale", "cash_sale"):
                    product.current_stock_milli = prev_stock + item.quantity_milli
                    delta = item.quantity_milli
                else:
                    product.current_stock_milli = max(0, prev_stock - item.quantity_milli)
                    delta = -item.quantity_milli

                db.add(
                    StockMovement(
                        shop_id=shop.id,
                        product_id=product.id,
                        movement_type="reversal_restore",
                        delta_milli=delta,
                        previous_stock_milli=prev_stock,
                        new_stock_milli=product.current_stock_milli,
                        unit=product.unit,
                        reference_transaction_id=reversal_tx.id,
                        reason=f"Restored stock from reversed transaction {original.id[:8]}",
                        created_by_user_id=user_id,
                    )
                )

    db.commit()
    db.refresh(reversal_tx)
    try:
        from app.services.excel_service import sync_shop_to_excel_file
        sync_shop_to_excel_file(db, shop)
    except Exception:
        pass
    return reversal_tx
