export interface Shop {
  id: string;
  name: string;
  category: string;
  owner_user_id: string;
  phone?: string | null;
  address?: string | null;
  gst_number?: string | null;
  currency: string;
  allow_overpayment: boolean;
  is_demo: boolean;
  created_at: string;
}

export interface User {
  id: string;
  full_name: string;
  phone: string;
  email?: string | null;
  preferred_language: string;
  shops: Shop[];
  active_shop?: Shop | null;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
  user: User;
}

export interface WhatsAppReceiptOutcome {
  status: 'triggered' | 'missing_phone' | 'skipped';
  customer_id?: string | null;
  customer_name: string;
  customer_phone?: string | null;
  whatsapp_url?: string | null;
  receipt_pdf_path?: string | null;
  receipt_pdf_url?: string | null;
  receipt_filename?: string | null;
  pdf_generated?: boolean;
  pdf_size_bytes?: number;
  clipboard_copied?: boolean;
  pdf_attached?: boolean;
  delivery_status?:
    | 'whatsapp_cloud_api'
    | 'attached_to_clipboard'
    | 'pdf_downloaded'
    | 'share_ready'
    | 'missing_phone'
    | 'pdf_error';
  attachment_method?: string | null;
  message?: string | null;
  amount: number;
  total_credit: number;
  total_repaid: number;
  current_balance: number;
  description?: string | null;
  receipt_id?: string | null;
  language: string;
  alert_title?: string | null;
  alert_message?: string | null;
}

export interface Customer {
  id: string;
  shop_id: string;
  name: string;
  phone?: string | null;
  address?: string | null;
  notes?: string | null;
  current_balance: number;
  current_balance_paise: number;
  credit_limit?: number | null;
  total_credit: number;
  total_repaid: number;
  is_active: boolean;
  created_at: string;
  updated_at: string;
  whatsapp_receipt?: WhatsAppReceiptOutcome | null;
}

export type StockStatus = 'in_stock' | 'low_stock' | 'out_of_stock' | 'flagged_low';

export type SupportedUnit = 'kg' | 'gram' | 'litre' | 'ml' | 'piece' | 'packet' | 'dozen';

export interface Product {
  id: string;
  shop_id: string;
  name: string;
  aliases?: string | null;
  category: string;
  unit: SupportedUnit;
  current_stock: number;
  current_stock_milli: number;
  min_stock_threshold: number;
  purchase_price: number;
  selling_price: number;
  manual_low_stock_flag: boolean;
  is_low_stock: boolean;
  stock_status: StockStatus;
  created_at: string;
  updated_at: string;
}

export interface StockMovement {
  id: string;
  product_id: string;
  product_name: string;
  movement_type: string;
  delta_quantity: number;
  previous_stock: number;
  new_stock: number;
  unit: string;
  reason?: string | null;
  created_at: string;
}

export interface TransactionItem {
  id: string;
  product_id?: string | null;
  product_name: string;
  quantity?: number | null;
  unit?: string | null;
  unit_price?: number | null;
  line_total?: number | null;
  stock_deducted: boolean;
}

export type TransactionType = 'credit_sale' | 'cash_sale' | 'repayment' | 'reversal' | 'purchase';

export interface Transaction {
  id: string;
  shop_id: string;
  customer_id?: string | null;
  customer_name?: string | null;
  transaction_type: TransactionType;
  amount: number;
  amount_paise: number;
  payment_mode: string;
  payment_status: string;
  description?: string | null;
  source: string;
  is_reversed: boolean;
  reversed_by_id?: string | null;
  reverses_transaction_id?: string | null;
  customer_balance_after?: number | null;
  items: TransactionItem[];
  created_at: string;
  whatsapp_receipt?: WhatsAppReceiptOutcome | null;
}

export interface Expense {
  id: string;
  shop_id: string;
  category: string;
  title: string;
  amount: number;
  amount_paise: number;
  payment_mode: string;
  notes?: string | null;
  source: string;
  created_at: string;
}

// 9 Mandatory Voice UI States from Section 9
export type VoiceUIState =
  | 'idle'
  | 'listening'
  | 'processing'
  | 'recognized'
  | 'needs_clarification'
  | 'awaiting_confirmation'
  | 'executing'
  | 'success'
  | 'error';

