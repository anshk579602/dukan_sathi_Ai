from datetime import date, datetime
from typing import Optional, Dict, Any, List
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User, Shop, Customer, Product, NotificationLog
from app.schemas import rupees_to_paise, qty_to_milli
from app.security import get_current_user, get_current_shop
from app.services.reporting_service import (
    get_daily_summary,
    get_sales_report,
    get_udhaar_report,
)
from app.services.excel_service import (
    EXCEL_FILE_PATH,
    sync_shop_to_excel_file,
    open_live_excel_file_on_desktop,
    export_shop_excel_bytes,
    get_excel_workbook_preview_data,
    import_excel_workbook_to_shop,
)
from app.services.tts_and_pdf_service import (
    build_official_receipt_pdf_bytes,
    copy_pdf_document_to_windows_clipboard_and_open_whatsapp,
)

router = APIRouter(tags=["Reports, Analytics & Excel Storage"])


@router.get("/reports/daily", response_model=Dict[str, Any])
def daily_report(
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    current_shop: Shop = Depends(get_current_shop),
    db: Session = Depends(get_db),
):
    # Ensure Excel workbook on disk is always kept in sync
    try:
        sync_shop_to_excel_file(db, current_shop)
    except Exception:
        pass
    return get_daily_summary(db, current_shop.id, start_date=start_date, end_date=end_date)


@router.get("/reports/sales", response_model=Dict[str, Any])
def sales_report(
    days: int = Query(default=7, ge=1, le=90),
    current_shop: Shop = Depends(get_current_shop),
    db: Session = Depends(get_db),
):
    return get_sales_report(db, current_shop.id, days=days)


@router.get("/reports/udhaar", response_model=Dict[str, Any])
def udhaar_report(
    current_shop: Shop = Depends(get_current_shop),
    db: Session = Depends(get_db),
):
    return get_udhaar_report(db, current_shop.id)


@router.get("/reports/excel-status", response_model=Dict[str, Any])
def get_excel_storage_status(
    current_shop: Shop = Depends(get_current_shop),
    db: Session = Depends(get_db),
):
    from pathlib import Path
    file_path, synced_at = sync_shop_to_excel_file(db, current_shop)
    target = Path(file_path)
    exists = target.exists()
    size_kb = round(target.stat().st_size / 1024, 1) if exists else 0.0
    return {
        "auto_sync_enabled": True,
        "file_name": target.name,
        "file_path": file_path,
        "exists": exists,
        "size_kb": size_kb,
        "last_synced_at": synced_at.isoformat(),
        "sheets": [
            "Daily_Summary",
            "Customers_Khata",
            "Transactions_Ledger",
            "Inventory_Stock",
            "Expenses",
            "Voice_Commands_Log",
        ],
    }


@router.get("/reports/excel-preview", response_model=Dict[str, Any])
def get_live_excel_preview(
    current_shop: Shop = Depends(get_current_shop),
    db: Session = Depends(get_db),
):
    """Return full rows and columns of the live Excel file so it can be viewed directly on the website."""
    return get_excel_workbook_preview_data(db, current_shop)


