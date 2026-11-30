"""
Unified WhatsApp Receipt Automation & Missing-Number Alert Service.

Triggered automatically whenever a customer's khata is updated (udhaar added,
repayment recorded, opening balance set, balance updated, or phone captured).
"""

from __future__ import annotations

import urllib.parse
from typing import Optional
import httpx
from sqlalchemy.orm import Session

from app.config import settings
from app.models import Shop, Customer, NotificationLog
from app.schemas import WhatsAppReceiptOutcome, paise_to_rupees
from app.services.number_parser import format_exact_number, normalize_indian_mobile
from app.services.tts_and_pdf_service import (
    build_official_receipt_pdf_bytes,
    copy_file_to_windows_clipboard_hdrop,
    prepare_and_attach_pdf_to_whatsapp,
)


def _send_via_whatsapp_cloud_api(
    clean_phone: str,
    pdf_bytes: bytes,
    receipt_filename: str,
    caption: str,
) -> bool:
    """
    Optional Tier-1 direct WhatsApp Cloud API delivery:
    Uploads the generated PDF to Meta Graph API /media and sends a WhatsApp document message
    when WHATSAPP_CLOUD_ACCESS_TOKEN and WHATSAPP_PHONE_NUMBER_ID are configured in .env.
    """
    token = (settings.WHATSAPP_CLOUD_ACCESS_TOKEN or "").strip()
    phone_number_id = (settings.WHATSAPP_PHONE_NUMBER_ID or "").strip()
    if not token or not phone_number_id or settings.ENVIRONMENT == "test":
        return False

    try:
        headers = {"Authorization": f"Bearer {token}"}
        media_url = f"https://graph.facebook.com/v19.0/{phone_number_id}/media"
        with httpx.Client(timeout=15.0) as client:
            upload_resp = client.post(
                media_url,
                headers=headers,
                data={"messaging_product": "whatsapp", "type": "application/pdf"},
                files={"file": (receipt_filename, pdf_bytes, "application/pdf")},
            )
            if upload_resp.status_code not in (200, 201):
                return False
            media_id = upload_resp.json().get("id")
            if not media_id:
                return False

            msg_url = f"https://graph.facebook.com/v19.0/{phone_number_id}/messages"
            send_resp = client.post(
                msg_url,
                headers={**headers, "Content-Type": "application/json"},
                json={
                    "messaging_product": "whatsapp",
                    "to": f"91{clean_phone}",
                    "type": "document",
                    "document": {
                        "id": media_id,
                        "filename": receipt_filename,
                        "caption": caption,
                    },
                },
            )
            return send_resp.status_code in (200, 201)
    except Exception:
        return False


def build_localized_missing_phone_alert(customer_name: str, language: str = "hinglish") -> tuple[str, str]:
    """Return (title, message) in the vendor's language when customer phone is missing."""
    lang = (language or "hinglish").lower()
    if lang == "hindi":
        return (
            f"मोबाइल नंबर सेव नहीं है — {customer_name}",
            f"{customer_name} का मोबाइल नंबर सेव नहीं है, इसलिए व्हाट्सएप मैसेज और रसीद नहीं भेजी जा सकी। कृपया उनका नंबर सेव करें।",
        )
    if lang == "english":
        return (
            f"Mobile Number Not Saved — {customer_name}",
            f"{customer_name}'s phone number is not saved, so the WhatsApp message and receipt could not be sent. Please add their number.",
        )
    return (
        f"Mobile Number Saved Nahi Hai — {customer_name}",
        f"{customer_name} ka mobile number save nahi hai, isliye WhatsApp par message aur receipt nahi bheji ja saki. Kripya unka number add karein.",
    )


