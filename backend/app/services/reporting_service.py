from datetime import date, datetime, time, timedelta, timezone
from typing import Optional, Dict, Any, List
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import Customer, Product, Transaction, Expense, VoiceCommandLog
from app.schemas import paise_to_rupees, milli_to_qty
from app.services.inventory_service import to_product_response
from app.services.transaction_service import to_transaction_response


def _date_bounds_utc(target_date: date) -> tuple[datetime, datetime]:
    # Support full local day range with generous timezone buffer or exact date matching
    start_dt = datetime.combine(target_date, time.min, tzinfo=timezone.utc) - timedelta(hours=6)
    end_dt = datetime.combine(target_date, time.max, tzinfo=timezone.utc) + timedelta(hours=6)
    return start_dt, end_dt


def get_daily_summary(
    db: Session,
    shop_id: str,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
) -> Dict[str, Any]:
    """
    Calculate daily financial and operational metrics.
    Accounting Rules:
    - Total Sales = Cash Sales + Credit Sales (non-reversed)
    - Cash Sales = immediate cash/UPI revenue from cash_sale transactions
    - Credit Sales = goods sold on udhaar (NOT treated as cash received)
    - Payments Collected = repayments received against udhaar
    - Expenses = shop operational expenses
    - Net Cash Movement = (Cash Sales + Payments Collected) - (Expenses + Cash Purchases)
    - Total Outstanding Udhaar = sum of all active customer balances in the shop
    """
    today = date.today()
    s_date = start_date or today
    e_date = end_date or s_date

    # Include full UTC/IST day range (-12h to +12h buffer around local dates) so timezone differences never hide today's records
    start_dt = datetime.combine(s_date, time.min) - timedelta(hours=12)
    end_dt = datetime.combine(e_date, time.max) + timedelta(hours=12)

    txs = (
        db.query(Transaction)
        .filter(
            Transaction.shop_id == shop_id,
            Transaction.is_reversed == False,
            Transaction.transaction_type != "reversal",
            Transaction.created_at >= start_dt,
            Transaction.created_at <= end_dt,
        )
        .order_by(Transaction.created_at.desc())
        .all()
    )

    expenses = (
        db.query(Expense)
        .filter(
            Expense.shop_id == shop_id,
            Expense.created_at >= start_dt,
            Expense.created_at <= end_dt,
        )
        .order_by(Expense.created_at.desc())
        .all()
    )

    cash_sales_paise = sum(t.amount_paise for t in txs if t.transaction_type == "cash_sale")
    credit_sales_paise = sum(t.amount_paise for t in txs if t.transaction_type == "credit_sale")
    total_sales_paise = cash_sales_paise + credit_sales_paise
    payments_collected_paise = sum(t.amount_paise for t in txs if t.transaction_type == "repayment")
    purchases_paise = sum(t.amount_paise for t in txs if t.transaction_type == "purchase")
    expenses_paise = sum(e.amount_paise for e in expenses)

    # Cash inflow = Cash Sales + Udhaar Repayments Collected
    # Cash outflow = Operational Expenses + Stock Purchases
    net_cash_movement_paise = (cash_sales_paise + payments_collected_paise) - (expenses_paise + purchases_paise)

    customers = (
        db.query(Customer)
        .filter(Customer.shop_id == shop_id, Customer.is_active == True)
        .order_by(Customer.current_balance_paise.desc())
        .all()
    )
    total_outstanding_udhaar_paise = sum(c.current_balance_paise for c in customers)

    products = (
        db.query(Product)
        .filter(Product.shop_id == shop_id, Product.is_active == True)
        .order_by(Product.name.asc())
        .all()
    )
    product_responses = [to_product_response(p) for p in products]
    low_stock_products = [p for p in product_responses if p.is_low_stock]

    recent_txs = (
        db.query(Transaction)
        .filter(Transaction.shop_id == shop_id)
        .order_by(Transaction.created_at.desc())
        .limit(12)
        .all()
    )

    recent_voice_logs = (
        db.query(VoiceCommandLog)
        .filter(VoiceCommandLog.shop_id == shop_id)
        .order_by(VoiceCommandLog.created_at.desc())
        .limit(5)
        .all()
    )

    return {
        "date_range": {
            "start_date": s_date.isoformat(),
            "end_date": e_date.isoformat(),
        },
        "metrics": {
            "total_sales": paise_to_rupees(total_sales_paise),
            "cash_sales": paise_to_rupees(cash_sales_paise),
            "credit_sales": paise_to_rupees(credit_sales_paise),
            "payments_collected": paise_to_rupees(payments_collected_paise),
            "expenses": paise_to_rupees(expenses_paise),
            "purchases": paise_to_rupees(purchases_paise),
            "net_cash_movement": paise_to_rupees(net_cash_movement_paise),
            "total_outstanding_udhaar": paise_to_rupees(total_outstanding_udhaar_paise),
            "low_stock_count": len(low_stock_products),
            "total_customers": len(customers),
            "customers_with_udhaar": sum(1 for c in customers if c.current_balance_paise > 0),
            "total_products": len(products),
            "transaction_count": len(txs),
        },
        "accounting_rules": {
            "total_sales": "Cash Sales + Credit Sales (excludes repayments)",
            "cash_inflow": "Cash Sales + Udhaar Repayments Collected (credit sales are not cash received)",
            "net_cash_movement": "(Cash Sales + Payments Collected) - (Expenses + Purchases)",
        },
        "low_stock_items": low_stock_products,
        "recent_transactions": [to_transaction_response(t) for t in recent_txs],
        "top_udhaar_customers": [
            {
                "id": c.id,
                "name": c.name,
                "phone": c.phone,
                "current_balance": paise_to_rupees(c.current_balance_paise),
                "credit_limit": paise_to_rupees(c.credit_limit_paise) if c.credit_limit_paise else None,
            }
            for c in customers[:8]
        ],
        "recent_voice_commands": [
            {
                "id": v.id,
                "raw_transcript": v.raw_transcript,
                "status": v.status,
                "created_at": v.created_at,
            }
            for v in recent_voice_logs
        ],
    }


