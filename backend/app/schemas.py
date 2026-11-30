from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from typing import Optional, List, Literal, Dict, Any
from pydantic import BaseModel, Field, field_validator

SUPPORTED_UNITS = ("kg", "gram", "litre", "ml", "piece", "packet", "dozen")


def rupees_to_paise(amount: float | int | Decimal | str) -> int:
    """Deterministically convert INR amount to integer paise using Decimal."""
    d = Decimal(str(amount)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return int(d * 100)


def paise_to_rupees(paise: Optional[int]) -> float:
    if paise is None:
        return 0.0
    return float((Decimal(paise) / Decimal(100)).quantize(Decimal("0.01")))


def qty_to_milli(qty: float | int | Decimal | str) -> int:
    d = Decimal(str(qty)).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)
    return int(d * 1000)


def milli_to_qty(milli: Optional[int]) -> float:
    if milli is None:
        return 0.0
    return float((Decimal(milli) / Decimal(1000)).quantize(Decimal("0.001")))


# -------------------------
# Auth & Shop Schemas
# -------------------------
class RegisterRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=120)
    phone: str = Field(..., min_length=10, max_length=15)
    email: Optional[str] = Field(default=None, max_length=255)
    password: str = Field(..., min_length=6, max_length=128)
    shop_name: str = Field(default="Mere Kirana Store", min_length=2, max_length=150)
    shop_category: str = Field(default="Kirana & General Store", max_length=80)
    preferred_language: str = Field(default="hinglish")
    seed_demo_data: bool = Field(default=False)


class LoginRequest(BaseModel):
    phone_or_email: str = Field(..., min_length=3)
    password: str = Field(..., min_length=1)


class ShopCreateRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=150)
    category: str = Field(default="Kirana & General Store", max_length=80)
    phone: Optional[str] = None
    address: Optional[str] = None
    gst_number: Optional[str] = None
    allow_overpayment: bool = False