export type VoiceIntent =
  | 'credit_sale'
  | 'cash_sale'
  | 'repayment'
  | 'low_stock_alert'
  | 'stock_update'
  | 'bulk_stock_add'
  | 'update_stock_rates'
  | 'create_customer'
  | 'update_customer_phone'
  | 'expense'
  | 'query_sales'
  | 'query_customer_udhaar'
  | 'query_expenses'
  | 'query_low_stock'
  | 'draft_payment_reminder'
  | 'send_whatsapp_receipt'
  | 'open_excel_file'
  | 'undo_last_transaction'
  | 'switch_store_mode'
  | 'navigate_page';

export interface VoiceItemEntity {
  name: string;
  product_id?: string | null;
  quantity?: number | null;
  unit?: string | null;
  purchase_price?: number | null;
  selling_price?: number | null;
}

export interface VoiceConversationState {
  is_expecting_reply: boolean;
  pending_flow: 'awaiting_stock_rates' | 'awaiting_customer_phone' | 'awaiting_missing_amount' | 'awaiting_missing_customer' | null;
  listen_mode: 'normal' | 'phone_number' | 'bulk_rates';
  detected_language: string;
  prompt_text?: string | null;
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  pending_context: Record<string, any>;
}

export interface CandidateMatch {
  id: string;
  name: string;
  subtitle?: string | null;
}

export interface ParsedVoiceAction {
  action_id: string;
  intent: VoiceIntent;
  customer_name?: string | null;
  customer_id?: string | null;
  customer_candidates: CandidateMatch[];
  amount?: number | null;
  payment_mode: 'cash' | 'upi' | 'khata';
  product_name?: string | null;
  product_id?: string | null;
  quantity?: number | null;
  unit?: string | null;
  stock_operation?: 'set' | 'add' | 'subtract' | 'flag_low_stock' | null;
  expense_title?: string | null;
  expense_category?: string | null;
  items: VoiceItemEntity[];
  requires_confirmation: boolean;
  needs_clarification: boolean;
  clarification_question?: string | null;
  validation_errors: string[];
  summary_text: string;
  query_answer?: string | null;
  draft_message?: string | null;
}

export interface VoiceParseResponse {
  voice_command_id: string;
  raw_transcript: string;
  normalized_transcript: string;
  detected_language: string;
  provider_used: string;
  status: 'awaiting_confirmation' | 'needs_clarification' | 'ready_info';
  actions: ParsedVoiceAction[];
  overall_summary: string;
}

export interface ExecutedActionResult {
  action_id: string;
  intent: string;
  status: 'executed' | 'info' | 'skipped';
  title: string;
  detail: string;
  reference_id?: string | null;
  query_answer?: string | null;
  draft_message?: string | null;
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  client_action?: Record<string, any> | null;
  whatsapp_receipt?: WhatsAppReceiptOutcome | null;
}

export interface VoiceExecuteResponse {
  voice_command_id?: string | null;
  idempotency_key: string;
  executed_count: number;
  results: ExecutedActionResult[];
  summary_message: string;
  whatsapp_receipts?: WhatsAppReceiptOutcome[];
}

export interface DailyReport {
  date_range: {
    start_date: string;
    end_date: string;
  };
  metrics: {
    total_sales: number;
    cash_sales: number;
    credit_sales: number;
    payments_collected: number;
    expenses: number;
    purchases: number;
    net_cash_movement: number;
    total_outstanding_udhaar: number;
    low_stock_count: number;
    total_customers: number;
    customers_with_udhaar: number;
    total_products: number;
    transaction_count: number;
  };
  accounting_rules: {
    total_sales: string;
    cash_inflow: string;
    net_cash_movement: string;
  };
  low_stock_items: Product[];
  recent_transactions: Transaction[];
  top_udhaar_customers: {
    id: string;
    name: string;
    phone?: string | null;
    current_balance: number;
    credit_limit?: number | null;
  }[];
  recent_voice_commands: {
    id: string;
    raw_transcript: string;
    status: string;
    created_at: string;
  }[];
}