@router.patch("/reports/excel-update-row", response_model=Dict[str, Any])
def update_excel_sheet_row_inline(
    payload: Dict[str, Any],
    current_user: User = Depends(get_current_user),
    current_shop: Shop = Depends(get_current_shop),
    db: Session = Depends(get_db),
):
    """
    Update a row directly from the website's Excel Sheet Editor (Customers_Khata or Inventory_Stock)
    and immediately sync the change to the database and Downloads/dukaansathi_store_data.xlsx!
    """
    sheet = str(payload.get("sheet", "")).strip()
    short_id = str(payload.get("id", "")).strip()
    if not short_id:
        raise HTTPException(status_code=400, detail="Row ID is required.")

    wa_outcome = None
    if sheet == "Customers_Khata":
        customers = db.query(Customer).filter(Customer.shop_id == current_shop.id, Customer.is_active == True).all()
        target = next((c for c in customers if c.id.startswith(short_id)), None)
        if not target:
            raise HTTPException(status_code=404, detail="Customer row not found.")
        prev_balance_paise = target.current_balance_paise
        if "name" in payload and str(payload["name"]).strip():
            target.name = str(payload["name"]).strip()
        if "phone" in payload:
            target.phone = str(payload["phone"]).strip() or None
        if "balance" in payload and payload["balance"] is not None:
            target.current_balance_paise = rupees_to_paise(float(payload["balance"]))
        if "notes" in payload:
            target.notes = str(payload["notes"]).strip() or None
        db.commit()
        db.refresh(target)

        if "balance" in payload and payload["balance"] is not None and target.current_balance_paise != prev_balance_paise:
            from app.services.whatsapp_receipt_service import trigger_khata_whatsapp_receipt
            wa_outcome = trigger_khata_whatsapp_receipt(
                db=db,
                shop=current_shop,
                customer=target,
                entry_type="balance_update",
                amount=float(payload["balance"]),
                description="Khata balance updated",
                receipt_id=target.id,
                language=current_user.preferred_language or "hinglish",
                open_desktop_whatsapp=True,
                commit=True,
            )

    elif sheet == "Inventory_Stock":
        products = db.query(Product).filter(Product.shop_id == current_shop.id, Product.is_active == True).all()
        target_p = next((p for p in products if p.id.startswith(short_id)), None)
        if not target_p:
            raise HTTPException(status_code=404, detail="Product row not found.")
        if "name" in payload and str(payload["name"]).strip():
            target_p.name = str(payload["name"]).strip()
        if "stock" in payload and payload["stock"] is not None:
            target_p.current_stock_milli = qty_to_milli(float(payload["stock"]))
            if target_p.current_stock_milli > target_p.min_stock_milli:
                target_p.manual_low_stock_flag = False
        if "purchase_price" in payload and payload["purchase_price"] is not None:
            target_p.purchase_price_paise = rupees_to_paise(float(payload["purchase_price"]))
        if "selling_price" in payload and payload["selling_price"] is not None:
            target_p.selling_price_paise = rupees_to_paise(float(payload["selling_price"]))
        db.commit()
    else:
        raise HTTPException(status_code=400, detail="Inline editing is supported for Customers_Khata and Inventory_Stock.")

    file_path, synced_at = sync_shop_to_excel_file(db, current_shop)
    return {
        "message": f"Excel row updated & saved in-place to {file_path}",
        "file_path": file_path,
        "synced_at": synced_at.isoformat(),
        "whatsapp_receipt": wa_outcome.model_dump() if wa_outcome else None,
    }


@router.post("/reports/sync-excel", response_model=Dict[str, Any])
def trigger_excel_sync(
    current_shop: Shop = Depends(get_current_shop),
    db: Session = Depends(get_db),
):
    file_path, synced_at = sync_shop_to_excel_file(db, current_shop)
    return {
        "message": f"Updated downloaded Excel file in-place: {file_path}",
        "file_path": file_path,
        "synced_at": synced_at.isoformat(),
    }


@router.post("/reports/open-excel", response_model=Dict[str, Any])
def trigger_open_live_excel(
    current_shop: Shop = Depends(get_current_shop),
    db: Session = Depends(get_db),
):
    return open_live_excel_file_on_desktop(db, current_shop)


@router.post("/reports/open-whatsapp", response_model=Dict[str, Any])
def trigger_open_whatsapp_desktop(
    payload: Dict[str, Any],
    current_shop: Shop = Depends(get_current_shop),
):
    """Open WhatsApp Web / Desktop URL directly via Windows OS shell if browser popup is blocked."""
    import os
    import urllib.parse
    raw_phone = "".join(ch for ch in str(payload.get("phone", "")) if ch.isdigit())[-10:]
    text = str(payload.get("message", "")).strip()
    encoded_text = urllib.parse.quote(text)
    if len(raw_phone) == 10:
        url = f"https://api.whatsapp.com/send?phone=91{raw_phone}&text={encoded_text}"
    else:
        url = f"https://api.whatsapp.com/send?text={encoded_text}"
    try:
        if hasattr(os, "startfile"):
            os.startfile(url)  # type: ignore[attr-defined]
    except Exception:
        pass
    return {"opened": True, "url": url}