def get_sales_report(db: Session, shop_id: str, days: int = 7) -> Dict[str, Any]:
    today = date.today()
    start_date = today - timedelta(days=max(1, days - 1))
    start_dt = datetime.combine(start_date, time.min)

    txs = (
        db.query(Transaction)
        .filter(
            Transaction.shop_id == shop_id,
            Transaction.is_reversed == False,
            Transaction.transaction_type != "reversal",
            Transaction.created_at >= start_dt,
        )
        .order_by(Transaction.created_at.asc())
        .all()
    )

    expenses = (
        db.query(Expense)
        .filter(Expense.shop_id == shop_id, Expense.created_at >= start_dt)
        .all()
    )

    daily_buckets: Dict[str, Dict[str, int]] = {}
    for i in range(days):
        d_str = (start_date + timedelta(days=i)).isoformat()
        daily_buckets[d_str] = {
            "cash_sales_paise": 0,
            "credit_sales_paise": 0,
            "repayments_paise": 0,
            "expenses_paise": 0,
        }

    for t in txs:
        d_str = t.created_at.date().isoformat()
        if d_str not in daily_buckets:
            daily_buckets[d_str] = {
                "cash_sales_paise": 0,
                "credit_sales_paise": 0,
                "repayments_paise": 0,
                "expenses_paise": 0,
            }
        if t.transaction_type == "cash_sale":
            daily_buckets[d_str]["cash_sales_paise"] += t.amount_paise
        elif t.transaction_type == "credit_sale":
            daily_buckets[d_str]["credit_sales_paise"] += t.amount_paise
        elif t.transaction_type == "repayment":
            daily_buckets[d_str]["repayments_paise"] += t.amount_paise

    for e in expenses:
        d_str = e.created_at.date().isoformat()
        if d_str in daily_buckets:
            daily_buckets[d_str]["expenses_paise"] += e.amount_paise

    series = []
    for d_str, b in sorted(daily_buckets.items()):
        total_s = b["cash_sales_paise"] + b["credit_sales_paise"]
        net_cash = (b["cash_sales_paise"] + b["repayments_paise"]) - b["expenses_paise"]
        series.append(
            {
                "date": d_str,
                "total_sales": paise_to_rupees(total_s),
                "cash_sales": paise_to_rupees(b["cash_sales_paise"]),
                "credit_sales": paise_to_rupees(b["credit_sales_paise"]),
                "payments_collected": paise_to_rupees(b["repayments_paise"]),
                "expenses": paise_to_rupees(b["expenses_paise"]),
                "net_cash": paise_to_rupees(net_cash),
            }
        )

    return {
        "days": days,
        "series": series,
        "totals": {
            "total_sales": round(sum(x["total_sales"] for x in series), 2),
            "cash_sales": round(sum(x["cash_sales"] for x in series), 2),
            "credit_sales": round(sum(x["credit_sales"] for x in series), 2),
            "payments_collected": round(sum(x["payments_collected"] for x in series), 2),
            "expenses": round(sum(x["expenses"] for x in series), 2),
        },
    }


def get_udhaar_report(db: Session, shop_id: str) -> Dict[str, Any]:
    customers = (
        db.query(Customer)
        .filter(Customer.shop_id == shop_id, Customer.is_active == True)
        .order_by(Customer.current_balance_paise.desc())
        .all()
    )
    total_outstanding_paise = sum(c.current_balance_paise for c in customers)
    total_credit_extended_paise = sum(c.total_credit_paise for c in customers)
    total_repaid_paise = sum(c.total_repaid_paise for c in customers)

    recovery_rate = 0.0
    if total_credit_extended_paise > 0:
        recovery_rate = round((total_repaid_paise / total_credit_extended_paise) * 100.0, 1)

    return {
        "total_outstanding_udhaar": paise_to_rupees(total_outstanding_paise),
        "total_credit_extended": paise_to_rupees(total_credit_extended_paise),
        "total_repaid": paise_to_rupees(total_repaid_paise),
        "recovery_rate_percent": recovery_rate,
        "customers_with_balance_count": sum(1 for c in customers if c.current_balance_paise > 0),
        "customers": [
            {
                "id": c.id,
                "name": c.name,
                "phone": c.phone,
                "current_balance": paise_to_rupees(c.current_balance_paise),
                "total_credit": paise_to_rupees(c.total_credit_paise),
                "total_repaid": paise_to_rupees(c.total_repaid_paise),
                "credit_limit": paise_to_rupees(c.credit_limit_paise) if c.credit_limit_paise else None,
                "updated_at": c.updated_at,
            }
            for c in customers
        ],
    }
