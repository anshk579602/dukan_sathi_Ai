import io
import os
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Tuple, Dict, Any, List
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from sqlalchemy.orm import Session

from app.models import (
    Shop,
    Customer,
    Product,
    Transaction,
    Expense,
    VoiceCommandLog,
)
from app.schemas import paise_to_rupees, milli_to_qty, rupees_to_paise, qty_to_milli
from app.services.inventory_service import compute_product_status
from app.services.reporting_service import get_daily_summary

# 1. Project root Excel file
PROJECT_ROOT = Path(__file__).resolve().parents[3]
PROJECT_EXCEL_PATH = PROJECT_ROOT / "dukaansathi_store_data.xlsx"

# 2. User's Windows Downloads folder Excel file (updated directly in-place so user never has to re-download!)
DOWNLOADS_DIR = Path.home() / "Downloads"
DOWNLOADS_EXCEL_PATH = DOWNLOADS_DIR / "dukaansathi_store_data.xlsx"

# Default primary path exposed to user
EXCEL_FILE_PATH = DOWNLOADS_EXCEL_PATH if DOWNLOADS_DIR.exists() else PROJECT_EXCEL_PATH


def _style_worksheet(ws, header_color: str = "166534") -> None:
    header_fill = PatternFill(start_color=header_color, end_color=header_color, fill_type="solid")
    header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    body_font = Font(name="Calibri", size=10, bold=False, color="17211B")
    thin_border = Border(
        left=Side(style="thin", color="E5E7EB"),
        right=Side(style="thin", color="E5E7EB"),
        top=Side(style="thin", color="E5E7EB"),
        bottom=Side(style="thin", color="E5E7EB"),
    )

    for row_idx, row in enumerate(ws.iter_rows(), start=1):
        for cell in row:
            cell.border = thin_border
            if row_idx == 1:
                cell.fill = header_fill
                cell.font = header_font
                cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            else:
                cell.font = body_font
                cell.alignment = Alignment(vertical="center")

    ws.row_dimensions[1].height = 26

    for col in ws.columns:
        max_len = 0
        col_letter = get_column_letter(col[0].column)
        for cell in col:
            val_str = str(cell.value or "")
            if len(val_str) > max_len:
                max_len = len(val_str)
        ws.column_dimensions[col_letter].width = min(max(max_len + 4, 14), 48)


