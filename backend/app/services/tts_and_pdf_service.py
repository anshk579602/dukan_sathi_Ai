import subprocess
from datetime import datetime
from pathlib import Path
from typing import Optional, Tuple, Dict, Any
import httpx

from app.config import settings

DOWNLOADS_DIR = Path.home() / "Downloads"
PROJECT_ROOT = Path(__file__).resolve().parents[3]

# Runtime in-memory override so user can paste their ElevenLabs API key directly in the web UI
_RUNTIME_ELEVENLABS_KEY: str = ""
_RUNTIME_ELEVENLABS_VOICE_ID: str = ""


def set_runtime_elevenlabs_config(api_key: str, voice_id: Optional[str] = None) -> None:
    global _RUNTIME_ELEVENLABS_KEY, _RUNTIME_ELEVENLABS_VOICE_ID
    _RUNTIME_ELEVENLABS_KEY = api_key.strip()
    if voice_id and voice_id.strip():
        _RUNTIME_ELEVENLABS_VOICE_ID = voice_id.strip()


def get_active_elevenlabs_config() -> Dict[str, Any]:
    key = _RUNTIME_ELEVENLABS_KEY or settings.ELEVENLABS_API_KEY
    vid = _RUNTIME_ELEVENLABS_VOICE_ID or settings.ELEVENLABS_VOICE_ID or "21m00Tcm4TlvDq8ikWAM"
    return {
        "has_api_key": bool(key),
        "masked_key": (key[:6] + "..." + key[-4:]) if len(key) > 10 else ("Configured" if key else ""),
        "voice_id": vid,
        "model_id": settings.ELEVENLABS_MODEL_ID,
        "neural_fallback_voice": settings.NEURAL_TTS_VOICE,
    }


async def synthesize_clear_voice_mp3(
    text: str,
    override_api_key: Optional[str] = None,
    override_voice_id: Optional[str] = None,
) -> Tuple[bytes, str]:
    """
    Synthesize crystal-clear MP3 voice audio for the Voice Assistant:
    1. Uses ElevenLabs Multilingual v2 API (https://api.elevenlabs.io/v1/text-to-speech/{voice_id})
       whenever an ElevenLabs API key is configured in .env or via the UI settings.
    2. Automatically uses Microsoft Neural Hindi HD voice (hi-IN-SwaraNeural via edge-tts)
       when no ElevenLabs API key is set or if quota is exceeded, ensuring studio-quality
       clear Hindi/Hinglish voice audio at all times.
    """
    clean_text = text.replace("₹", " rupaye ").replace("*", "").strip()
    if not clean_text:
        clean_text = "Hisaab update ho gaya hai."

    api_key = (override_api_key or _RUNTIME_ELEVENLABS_KEY or settings.ELEVENLABS_API_KEY or "").strip()
    voice_id = (
        override_voice_id
        or _RUNTIME_ELEVENLABS_VOICE_ID
        or settings.ELEVENLABS_VOICE_ID
        or "21m00Tcm4TlvDq8ikWAM"
    ).strip()

    # 1. Try ElevenLabs Multilingual v2 API first if API key is provided
    if api_key:
        try:
            url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"
            headers = {
                "xi-api-key": api_key,
                "Content-Type": "application/json",
                "Accept": "audio/mpeg",
            }
            payload = {
                "text": clean_text,
                "model_id": settings.ELEVENLABS_MODEL_ID or "eleven_multilingual_v2",
                "voice_settings": {
                    "stability": 0.55,
                    "similarity_boost": 0.82,
                    "style": 0.20,
                    "use_speaker_boost": True,
                },
            }
            async with httpx.AsyncClient(timeout=12.0) as client:
                resp = await client.post(url, headers=headers, json=payload)
                if resp.status_code == 200 and len(resp.content) > 500:
                    return resp.content, "elevenlabs_multilingual_v2"
        except Exception:
            pass

    # 2. High-Definition Neural Hindi Voice (hi-IN-SwaraNeural) via edge-tts
    try:
        import edge_tts
        communicate = edge_tts.Communicate(
            clean_text,
            settings.NEURAL_TTS_VOICE or "hi-IN-SwaraNeural",
            rate="+4%",
        )
        audio_chunks = []
        async for chunk in communicate.stream():
            if chunk.get("type") == "audio" and chunk.get("data"):
                audio_chunks.append(chunk["data"])
        mp3_bytes = b"".join(audio_chunks)
        if len(mp3_bytes) > 500:
            return mp3_bytes, "neural_hindi_hd"
    except Exception:
        pass

    return b"", "browser_fallback"