@router.post("/reports/receipt-pdf")
def generate_and_download_receipt_pdf(
    payload: Dict[str, Any],
    current_shop: Shop = Depends(get_current_shop),
):
    """
    Generate an official PDF Receipt Document (.pdf), save it to Downloads/,
    optionally copy the PDF Document file to the Windows Clipboard & open WhatsApp chat
    so the user can send the PDF Document directly on WhatsApp!
    """
    import io
    customer_name = str(payload.get("customer_name", "Customer")).strip() or "Customer"
    customer_phone = str(payload.get("customer_phone", "")).strip()
    receipt_type = str(payload.get("receipt_type", "Udhaar Khata Receipt")).strip()
    amount = float(payload.get("amount", 0) or 0)
    total_credit = float(payload.get("total_credit", amount) or 0)
    total_repaid = float(payload.get("total_repaid", 0) or 0)
    current_balance = float(payload.get("current_balance", amount) or 0)
    description = str(payload.get("description", "Digital Khata Statement")).strip()
    receipt_id = str(payload.get("receipt_id", "DS-REC-001")).strip()
    receipt_filename_req = str(payload.get("receipt_filename", "")).strip() or None
    open_whatsapp = bool(payload.get("open_whatsapp", False))
    copy_to_clipboard = bool(payload.get("copy_to_clipboard", False))
    caption = str(payload.get("caption", "")).strip() or (
        f"Namaste {customer_name} ji, {current_shop.name} se aapki official PDF receipt document bhej rahe hain. "
        f"Baki Udhaar Balance: ₹{current_balance:g}."
    )

    pdf_bytes, pdf_path = build_official_receipt_pdf_bytes(
        shop_name=current_shop.name,
        shop_category=current_shop.category,
        shop_phone=current_shop.phone or "",
        customer_name=customer_name,
        customer_phone=customer_phone,
        receipt_type=receipt_type,
        amount=amount,
        total_credit=total_credit,
        total_repaid=total_repaid,
        current_balance=current_balance,
        description=description,
        receipt_id=receipt_id,
        filename_override=receipt_filename_req,
    )
    if not pdf_bytes or not pdf_bytes.startswith(b"%PDF-"):
        raise HTTPException(status_code=500, detail="Failed to generate valid PDF receipt bytes.")

    attach_method = "pdf_downloaded"
    clipboard_copied = False
    whatsapp_url = ""
    if open_whatsapp:
        from app.config import settings
        from app.services.tts_and_pdf_service import prepare_and_attach_pdf_to_whatsapp
        attach_res = prepare_and_attach_pdf_to_whatsapp(
            pdf_path=pdf_path,
            phone=customer_phone,
            caption=caption,
            auto_paste=settings.WHATSAPP_AUTO_PASTE_PDF,
        )
        attach_method = str(attach_res.get("delivery_status") or attach_res.get("attachment_method") or attach_method)
        clipboard_copied = bool(attach_res.get("clipboard_copied", False))
        whatsapp_url = str(attach_res.get("whatsapp_url") or "")
    elif copy_to_clipboard and pdf_path:
        from app.services.tts_and_pdf_service import copy_file_to_windows_clipboard_hdrop
        clipboard_copied = copy_file_to_windows_clipboard_hdrop(pdf_path)
        if clipboard_copied:
            attach_method = "attached_to_clipboard"

    download_name = pdf_path.name if pdf_path else f"DukaanSathi_Receipt_{customer_name}.pdf"
    headers = {
        "Content-Disposition": f'attachment; filename="{download_name}"',
        "X-Saved-PDF-Path": str(pdf_path),
        "X-PDF-Attachment-Method": attach_method,
        "X-PDF-Clipboard-Copied": "true" if clipboard_copied else "false",
    }
    if whatsapp_url:
        headers["X-WhatsApp-Url"] = whatsapp_url
    return StreamingResponse(
        io.BytesIO(pdf_bytes),
        media_type="application/pdf",
        headers=headers,
    )


@router.get("/reports/export-excel")
def download_excel_workbook(
    current_shop: Shop = Depends(get_current_shop),
    db: Session = Depends(get_db),
):
    stream = export_shop_excel_bytes(db, current_shop)
    return StreamingResponse(
        stream,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": 'attachment; filename="dukaansathi_store_data.xlsx"',
        },
    )


@router.post("/reports/import-excel", response_model=Dict[str, Any])
async def import_excel_file(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    current_shop: Shop = Depends(get_current_shop),
    db: Session = Depends(get_db),
):
    if not file.filename or not file.filename.lower().endswith(".xlsx"):
        raise HTTPException(
            status_code=400,
            detail="Please upload a valid Microsoft Excel (.xlsx) workbook.",
        )
    content = await file.read()
    if len(content) > 10 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Excel file exceeds 10 MB limit.")
    result = import_excel_workbook_to_shop(db, current_shop, current_user.id, content)
    return result


@router.get("/notifications", response_model=List[Dict[str, Any]])
def list_notifications(
    current_shop: Shop = Depends(get_current_shop),
    db: Session = Depends(get_db),
):
    notifs = (
        db.query(NotificationLog)
        .filter(NotificationLog.shop_id == current_shop.id)
        .order_by(NotificationLog.created_at.desc())
        .limit(30)
        .all()
    )
    return [
        {
            "id": n.id,
            "notification_type": n.notification_type,
            "title": n.title,
            "message": n.message,
            "channel": n.channel,
            "is_read": n.is_read,
            "created_at": n.created_at,
        }
        for n in notifs
    ]