def build_shop_excel_workbook(db: Session, shop: Shop) -> Workbook:
    wb = Workbook()

    # 1. Daily Summary Sheet
    ws_summary = wb.active
    ws_summary.title = "Daily_Summary"
    summary_data = get_daily_summary(db, shop.id)
    m = summary_data["metrics"]

    ws_summary.append(["Metric / Field", "Value", "Notes / Accounting Rule"])
    ws_summary.append(["Shop Name", shop.name, f"Category: {shop.category}"])
    ws_summary.append(["Shop ID", shop.id, f"Currency: {shop.currency}"])
    ws_summary.append(["Last Auto-Updated At", datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "Automatically updated in-place on every change"])
    ws_summary.append(["Total Sales (₹)", m["total_sales"], "Cash Sales + Credit Sales"])
    ws_summary.append(["Cash Sales (₹)", m["cash_sales"], "Immediate cash/UPI sales"])
    ws_summary.append(["Credit Sales / Udhaar (₹)", m["credit_sales"], "Sold on khata (not treated as cash received)"])
    ws_summary.append(["Payments Collected / Wasooli (₹)", m["payments_collected"], "Udhaar repayments collected today"])
    ws_summary.append(["Shop Expenses (₹)", m["expenses"], "Operational shop expenses"])
    ws_summary.append(["Stock Purchases (₹)", m["purchases"], "Inventory purchase cost"])
    ws_summary.append(["Net Cash Movement (₹)", m["net_cash_movement"], "(Cash Sales + Payments Collected) - (Expenses + Purchases)"])
    ws_summary.append(["Total Outstanding Udhaar (₹)", m["total_outstanding_udhaar"], f"Across {m['customers_with_udhaar']} customer(s) with balance"])
    ws_summary.append(["Low-Stock Alert Count", m["low_stock_count"], f"Out of {m['total_products']} active products"])
    _style_worksheet(ws_summary, "166534")

    # 2. Customers & Udhaar Khata Sheet
    ws_cust = wb.create_sheet(title="Customers_Khata")
    ws_cust.append([
        "Customer ID",
        "Customer Name",
        "Phone Number",
        "Current Udhaar Balance (₹)",
        "Total Credit Given (₹)",
        "Total Repaid (₹)",
        "Credit Limit (₹)",
        "Address",
        "Notes",
        "Last Updated",
    ])
    customers = (
        db.query(Customer)
        .filter(Customer.shop_id == shop.id, Customer.is_active == True)
        .order_by(Customer.current_balance_paise.desc(), Customer.name.asc())
        .all()
    )
    for c in customers:
        ws_cust.append([
            c.id[:8],
            c.name,
            c.phone or "",
            paise_to_rupees(c.current_balance_paise),
            paise_to_rupees(c.total_credit_paise),
            paise_to_rupees(c.total_repaid_paise),
            paise_to_rupees(c.credit_limit_paise) if c.credit_limit_paise else "",
            c.address or "",
            c.notes or "",
            c.updated_at.strftime("%Y-%m-%d %H:%M") if c.updated_at else "",
        ])
    _style_worksheet(ws_cust, "166534")

    # 3. Transactions & Udhaar Ledger Sheet
    ws_tx = wb.create_sheet(title="Transactions_Ledger")
    ws_tx.append([
        "Transaction ID",
        "Date & Time",
        "Customer Name",
        "Transaction Type",
        "Amount (₹)",
        "Payment Mode",
        "Payment Status",
        "Customer Balance After (₹)",
        "Items / Products",
        "Source",
        "Reversed?",
        "Description",
    ])
    transactions = (
        db.query(Transaction)
        .filter(Transaction.shop_id == shop.id)
        .order_by(Transaction.created_at.desc())
        .limit(1000)
        .all()
    )
    for t in transactions:
        items_str = ", ".join(
            f"{it.product_name}" + (f" ({milli_to_qty(it.quantity_milli)} {it.unit or ''})" if it.quantity_milli else "")
            for it in t.items
        )
        ws_tx.append([
            t.id[:8],
            t.created_at.strftime("%Y-%m-%d %H:%M:%S") if t.created_at else "",
            t.customer.name if t.customer else "Walk-in Customer",
            t.transaction_type,
            paise_to_rupees(t.amount_paise),
            t.payment_mode,
            t.payment_status,
            paise_to_rupees(t.customer_balance_after_paise) if t.customer_balance_after_paise is not None else "",
            items_str,
            t.source,
            "Yes" if t.is_reversed else "No",
            t.description or "",
        ])
    _style_worksheet(ws_tx, "14532D")

    # 4. Inventory & Stock Sheet
    ws_inv = wb.create_sheet(title="Inventory_Stock")
    ws_inv.append([
        "Product ID",
        "Product Name",
        "Hindi / Voice Aliases",
        "Category",
        "Unit",
        "Current Stock",
        "Min Threshold",
        "Purchase Price (₹)",
        "Selling Price (₹)",
        "Stock Status",
        "Voice Low-Stock Flag",
        "Last Updated",
    ])
    products = (
        db.query(Product)
        .filter(Product.shop_id == shop.id, Product.is_active == True)
        .order_by(Product.name.asc())
        .all()
    )
    for p in products:
        _, status_label = compute_product_status(p)
        ws_inv.append([
            p.id[:8],
            p.name,
            p.aliases or "",
            p.category,
            p.unit,
            milli_to_qty(p.current_stock_milli),
            milli_to_qty(p.min_stock_milli),
            paise_to_rupees(p.purchase_price_paise),
            paise_to_rupees(p.selling_price_paise),
            status_label.upper(),
            "YES" if p.manual_low_stock_flag else "NO",
            p.updated_at.strftime("%Y-%m-%d %H:%M") if p.updated_at else "",
        ])
    _style_worksheet(ws_inv, "166534")

    # 5. Expenses Sheet
    ws_exp = wb.create_sheet(title="Expenses")
    ws_exp.append([
        "Expense ID",
        "Date & Time",
        "Category",
        "Title / Description",
        "Amount (₹)",
        "Payment Mode",
        "Source",
        "Notes",
    ])
    expenses = (
        db.query(Expense)
        .filter(Expense.shop_id == shop.id)
        .order_by(Expense.created_at.desc())
        .all()
    )
    for e in expenses:
        ws_exp.append([
            e.id[:8],
            e.created_at.strftime("%Y-%m-%d %H:%M:%S") if e.created_at else "",
            e.category,
            e.title,
            paise_to_rupees(e.amount_paise),
            e.payment_mode,
            e.source,
            e.notes or "",
        ])
    _style_worksheet(ws_exp, "D97706")

    # 6. Voice Commands Audit Log Sheet
    ws_voice = wb.create_sheet(title="Voice_Commands_Log")
    ws_voice.append([
        "Command ID",
        "Date & Time",
        "Spoken Transcript",
        "Detected Language",
        "AI Provider",
        "Status",
    ])
    vlogs = (
        db.query(VoiceCommandLog)
        .filter(VoiceCommandLog.shop_id == shop.id)
        .order_by(VoiceCommandLog.created_at.desc())
        .limit(200)
        .all()
    )
    for v in vlogs:
        ws_voice.append([
            v.id[:8],
            v.created_at.strftime("%Y-%m-%d %H:%M:%S") if v.created_at else "",
            v.raw_transcript,
            v.detected_language,
            v.provider_used,
            v.status,
        ])
    _style_worksheet(ws_voice, "166534")

    return wb