def build_localized_whatsapp_receipt_caption(
    shop_name: str,
    customer_name: str,
    entry_type: str,
    amount: float,
    current_balance: float,
    description: str = "",
    language: str = "hinglish",
) -> str:
    """Build a crisp WhatsApp receipt message in the vendor's language with exact amounts."""
    amt_str = format_exact_number(amount)
    bal_str = format_exact_number(current_balance)
    lang = (language or "hinglish").lower()
    is_repayment = entry_type == "repayment"

    if lang == "hindi":
        action_line = (
            f"₹{amt_str} जमा (वापसी) दर्ज की गई है।"
            if is_repayment
            else f"₹{amt_str} उधार खाते में जोड़ा गया है।"
        )
        desc_line = f"\nविवरण: {description}" if description else ""
        return (
            f"नमस्ते {customer_name} जी,\n"
            f"*{shop_name}* से आपकी डिजिटल खाता रसीद भेजी जा रही है।\n"
            f"{action_line}{desc_line}\n"
            f"कुल बाकी उधार बैलेंस: *₹{bal_str}*\n"
            f"धन्यवाद!"
        )

    if lang == "english":
        action_line = (
            f"Repayment of ₹{amt_str} has been recorded."
            if is_repayment
            else f"Credit entry (udhaar) of ₹{amt_str} has been added to your account."
        )
        desc_line = f"\nDetails: {description}" if description else ""
        return (
            f"Hello {customer_name},\n"
            f"Here is your official Digital Khata Receipt from *{shop_name}*.\n"
            f"{action_line}{desc_line}\n"
            f"Updated Outstanding Balance: *₹{bal_str}*\n"
            f"Thank you!"
        )

    # Default: Hinglish
    action_line = (
        f"₹{amt_str} jama (wapas) darj kar liya gaya hai."
        if is_repayment
        else f"₹{amt_str} udhaar aapke khaate mein jod diya gaya hai."
    )
    desc_line = f"\nDetails: {description}" if description else ""
    return (
        f"Namaste {customer_name} ji,\n"
        f"*{shop_name}* se aapki official Digital Khata Receipt bhej rahe hain.\n"
        f"{action_line}{desc_line}\n"
        f"Kul Baki Udhaar Balance: *₹{bal_str}*\n"
        f"Dhanyawad!"
    )