def _pdf_escape(text: str) -> str:
    # Normalize ASCII for clean PDF Type1 Helvetica rendering
    ascii_text = (
        text.replace("₹", "Rs. ")
        .replace("—", "-")
        .replace("–", "-")
        .replace("•", "*")
        .encode("ascii", "ignore")
        .decode("ascii")
    )
    return ascii_text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def build_official_receipt_pdf_bytes(
    shop_name: str,
    shop_category: str,
    shop_phone: str,
    customer_name: str,
    customer_phone: str,
    receipt_type: str,
    amount: float,
    total_credit: float,
    total_repaid: float,
    current_balance: float,
    description: str,
    receipt_id: str,
) -> Tuple[bytes, Path]:
    """
    Build a clean, professional single-page A4/A5 PDF Receipt Document for WhatsApp attachment
    and save it in C:/Users/<User>/Downloads/DukaanSathi_Receipt_<CustomerName>.pdf.
    """
    now_str = datetime.now().strftime("%d %b %Y, %I:%M %p")
    safe_cust = "".join(c if c.isalnum() else "_" for c in customer_name).strip("_") or "Customer"
    filename = f"DukaanSathi_Receipt_{safe_cust}.pdf"
    target_dir = DOWNLOADS_DIR if DOWNLOADS_DIR.exists() else PROJECT_ROOT
    pdf_path = target_dir / filename

    # Construct PDF content stream with green header box, table rows, and totals
    cmds = []
    # Top Forest Green Header Banner (#166534 -> RGB 0.086, 0.396, 0.204)
    cmds.append("0.086 0.396 0.204 rg")
    cmds.append("30 730 535 75 re f")

    # Gold Accent Stripe (#F59E0B -> RGB 0.96, 0.62, 0.04)
    cmds.append("0.96 0.62 0.04 rg")
    cmds.append("30 724 535 6 re f")

    # Header Text in White
    cmds.append("BT /F2 20 Tf 1 1 1 rg 48 775 Td (DUKAANSATHI AI - OFFICIAL RECEIPT) Tj ET")
    cmds.append(
        f"BT /F1 11 Tf 0.86 0.98 0.90 rg 48 754 Td ({_pdf_escape(shop_name)} | {_pdf_escape(shop_category)}) Tj ET"
    )
    cmds.append(
        f"BT /F1 10 Tf 0.86 0.98 0.90 rg 48 738 Td (Shop Contact: {_pdf_escape(shop_phone or 'Verified Merchant')} | Tagline: Bolkar hisaab, bina rukawat dukaan) Tj ET"
    )

    # Receipt Meta Box
    cmds.append("0.97 0.98 0.97 rg 30 640 535 70 re f")
    cmds.append("0.85 0.88 0.86 RG 1 w 30 640 535 70 re S")

    cmds.append(f"BT /F2 12 Tf 0.09 0.13 0.11 rg 45 688 Td (Customer Name: {_pdf_escape(customer_name)}) Tj ET")
    cmds.append(f"BT /F1 10 Tf 0.35 0.40 0.45 rg 45 670 Td (Customer Phone: {_pdf_escape(customer_phone or 'N/A')}) Tj ET")
    cmds.append(f"BT /F1 10 Tf 0.35 0.40 0.45 rg 45 652 Td (Receipt Type: {_pdf_escape(receipt_type.upper())}) Tj ET")

    cmds.append(f"BT /F2 11 Tf 0.09 0.13 0.11 rg 350 688 Td (Receipt No: #{_pdf_escape(receipt_id[:10].upper())}) Tj ET")
    cmds.append(f"BT /F1 10 Tf 0.35 0.40 0.45 rg 350 670 Td (Date & Time: {_pdf_escape(now_str)}) Tj ET")
    cmds.append("BT /F2 10 Tf 0.086 0.396 0.204 rg 350 652 Td (Status: VERIFIED DIGITAL KHATA) Tj ET")

    # Table Header
    cmds.append("0.086 0.396 0.204 rg 30 595 535 28 re f")
    cmds.append("BT /F2 11 Tf 1 1 1 rg 45 605 Td (PARTICULARS / ACCOUNT SUMMARY) Tj ET")
    cmds.append("BT /F2 11 Tf 1 1 1 rg 430 605 Td (AMOUNT (INR)) Tj ET")

    # Table Rows
    rows = [
        ("Transaction / Statement Description", description or "Shop Khata Statement"),
        ("Current Transaction / Entry Amount", f"Rs. {amount:,.2f}"),
        ("Total Historical Credit Taken (Kul Udhaar)", f"Rs. {total_credit:,.2f}"),
        ("Total Amount Repaid (Kul Jama / Wasooli)", f"Rs. {total_repaid:,.2f}"),
    ]
    y = 565
    for idx, (label, val) in enumerate(rows):
        if idx % 2 == 1:
            cmds.append(f"0.97 0.98 0.97 rg 30 {y - 10} 535 28 re f")
        cmds.append("0.88 0.90 0.88 RG 0.5 w")
        cmds.append(f"30 {y - 10} 535 28 re S")
        cmds.append(f"BT /F1 11 Tf 0.09 0.13 0.11 rg 45 {y} Td ({_pdf_escape(label)}) Tj ET")
        cmds.append(f"BT /F2 11 Tf 0.09 0.13 0.11 rg 400 {y} Td ({_pdf_escape(val[:32])}) Tj ET")
        y -= 28

    # Highlighted Net Outstanding Balance Box
    cmds.append("0.99 0.95 0.78 rg 30 410 535 42 re f")
    cmds.append("0.96 0.62 0.04 RG 1.5 w 30 410 535 42 re S")
    cmds.append("BT /F2 13 Tf 0.09 0.13 0.11 rg 45 426 Td (NET OUTSTANDING UDHAAR BALANCE DUE:) Tj ET")
    cmds.append(f"BT /F2 15 Tf 0.85 0.35 0.02 rg 415 426 Td (Rs. {current_balance:,.2f}) Tj ET")

    # Footer Notes & Stamp
    cmds.append(
        "BT /F1 10 Tf 0.35 0.40 0.45 rg 45 365 Td (Thank you for shopping with us! Please pay pending dues via Cash or UPI.) Tj ET"
    )
    cmds.append(
        "BT /F2 10 Tf 0.086 0.396 0.204 rg 45 345 Td (Generated automatically by DukaanSathi AI - Voice-First Business Copilot) Tj ET"
    )

    stream_data = "\n".join(cmds).encode("latin-1")

    # Assemble valid PDF 1.4 structure
    objects = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 4 0 R /F2 5 0 R >> >> /Contents 6 0 R >>\nendobj\n",
        b"4 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
        b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>\nendobj\n",
        f"6 0 obj\n<< /Length {len(stream_data)} >>\nstream\n".encode("latin-1")
        + stream_data
        + b"\nendstream\nendobj\n",
    ]

    pdf_buf = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objects:
        offsets.append(len(pdf_buf))
        pdf_buf.extend(obj)

    xref_pos = len(pdf_buf)
    pdf_buf.extend(f"xref\n0 {len(offsets)}\n".encode("latin-1"))
    pdf_buf.extend(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        pdf_buf.extend(f"{off:010d} 00000 n \n".encode("latin-1"))

    pdf_buf.extend(
        f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode(
            "latin-1"
        )
    )

    pdf_bytes = bytes(pdf_buf)
    try:
        pdf_path.parent.mkdir(parents=True, exist_ok=True)
        pdf_path.write_bytes(pdf_bytes)
    except Exception:
        pass

    return pdf_bytes, pdf_path


def copy_pdf_document_to_windows_clipboard_and_open_whatsapp(
    pdf_path: Path, phone: str, caption: str
) -> str:
    """
    1. Copies the physical PDF Receipt Document file onto the Windows Clipboard (Set-Clipboard -Path)
       so pressing Ctrl+V inside WhatsApp Web / WhatsApp Desktop immediately attaches the PDF Document!
    2. Opens WhatsApp chat for the customer's phone number.
    """
    import os
    import urllib.parse

    abs_pdf = str(pdf_path.resolve())
    try:
        escaped_pdf = abs_pdf.replace("'", "''")
        subprocess.run(
            ["powershell", "-NoProfile", "-Command", f"Set-Clipboard -Path '{escaped_pdf}'"],
            timeout=4,
            capture_output=True,
        )
    except Exception:
        pass

    clean_phone = "".join(ch for ch in (phone or "") if ch.isdigit())[-10:]
    encoded_caption = urllib.parse.quote(caption)
    if len(clean_phone) == 10:
        url = f"https://api.whatsapp.com/send?phone=91{clean_phone}&text={encoded_caption}"
    else:
        url = f"https://api.whatsapp.com/send?text={encoded_caption}"

    try:
        if hasattr(os, "startfile"):
            os.startfile(url)  # type: ignore[attr-defined]
    except Exception:
        pass

    return url