def _get_all_target_excel_paths() -> List[Path]:
    """
    Return all Excel file paths that should be updated in-place on every change:
    1. User's Downloads folder: C:/Users/<User>/Downloads/dukaansathi_store_data.xlsx
    2. Any existing downloaded dukaansathi_store_data*.xlsx file in Downloads
    3. Project root: <project_root>/dukaansathi_store_data.xlsx
    """
    targets: List[Path] = [PROJECT_EXCEL_PATH]
    if DOWNLOADS_DIR.exists():
        targets.append(DOWNLOADS_EXCEL_PATH)
        for existing in DOWNLOADS_DIR.glob("dukaansathi_store_data*.xlsx"):
            if existing not in targets and not existing.name.startswith("~$"):
                targets.append(existing)
    return targets


def _save_with_excel_hot_reload(excel_bytes: bytes, target_path: Path) -> bool:
    """
    Write excel_bytes directly to target_path.
    If target_path is currently open & locked in Microsoft Excel on Windows (PermissionError),
    automatically close that workbook in Excel via COM, write the updated bytes in-place,
    and reopen it in Excel so the user sees the new data immediately without downloading a new file!
    """
    try:
        target_path.parent.mkdir(parents=True, exist_ok=True)
        target_path.write_bytes(excel_bytes)
        return True
    except PermissionError:
        # File is currently open in Microsoft Excel on Windows; hot-reload it in-place
        try:
            escaped_path = str(target_path.resolve()).replace("'", "''")
            fname = target_path.name.replace("'", "''")
            ps_script = (
                "$ErrorActionPreference = 'SilentlyContinue'; "
                "$excel = [Runtime.InteropServices.Marshal]::GetActiveObject('Excel.Application'); "
                "if ($excel -ne $null) { "
                f"  foreach ($wb in $excel.Workbooks) {{ if ($wb.Name -eq '{fname}') {{ $wb.Close($false) }} }} "
                "}"
            )
            subprocess.run(
                ["powershell", "-NoProfile", "-Command", ps_script],
                timeout=4,
                capture_output=True,
            )
            target_path.write_bytes(excel_bytes)
            # Re-open the updated file in Excel seamlessly
            reopen_script = (
                "$ErrorActionPreference = 'SilentlyContinue'; "
                "$excel = [Runtime.InteropServices.Marshal]::GetActiveObject('Excel.Application'); "
                f"if ($excel -ne $null) {{ $excel.Workbooks.Open('{escaped_path}') | Out-Null }}"
            )
            subprocess.run(
                ["powershell", "-NoProfile", "-Command", reopen_script],
                timeout=4,
                capture_output=True,
            )
            return True
        except Exception:
            return False
    except Exception:
        return False


def sync_shop_to_excel_file(db: Session, shop: Shop) -> Tuple[str, datetime]:
    """
    Build the complete multi-sheet Excel workbook for the shop and overwrite in-place:
    - C:/Users/<User>/Downloads/dukaansathi_store_data.xlsx (and any existing downloaded copy)
    - <project_root>/dukaansathi_store_data.xlsx
    So the user NEVER has to download the Excel file again after any change!
    """
    now = datetime.now()
    written_path: Path = EXCEL_FILE_PATH
    try:
        wb = build_shop_excel_workbook(db, shop)
        stream = io.BytesIO()
        wb.save(stream)
        excel_bytes = stream.getvalue()

        succeeded: List[Path] = []
        for target in _get_all_target_excel_paths():
            if _save_with_excel_hot_reload(excel_bytes, target):
                succeeded.append(target)
        if EXCEL_FILE_PATH in succeeded:
            written_path = EXCEL_FILE_PATH
        elif succeeded:
            written_path = succeeded[0]
    except Exception:
        pass

    return str(written_path), now