class ShopUpdateRequest(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    category: Optional[str] = None
    phone: Optional[str] = None
    address: Optional[str] = None
    gst_number: Optional[str] = None
    allow_overpayment: Optional[bool] = None


class ShopResponse(BaseModel):
    id: str
    name: str
    category: str
    owner_user_id: str
    phone: Optional[str] = None
    address: Optional[str] = None
    gst_number: Optional[str] = None
    currency: str
    allow_overpayment: bool
    is_demo: bool
    created_at: datetime


class UserResponse(BaseModel):
    id: str
    full_name: str
    phone: str
    email: Optional[str] = None
    preferred_language: str
    shops: List[ShopResponse] = []
    active_shop: Optional[ShopResponse] = None


class AuthTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


# -------------------------
# Customer Schemas
# -------------------------
class CustomerCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    phone: Optional[str] = Field(default=None, max_length=20)
    address: Optional[str] = Field(default=None, max_length=255)
    notes: Optional[str] = None
    credit_limit: Optional[float] = Field(default=None, ge=0)
    opening_balance: float = Field(default=0, ge=0)


class CustomerUpdateRequest(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    phone: Optional[str] = Field(default=None, max_length=20)
    address: Optional[str] = Field(default=None, max_length=255)
    notes: Optional[str] = None
    credit_limit: Optional[float] = Field(default=None, ge=0)
    is_active: Optional[bool] = None


class WhatsAppReceiptOutcome(BaseModel):
    status: Literal["triggered", "missing_phone", "skipped"]
    customer_id: Optional[str] = None
    customer_name: str
    customer_phone: Optional[str] = None
    whatsapp_url: Optional[str] = None
    receipt_pdf_path: Optional[str] = None
    receipt_pdf_url: Optional[str] = None
    receipt_filename: Optional[str] = None
    pdf_generated: bool = False
    pdf_size_bytes: int = 0
    clipboard_copied: bool = False
    pdf_attached: bool = False
    delivery_status: Literal[
        "whatsapp_cloud_api",
        "attached_to_clipboard",
        "pdf_downloaded",
        "share_ready",
        "missing_phone",
        "pdf_error",
    ] = "share_ready"
    attachment_method: Optional[str] = None
    message: Optional[str] = None
    amount: float = 0.0
    total_credit: float = 0.0
    total_repaid: float = 0.0
    current_balance: float = 0.0
    description: Optional[str] = None
    receipt_id: Optional[str] = None
    language: str = "hinglish"
    alert_title: Optional[str] = None
    alert_message: Optional[str] = None


class CustomerResponse(BaseModel):
    id: str
    shop_id: str
    name: str
    phone: Optional[str] = None
    address: Optional[str] = None
    notes: Optional[str] = None
    current_balance: float
    current_balance_paise: int
    credit_limit: Optional[float] = None
    total_credit: float
    total_repaid: float
    is_active: bool
    created_at: datetime
    updated_at: datetime
    whatsapp_receipt: Optional[WhatsAppReceiptOutcome] = None


# -------------------------
# Inventory / Product Schemas
# -------------------------
class ProductCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=140)
    aliases: Optional[str] = Field(default=None, max_length=300)
    category: str = Field(default="Grocery", max_length=80)
    unit: str = Field(default="kg")
    current_stock: float = Field(default=0, ge=0)
    min_stock_threshold: float = Field(default=5, ge=0)
    purchase_price: float = Field(default=0, ge=0)
    selling_price: float = Field(default=0, ge=0)

    @field_validator("unit")
    @classmethod
    def validate_unit(cls, v: str) -> str:
        norm = v.strip().lower()
        unit_map = {
            "kg": "kg",
            "kilo": "kg",
            "kilogram": "kg",
            "g": "gram",
            "gm": "gram",
            "gram": "gram",
            "grams": "gram",
            "l": "litre",
            "ltr": "litre",
            "liter": "litre",
            "litre": "litre",
            "ml": "ml",
            "pc": "piece",
            "pcs": "piece",
            "piece": "piece",
            "pieces": "piece",
            "cup": "piece",
            "cups": "piece",
            "plate": "piece",
            "plates": "piece",
            "glass": "piece",
            "bottle": "piece",
            "bottles": "piece",
            "nag": "piece",
            "pkt": "packet",
            "pack": "packet",
            "packet": "packet",
            "packets": "packet",
            "bunch": "packet",
            "gaddi": "packet",
            "bundle": "packet",
            "dz": "dozen",
            "dozen": "dozen",
            "darjan": "dozen",
        }
        if norm not in unit_map:
            raise ValueError(f"Unsupported unit '{v}'. Supported units: {', '.join(SUPPORTED_UNITS)}")
        return unit_map[norm]


class ProductUpdateRequest(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=140)
    aliases: Optional[str] = None
    category: Optional[str] = None
    unit: Optional[str] = None
    min_stock_threshold: Optional[float] = Field(default=None, ge=0)
    purchase_price: Optional[float] = Field(default=None, ge=0)
    selling_price: Optional[float] = Field(default=None, ge=0)
    manual_low_stock_flag: Optional[bool] = None

    @field_validator("unit")
    @classmethod
    def validate_optional_unit(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        return ProductCreateRequest.validate_unit(v)


class StockAdjustmentRequest(BaseModel):
    operation: Literal["add", "subtract", "set", "flag_low_stock", "clear_low_stock"]
    quantity: Optional[float] = Field(default=None, ge=0)
    unit: Optional[str] = None
    reason: Optional[str] = Field(default="Manual stock adjustment", max_length=255)


class ProductResponse(BaseModel):
    id: str
    shop_id: str
    name: str
    aliases: Optional[str] = None
    category: str
    unit: str
    current_stock: float
    current_stock_milli: int
    min_stock_threshold: float
    purchase_price: float
    selling_price: float
    manual_low_stock_flag: bool
    is_low_stock: bool
    stock_status: Literal["in_stock", "low_stock", "out_of_stock", "flagged_low"]
    created_at: datetime
    updated_at: datetime


class StockMovementResponse(BaseModel):
    id: str
    product_id: str
    product_name: str
    movement_type: str
    delta_quantity: float
    previous_stock: float
    new_stock: float
    unit: str
    reason: Optional[str] = None
    created_at: datetime


# -------------------------
# Transaction & Expense Schemas
# -------------------------
class TransactionItemInput(BaseModel):
    product_id: Optional[str] = None
    name: str = Field(..., min_length=1, max_length=140)
    quantity: Optional[float] = Field(default=None, gt=0)
    unit: Optional[str] = None
    unit_price: Optional[float] = Field(default=None, ge=0)


class TransactionItemResponse(BaseModel):
    id: str
    product_id: Optional[str] = None
    product_name: str
    quantity: Optional[float] = None
    unit: Optional[str] = None
    unit_price: Optional[float] = None
    line_total: Optional[float] = None
    stock_deducted: bool


class TransactionCreateRequest(BaseModel):
    transaction_type: Literal["credit_sale", "cash_sale", "repayment", "purchase"]
    customer_id: Optional[str] = None
    amount: float = Field(..., gt=0)
    payment_mode: Literal["cash", "upi", "khata"] = "cash"
    description: Optional[str] = None
    items: List[TransactionItemInput] = []
    idempotency_key: Optional[str] = None
    source: Literal["manual", "voice"] = "manual"
    voice_command_id: Optional[str] = None


class TransactionReverseRequest(BaseModel):
    reason: str = Field(default="Correction / Entry reversal", min_length=2, max_length=255)
    idempotency_key: Optional[str] = None


class TransactionResponse(BaseModel):
    id: str
    shop_id: str
    customer_id: Optional[str] = None
    customer_name: Optional[str] = None
    transaction_type: str
    amount: float
    amount_paise: int
    payment_mode: str
    payment_status: str
    description: Optional[str] = None
    source: str
    is_reversed: bool
    reversed_by_id: Optional[str] = None
    reverses_transaction_id: Optional[str] = None
    customer_balance_after: Optional[float] = None
    items: List[TransactionItemResponse] = []
    created_at: datetime
    whatsapp_receipt: Optional[WhatsAppReceiptOutcome] = None


class ExpenseCreateRequest(BaseModel):
    category: str = Field(default="Shop Operations", max_length=80)
    title: str = Field(..., min_length=2, max_length=160)
    amount: float = Field(..., gt=0)
    payment_mode: Literal["cash", "upi", "bank"] = "cash"
    notes: Optional[str] = None
    idempotency_key: Optional[str] = None
    source: Literal["manual", "voice"] = "manual"


class ExpenseResponse(BaseModel):
    id: str
    shop_id: str
    category: str
    title: str
    amount: float
    amount_paise: int
    payment_mode: str
    notes: Optional[str] = None
    source: str
    created_at: datetime


# -------------------------
# Voice AI Structured Command Schemas (Section 9 & 10)
# -------------------------
class VoiceItemEntity(BaseModel):
    name: str
    product_id: Optional[str] = None
    quantity: Optional[float] = None
    unit: Optional[str] = None
    purchase_price: Optional[float] = None
    selling_price: Optional[float] = None


class CandidateMatch(BaseModel):
    id: str
    name: str
    subtitle: Optional[str] = None


class ParsedVoiceAction(BaseModel):
    action_id: str
    intent: Literal[
        "credit_sale",
        "cash_sale",
        "repayment",
        "low_stock_alert",
        "stock_update",
        "bulk_stock_add",
        "update_stock_rates",
        "create_customer",
        "update_customer_phone",
        "expense",
        "query_sales",
        "query_customer_udhaar",
        "query_expenses",
        "query_low_stock",
        "draft_payment_reminder",
        "send_whatsapp_receipt",
        "open_excel_file",
        "undo_last_transaction",
        "switch_store_mode",
        "navigate_page",
    ]
    customer_name: Optional[str] = None
    customer_id: Optional[str] = None
    customer_phone: Optional[str] = None
    customer_candidates: List[CandidateMatch] = []
    amount: Optional[float] = None
    payment_mode: Literal["cash", "upi", "khata"] = "cash"
    product_name: Optional[str] = None
    product_id: Optional[str] = None
    quantity: Optional[float] = None
    unit: Optional[str] = None
    rate: Optional[float] = None
    stock_operation: Optional[Literal["set", "add", "subtract", "flag_low_stock"]] = None
    expense_title: Optional[str] = None
    expense_category: Optional[str] = None
    target_page: Optional[str] = None
    target_store_mode: Optional[str] = None
    items: List[VoiceItemEntity] = []
    requires_confirmation: bool = True
    needs_clarification: bool = False
    clarification_question: Optional[str] = None
    validation_errors: List[str] = []
    summary_text: str = ""
    query_answer: Optional[str] = None
    draft_message: Optional[str] = None


class VoiceConversationState(BaseModel):
    is_expecting_reply: bool = False
    pending_flow: Optional[Literal["awaiting_stock_rates", "awaiting_customer_phone", "awaiting_missing_amount", "awaiting_missing_customer"]] = None
    listen_mode: Literal["normal", "phone_number", "bulk_rates"] = "normal"
    detected_language: str = "hinglish"
    prompt_text: Optional[str] = None
    pending_context: Dict[str, Any] = {}


class VoiceParseRequest(BaseModel):
    transcript: str = Field(..., min_length=1, max_length=2000)
    language_hint: Optional[str] = Field(default="hinglish")


class VoiceParseResponse(BaseModel):
    voice_command_id: str
    raw_transcript: str
    normalized_transcript: str
    detected_language: str
    provider_used: str
    status: Literal["awaiting_confirmation", "needs_clarification", "ready_info"]
    actions: List[ParsedVoiceAction]
    overall_summary: str


class VoiceClarifyRequest(BaseModel):
    voice_command_id: str
    actions: List[ParsedVoiceAction]


class VoiceExecuteRequest(BaseModel):
    voice_command_id: Optional[str] = None
    idempotency_key: str = Field(..., min_length=4, max_length=100)
    actions: List[ParsedVoiceAction]
    detected_language: Optional[str] = None


class ExecutedActionResult(BaseModel):
    action_id: str
    intent: str
    status: Literal["executed", "info", "skipped"]
    title: str
    detail: str
    reference_id: Optional[str] = None
    query_answer: Optional[str] = None
    draft_message: Optional[str] = None
    client_action: Optional[dict] = None
    whatsapp_receipt: Optional[WhatsAppReceiptOutcome] = None


class VoiceExecuteResponse(BaseModel):
    voice_command_id: Optional[str] = None
    idempotency_key: str
    executed_count: int
    results: List[ExecutedActionResult]
    summary_message: str
    whatsapp_receipts: List[WhatsAppReceiptOutcome] = []