def trigger_khata_whatsapp_receipt(
    db: Session,
    shop: Shop,
    customer: Customer,
    entry_type: str,
    amount: float,
    description: str = "",
    receipt_id: Optional[str] = None,
    language: str = "hinglish",
    open_desktop_whatsapp: bool = True,
    commit: bool = False,
) -> WhatsAppReceiptOutcome:
    """
    Automatically generate PDF receipt & trigger WhatsApp message whenever a customer's khata changes.
    If the customer has no valid 10-digit phone number, never fails or crashes — returns a clear
    `missing_phone` outcome with a localized alert message for the top-of-screen banner.
    """
    clean_phone = normalize_indian_mobile(customer.phone or "")
    current_balance = paise_to_rupees(customer.current_balance_paise)
    total_credit = paise_to_rupees(customer.total_credit_paise)
    total_repaid = paise_to_rupees(customer.total_repaid_paise)
    effective_receipt_id = receipt_id or customer.id
    safe_cust = "".join(c if c.isalnum() else "_" for c in customer.name).strip("_") or "Customer"
    short_id = "".join(c for c in effective_receipt_id if c.isalnum())[:8] or "REC"
    receipt_filename = f"DukaanSathi_Receipt_{safe_cust}_{short_id}.pdf"

    if len(clean_phone) != 10:
        alert_title, alert_message = build_localized_missing_phone_alert(customer.name, language)
        return WhatsAppReceiptOutcome(
            status="missing_phone",
            customer_id=customer.id,
            customer_name=customer.name,
            customer_phone=None,
            receipt_filename=receipt_filename,
            pdf_generated=False,
            pdf_size_bytes=0,
            clipboard_copied=False,
            pdf_attached=False,
            delivery_status="missing_phone",
            attachment_method="missing_phone",
            amount=amount,
            total_credit=total_credit,
            total_repaid=total_repaid,
            current_balance=current_balance,
            description=description,
            receipt_id=effective_receipt_id,
            language=language,
            alert_title=alert_title,
            alert_message=alert_message,
        )

    caption = build_localized_whatsapp_receipt_caption(
        shop_name=shop.name,
        customer_name=customer.name,
        entry_type=entry_type,
        amount=amount,
        current_balance=current_balance,
        description=description,
        language=language,
    )

    receipt_type_label = (
        "Udhaar Repayment Receipt"
        if entry_type == "repayment"
        else "Khata Balance Update Receipt"
        if entry_type == "balance_update"
        else "Udhaar Khata Receipt"
    )

    pdf_saved_path = ""
    whatsapp_url = f"https://web.whatsapp.com/send?phone=91{clean_phone}&text={urllib.parse.quote(caption)}"
    pdf_bytes = b""
    pdf_path = None
    pdf_generated = False
    pdf_size_bytes = 0
    clipboard_copied = False
    pdf_attached = False
    delivery_status = "share_ready"
    attachment_method: Optional[str] = "share_ready"

    # Step 1: Always generate a valid, non-empty PDF receipt first (independent of OS/WhatsApp steps)
    try:
        pdf_bytes, pdf_path = build_official_receipt_pdf_bytes(
            shop_name=shop.name,
            shop_category=shop.category,
            shop_phone=shop.phone or "",
            customer_name=customer.name,
            customer_phone=clean_phone,
            receipt_type=receipt_type_label,
            amount=amount,
            total_credit=total_credit,
            total_repaid=total_repaid,
            current_balance=current_balance,
            description=description or f"Digital Khata Receipt for {customer.name}",
            receipt_id=effective_receipt_id,
            filename_override=receipt_filename,
        )
        pdf_generated = bool(pdf_bytes and pdf_bytes.startswith(b"%PDF-") and len(pdf_bytes) > 100)
        pdf_size_bytes = len(pdf_bytes)
        if pdf_path:
            pdf_saved_path = str(pdf_path)
            receipt_filename = pdf_path.name
        delivery_status = "pdf_downloaded" if (pdf_generated and pdf_path and pdf_path.exists()) else "share_ready"
        attachment_method = delivery_status
    except Exception:
        pdf_generated = False
        delivery_status = "pdf_error"
        attachment_method = "pdf_error"

    # Step 2: Deliver/attach PDF via Cloud API or Windows CF_HDROP clipboard + WhatsApp launch
    # Isolated in its own try/except so clipboard or OS errors NEVER crash or lose the generated PDF!
    if pdf_generated and pdf_path is not None:
        try:
            if _send_via_whatsapp_cloud_api(clean_phone, pdf_bytes, receipt_filename, caption):
                pdf_attached = True
                delivery_status = "whatsapp_cloud_api"
                attachment_method = "whatsapp_cloud_api"
            elif open_desktop_whatsapp:
                attach_res = prepare_and_attach_pdf_to_whatsapp(
                    pdf_path=pdf_path,
                    phone=clean_phone,
                    caption=caption,
                    auto_paste=settings.WHATSAPP_AUTO_PASTE_PDF,
                )
                whatsapp_url = str(attach_res.get("whatsapp_url") or whatsapp_url)
                clipboard_copied = bool(attach_res.get("clipboard_copied", False))
                pdf_attached = bool(attach_res.get("pdf_attached", False))
                delivery_status = str(attach_res.get("delivery_status") or ("attached_to_clipboard" if clipboard_copied else "pdf_downloaded"))
                attachment_method = delivery_status
            else:
                # Even when desktop WhatsApp launch isn't requested (e.g. draft), prepare CF_HDROP clipboard attachment
                clipboard_copied = copy_file_to_windows_clipboard_hdrop(pdf_path)
                pdf_attached = clipboard_copied
                if clipboard_copied:
                    delivery_status = "attached_to_clipboard"
                    attachment_method = "attached_to_clipboard"
        except Exception:
            # Keep honest fallback status — PDF is still generated and ready for browser download / share
            clipboard_copied = False
            pdf_attached = False
            delivery_status = "pdf_downloaded" if pdf_path.exists() else "share_ready"
            attachment_method = delivery_status

    notif = NotificationLog(
        shop_id=shop.id,
        customer_id=customer.id,
        notification_type="receipt",
        title=f"WhatsApp Receipt: {customer.name} (₹{format_exact_number(amount)})",
        message=caption,
        channel="whatsapp_cloud_api" if attachment_method == "whatsapp_cloud_api" else "whatsapp_pdf_document",
    )
    db.add(notif)
    if commit:
        db.commit()
    else:
        db.flush()

    return WhatsAppReceiptOutcome(
        status="triggered",
        customer_id=customer.id,
        customer_name=customer.name,
        customer_phone=clean_phone,
        whatsapp_url=whatsapp_url,
        receipt_pdf_path=pdf_saved_path,
        receipt_pdf_url="/reports/receipt-pdf",
        receipt_filename=receipt_filename,
        pdf_generated=pdf_generated,
        pdf_size_bytes=pdf_size_bytes,
        clipboard_copied=clipboard_copied,
        pdf_attached=pdf_attached,
        delivery_status=delivery_status,  # type: ignore[arg-type]
        attachment_method=attachment_method,
        message=caption,
        amount=amount,
        total_credit=total_credit,
        total_repaid=total_repaid,
        current_balance=current_balance,
        description=description,
        receipt_id=effective_receipt_id,
        language=language,
    )