def _find_excel_executable() -> str | None:
    candidates = [
        r"C:\Program Files\Microsoft Office\Root\Office16\EXCEL.EXE",
        r"C:\Program Files (x86)\Microsoft Office\Root\Office16\EXCEL.EXE",
        r"C:\Program Files\Microsoft Office\Office16\EXCEL.EXE",
        r"C:\Program Files (x86)\Microsoft Office\Office16\EXCEL.EXE",
    ]
    for c in candidates:
        if Path(c).exists():
            return c
    try:
        import winreg
        with winreg.OpenKey(
            winreg.HKEY_LOCAL_MACHINE,
            r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\excel.exe",
        ) as key:
            val, _ = winreg.QueryValueEx(key, "")
            if val and Path(val).exists():
                return str(val)
    except Exception:
        pass
    return None


def open_live_excel_file_on_desktop(db: Session, shop: Shop) -> Dict[str, Any]:
    """
    Sync latest shop data in-place to Downloads/dukaansathi_store_data.xlsx and open it directly
    in Microsoft Excel (EXCEL.EXE) in the foreground on Windows.
    """
    file_path, synced_at = sync_shop_to_excel_file(db, shop)
    abs_file_path = str(Path(file_path).resolve())
    opened = False
    excel_exe = _find_excel_executable()

    try:
        if excel_exe:
            # Launch Microsoft Excel directly with the synced workbook and bring window to front
            subprocess.Popen(
                [excel_exe, abs_file_path],
                creationflags=getattr(subprocess, "DETACHED_PROCESS", 0)
                | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0),
            )
            try:
                subprocess.Popen(
                    [
                        "powershell",
                        "-NoProfile",
                        "-Command",
                        "Start-Sleep -Milliseconds 700; (New-Object -ComObject WScript.Shell).AppActivate('Excel') | Out-Null",
                    ],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
            except Exception:
                pass
            opened = True
        elif hasattr(os, "startfile"):
            os.startfile(abs_file_path)  # type: ignore[attr-defined]
            opened = True
    except Exception:
        try:
            subprocess.Popen(["cmd", "/c", "start", "", abs_file_path], shell=False)
            opened = True
        except Exception:
            opened = False

    return {
        "opened": opened,
        "file_path": abs_file_path,
        "synced_at": synced_at.isoformat(),
        "message": f"Opened in Microsoft Excel: {abs_file_path}",
    }


def export_shop_excel_bytes(db: Session, shop: Shop) -> io.BytesIO:
    """Sync to disk in-place and return an in-memory BytesIO stream."""
    sync_shop_to_excel_file(db, shop)
    wb = build_shop_excel_workbook(db, shop)
    stream = io.BytesIO()
    wb.save(stream)
    stream.seek(0)
    return stream


def get_excel_workbook_preview_data(db: Session, shop: Shop) -> Dict[str, Any]:
    """
    Sync the live Excel workbook on disk and return every worksheet's headers and rows
    so the website can display the live Excel file directly inside the browser UI.
    """
    file_path, synced_at = sync_shop_to_excel_file(db, shop)
    wb = build_shop_excel_workbook(db, shop)
    sheets_data: Dict[str, Dict[str, Any]] = {}
    for sheet_name in wb.sheetnames:
        ws = wb[sheet_name]
        all_rows = list(ws.iter_rows(values_only=True))
        headers = [str(c if c is not None else "") for c in all_rows[0]] if all_rows else []
        rows = [
            [c if c is not None else "" for c in r]
            for r in all_rows[1:]
        ]
        sheets_data[sheet_name] = {
            "headers": headers,
            "rows": rows,
            "row_count": len(rows),
        }

    exists = Path(file_path).exists()
    size_kb = round(Path(file_path).stat().st_size / 1024, 1) if exists else 0.0
    return {
        "file_name": Path(file_path).name,
        "file_path": file_path,
        "last_synced_at": synced_at.isoformat(),
        "size_kb": size_kb,
        "sheet_names": wb.sheetnames,
        "sheets": sheets_data,
    }


def import_excel_workbook_to_shop(db: Session, shop: Shop, user_id: str, file_bytes: bytes) -> Dict[str, Any]:
    """Import customers and products from an uploaded Excel (.xlsx) workbook into the current shop."""
    wb = load_workbook(filename=io.BytesIO(file_bytes), data_only=True)
    added_customers = 0
    added_products = 0

    for sheet_name in wb.sheetnames:
        s_lower = sheet_name.lower()
        ws = wb[sheet_name]
        rows = list(ws.iter_rows(values_only=True))
        if len(rows) < 2:
            continue
        headers = [str(h or "").strip().lower() for h in rows[0]]

        if "customer" in s_lower or "khata" in s_lower:
            name_idx = next((i for i, h in enumerate(headers) if "name" in h), None)
            phone_idx = next((i for i, h in enumerate(headers) if "phone" in h or "mobile" in h), None)
            bal_idx = next((i for i, h in enumerate(headers) if "balance" in h or "udhaar" in h), None)
            if name_idx is None:
                continue
            for r in rows[1:]:
                if not r or name_idx >= len(r) or not r[name_idx]:
                    continue
                c_name = str(r[name_idx]).strip()
                if not c_name:
                    continue
                exists = (
                    db.query(Customer)
                    .filter(Customer.shop_id == shop.id, Customer.name.ilike(c_name), Customer.is_active == True)
                    .first()
                )
                if exists:
                    continue
                c_phone = str(r[phone_idx]).strip() if phone_idx is not None and phone_idx < len(r) and r[phone_idx] else None
                bal_val = 0.0
                if bal_idx is not None and bal_idx < len(r) and r[bal_idx] is not None:
                    try:
                        bal_val = max(0.0, float(r[bal_idx]))
                    except Exception:
                        bal_val = 0.0
                bal_paise = rupees_to_paise(bal_val)
                db.add(
                    Customer(
                        shop_id=shop.id,
                        name=c_name,
                        phone=c_phone,
                        current_balance_paise=bal_paise,
                        total_credit_paise=bal_paise,
                        total_repaid_paise=0,
                    )
                )
                added_customers += 1

        elif "inventory" in s_lower or "stock" in s_lower or "product" in s_lower:
            name_idx = next((i for i, h in enumerate(headers) if "name" in h or "product" in h), None)
            unit_idx = next((i for i, h in enumerate(headers) if "unit" in h), None)
            stock_idx = next((i for i, h in enumerate(headers) if "current stock" in h or h == "stock"), None)
            sell_idx = next((i for i, h in enumerate(headers) if "selling" in h or "price" in h), None)
            if name_idx is None:
                continue
            for r in rows[1:]:
                if not r or name_idx >= len(r) or not r[name_idx]:
                    continue
                p_name = str(r[name_idx]).strip()
                if not p_name:
                    continue
                exists = (
                    db.query(Product)
                    .filter(Product.shop_id == shop.id, Product.name.ilike(p_name), Product.is_active == True)
                    .first()
                )
                if exists:
                    continue
                p_unit = str(r[unit_idx]).strip().lower() if unit_idx is not None and unit_idx < len(r) and r[unit_idx] else "kg"
                if p_unit not in ("kg", "gram", "litre", "ml", "piece", "packet", "dozen"):
                    p_unit = "kg"
                stock_val = 0.0
                if stock_idx is not None and stock_idx < len(r) and r[stock_idx] is not None:
                    try:
                        stock_val = max(0.0, float(r[stock_idx]))
                    except Exception:
                        stock_val = 0.0
                sell_val = 0.0
                if sell_idx is not None and sell_idx < len(r) and r[sell_idx] is not None:
                    try:
                        sell_val = max(0.0, float(r[sell_idx]))
                    except Exception:
                        sell_val = 0.0
                db.add(
                    Product(
                        shop_id=shop.id,
                        name=p_name,
                        unit=p_unit,
                        current_stock_milli=qty_to_milli(stock_val),
                        min_stock_milli=qty_to_milli(5),
                        selling_price_paise=rupees_to_paise(sell_val),
                    )
                )
                added_products += 1

    db.commit()
    file_path, synced_at = sync_shop_to_excel_file(db, shop)
    return {
        "added_customers": added_customers,
        "added_products": added_products,
        "excel_file_path": file_path,
        "synced_at": synced_at.isoformat(),
    }
