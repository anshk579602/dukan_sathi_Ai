import axios, { type AxiosError, type InternalAxiosRequestConfig } from 'axios';
import type {
  AuthResponse,
  User,
  Shop,
  Customer,
  Product,
  StockMovement,
  Transaction,
  Expense,
  VoiceParseResponse,
  ParsedVoiceAction,
  VoiceExecuteResponse,
  VoiceConversationState,
  WhatsAppReceiptOutcome,
  DailyReport,
} from '../types/index';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000';

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 15000,
  headers: {
    'Content-Type': 'application/json',
  },
});

apiClient.interceptors.request.use((config: InternalAxiosRequestConfig) => {
  const token = localStorage.getItem('dukaansathi_token');
  const shopId = localStorage.getItem('dukaansathi_shop_id');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  if (shopId) {
    config.headers['X-Shop-Id'] = shopId;
  }
  return config;
});

export function extractErrorMessage(err: unknown): string {
  if (axios.isAxiosError(err)) {
    const axErr = err as AxiosError<{ detail?: string | { msg: string }[] }>;
    const detail = axErr.response?.data?.detail;
    if (typeof detail === 'string') return detail;
    if (Array.isArray(detail) && detail.length > 0) {
      return detail.map((d) => d.msg).join(', ');
    }
    if (axErr.message) return axErr.message;
  }
  if (err instanceof Error) return err.message;
  return 'Something went wrong. Please check your connection and try again.';
}

export const authApi = {
  register: async (payload: {
    full_name: string;
    phone: string;
    email?: string;
    password: string;
    shop_name: string;
    shop_category: string;
    preferred_language?: string;
    seed_demo_data?: boolean;
  }) => {
    const { data } = await apiClient.post<AuthResponse>('/auth/register', payload);
    return data;
  },
  login: async (payload: { phone_or_email: string; password: string }) => {
    const { data } = await apiClient.post<AuthResponse>('/auth/login', payload);
    return data;
  },
  launchDemo: async (mode: 'kirana' | 'sabzi' | 'cafe' = 'kirana') => {
    const { data } = await apiClient.post<AuthResponse>('/auth/demo', { mode });
    return data;
  },
  logout: async () => {
    await apiClient.post('/auth/logout');
  },
  me: async () => {
    const { data } = await apiClient.get<User>('/auth/me');
    return data;
  },
  createShop: async (payload: {
    name: string;
    category: string;
    phone?: string;
    address?: string;
    gst_number?: string;
    allow_overpayment?: boolean;
  }) => {
    const { data } = await apiClient.post<Shop>('/shops', payload);
    return data;
  },
  updateShop: async (payload: Partial<Shop>) => {
    const { data } = await apiClient.patch<Shop>('/shops/current', payload);
    return data;
  },
  seedDemo: async () => {
    const { data } = await apiClient.post<{ message: string }>('/shops/seed-demo');
    return data;
  },
  switchStoreMode: async (mode: 'kirana' | 'sabzi' | 'cafe') => {
    const { data } = await apiClient.post<{
      mode: string;
      shop_name: string;
      shop_category: string;
      message: string;
    }>('/shops/switch-mode', { mode });
    return data;
  },
};

export const customersApi = {
  list: async (params?: { search?: string; only_with_balance?: boolean }) => {
    const { data } = await apiClient.get<Customer[]>('/customers', { params });
    return data;
  },
  get: async (id: string) => {
    const { data } = await apiClient.get<Customer>(`/customers/${id}`);
    return data;
  },
  create: async (payload: {
    name: string;
    phone?: string;
    address?: string;
    notes?: string;
    credit_limit?: number | null;
    opening_balance?: number;
  }) => {
    const { data } = await apiClient.post<Customer>('/customers', payload);
    return data;
  },
  update: async (
    id: string,
    payload: {
      name?: string;
      phone?: string;
      address?: string;
      notes?: string;
      credit_limit?: number | null;
    }
  ) => {
    const { data } = await apiClient.patch<Customer>(`/customers/${id}`, payload);
    return data;
  },
  getLedger: async (id: string) => {
    const { data } = await apiClient.get<{ customer: Customer; transactions: Transaction[] }>(
      `/customers/${id}/ledger`
    );
    return data;
  },
  delete: async (id: string) => {
    const { data } = await apiClient.delete<{ message: string }>(`/customers/${id}`);
    return data;
  },
};

export const transactionsApi = {
  list: async (params?: {
    transaction_type?: string;
    customer_id?: string;
    start_date?: string;
    end_date?: string;
    search?: string;
  }) => {
    const { data } = await apiClient.get<Transaction[]>('/transactions', { params });
    return data;
  },
  create: async (payload: {
    transaction_type: 'credit_sale' | 'cash_sale' | 'repayment' | 'purchase';
    customer_id?: string | null;
    amount: number;
    payment_mode?: 'cash' | 'upi' | 'khata';
    description?: string;
    items?: {
      product_id?: string | null;
      name: string;
      quantity?: number | null;
      unit?: string | null;
      unit_price?: number | null;
    }[];
    idempotency_key?: string;
  }) => {
    const { data } = await apiClient.post<Transaction>('/transactions', payload);
    return data;
  },
  reverse: async (id: string, reason: string) => {
    const { data } = await apiClient.post<Transaction>(`/transactions/${id}/reverse`, {
      reason,
      idempotency_key: `rev-${id}-${Date.now()}`,
    });
    return data;
  },
  listExpenses: async (params?: { category?: string; start_date?: string; end_date?: string }) => {
    const { data } = await apiClient.get<Expense[]>('/expenses', { params });
    return data;
  },
  createExpense: async (payload: {
    category: string;
    title: string;
    amount: number;
    payment_mode: 'cash' | 'upi' | 'bank';
    notes?: string;
    idempotency_key?: string;
  }) => {
    const { data } = await apiClient.post<Expense>('/expenses', payload);
    return data;
  },
  deleteExpense: async (id: string) => {
    const { data } = await apiClient.delete<{ message: string }>(`/expenses/${id}`);
    return data;
  },
};

export const inventoryApi = {
  list: async (params?: { search?: string; category?: string; low_stock_only?: boolean }) => {
    const { data } = await apiClient.get<Product[]>('/products', { params });
    return data;
  },
  create: async (payload: {
    name: string;
    aliases?: string;
    category: string;
    unit: string;
    current_stock: number;
    min_stock_threshold: number;
    purchase_price: number;
    selling_price: number;
  }) => {
    const { data } = await apiClient.post<Product>('/products', payload);
    return data;
  },
  update: async (id: string, payload: Partial<Product>) => {
    const { data } = await apiClient.patch<Product>(`/products/${id}`, payload);
    return data;
  },
  adjustStock: async (
    id: string,
    payload: {
      operation: 'add' | 'subtract' | 'set' | 'flag_low_stock' | 'clear_low_stock';
      quantity?: number;
      unit?: string;
      reason?: string;
    }
  ) => {
    const { data } = await apiClient.post<Product>(`/products/${id}/stock-adjustment`, payload);
    return data;
  },
  movements: async (id: string) => {
    const { data } = await apiClient.get<StockMovement[]>(`/products/${id}/movements`);
    return data;
  },
  lowStock: async () => {
    const { data } = await apiClient.get<Product[]>('/inventory/low-stock');
    return data;
  },
  delete: async (id: string) => {
    const { data } = await apiClient.delete<{ message: string }>(`/products/${id}`);
    return data;
  },
};

export const voiceApi = {
  parse: async (transcript: string, language_hint = 'hinglish') => {
    const { data } = await apiClient.post<VoiceParseResponse>('/voice/parse', {
      transcript,
      language_hint,
    });
    return data;
  },
  clarify: async (voice_command_id: string, actions: ParsedVoiceAction[]) => {
    const { data } = await apiClient.post<VoiceParseResponse>('/voice/clarify', {
      voice_command_id,
      actions,
    });
    return data;
  },
  execute: async (payload: {
    voice_command_id?: string | null;
    idempotency_key: string;
    actions: ParsedVoiceAction[];
  }) => {
    const { data } = await apiClient.post<VoiceExecuteResponse>('/voice/execute', payload);
    return data;
  },
  directExecute: async (transcript: string, language_hint = 'en-IN') => {
    const { data } = await apiClient.post<{
      status: 'executed' | 'needs_clarification';
      parsed: VoiceParseResponse | null;
      executed: VoiceExecuteResponse | null;
      tts_message: string;
      conversation_state?: VoiceConversationState | null;
      whatsapp_receipts?: WhatsAppReceiptOutcome[];
    }>('/voice/direct', {
      transcript,
      language_hint,
    });
    return data;
  },
  resetSession: async () => {
    const { data } = await apiClient.post<{ cleared: boolean }>('/voice/session/reset');
    return data;
  },
  speakAloud: async (text: string) => {
    const { data } = await apiClient.post<{ spoken: boolean; text: string }>('/voice/speak', {
      text,
    });
    return data;
  },
  fetchTtsAudioBlob: async (text: string, elevenlabsApiKey?: string, voiceId?: string) => {
    const response = await apiClient.post(
      '/voice/tts-audio',
      {
        text,
        elevenlabs_api_key: elevenlabsApiKey || undefined,
        voice_id: voiceId || undefined,
      },
      { responseType: 'blob' }
    );
    const engine = (response.headers['x-tts-engine'] as string) || 'elevenlabs_or_neural';
    const blob = new Blob([response.data], { type: 'audio/mpeg' });
    return { blob, engine };
  },
  getElevenLabsConfig: async () => {
    const { data } = await apiClient.get<{
      has_api_key: boolean;
      masked_key: string;
      voice_id: string;
      model_id: string;
      neural_fallback_voice: string;
    }>('/voice/elevenlabs-config');
    return data;
  },
  saveElevenLabsConfig: async (api_key: string, voice_id?: string) => {
    const { data } = await apiClient.post<{
      has_api_key: boolean;
      masked_key: string;
      voice_id: string;
      model_id: string;
      neural_fallback_voice: string;
    }>('/voice/elevenlabs-config', { api_key, voice_id });
    return data;
  },
  history: async () => {
    const { data } = await apiClient.get<
      {
        id: string;
        raw_transcript: string;
        detected_language: string;
        status: string;
        actions: ParsedVoiceAction[];
        created_at: string;
      }[]
    >('/voice/history');
    return data;
  },
};

export const reportsApi = {
  daily: async (params?: { start_date?: string; end_date?: string }) => {
    const { data } = await apiClient.get<DailyReport>('/reports/daily', { params });
    return data;
  },
  sales: async (days = 7) => {
    const { data } = await apiClient.get<{
      days: number;
      series: {
        date: string;
        total_sales: number;
        cash_sales: number;
        credit_sales: number;
        payments_collected: number;
        expenses: number;
        net_cash: number;
      }[];
      totals: {
        total_sales: number;
        cash_sales: number;
        credit_sales: number;
        payments_collected: number;
        expenses: number;
      };
    }>('/reports/sales', { params: { days } });
    return data;
  },
  udhaar: async () => {
    const { data } = await apiClient.get<{
      total_outstanding_udhaar: number;
      total_credit_extended: number;
      total_repaid: number;
      recovery_rate_percent: number;
      customers_with_balance_count: number;
      customers: {
        id: string;
        name: string;
        phone?: string | null;
        current_balance: number;
        total_credit: number;
        total_repaid: number;
        credit_limit?: number | null;
        updated_at: string;
      }[];
    }>('/reports/udhaar');
    return data;
  },
  excelStatus: async () => {
    const { data } = await apiClient.get<{
      auto_sync_enabled: boolean;
      file_name: string;
      file_path: string;
      exists: boolean;
      size_kb: number;
      last_synced_at: string;
      sheets: string[];
    }>('/reports/excel-status');
    return data;
  },
  excelPreview: async () => {
    const { data } = await apiClient.get<{
      file_name: string;
      file_path: string;
      last_synced_at: string;
      size_kb: number;
      sheet_names: string[];
      sheets: Record<
        string,
        {
          headers: string[];
          rows: (string | number)[][];
          row_count: number;
        }
      >;
    }>('/reports/excel-preview');
    return data;
  },
  syncExcel: async () => {
    const { data } = await apiClient.post<{
      message: string;
      file_path: string;
      synced_at: string;
    }>('/reports/sync-excel');
    return data;
  },
  updateExcelRow: async (payload: {
    sheet: 'Customers_Khata' | 'Inventory_Stock';
    id: string;
    name?: string;
    phone?: string;
    balance?: number;
    notes?: string;
    stock?: number;
    purchase_price?: number;
    selling_price?: number;
  }) => {
    const { data } = await apiClient.patch<{
      message: string;
      file_path: string;
      synced_at: string;
      whatsapp_receipt?: WhatsAppReceiptOutcome | null;
    }>('/reports/excel-update-row', payload);
    return data;
  },
  openLiveExcel: async () => {
    const { data } = await apiClient.post<{
      opened: boolean;
      file_path: string;
      synced_at: string;
      message: string;
    }>('/reports/open-excel');
    return data;
  },
  openWhatsApp: async (phone: string, message: string) => {
    const cleanDigits = (phone || '').replace(/\D/g, '').slice(-10);
    const encoded = encodeURIComponent(message);
    const url =
      cleanDigits.length === 10
        ? `https://api.whatsapp.com/send?phone=91${cleanDigits}&text=${encoded}`
        : `https://api.whatsapp.com/send?text=${encoded}`;

    const win = window.open(url, '_blank', 'noopener,noreferrer');
    if (!win) {
      // Fallback to backend OS shell launch if browser popup blocker intercepted window.open
      await apiClient.post('/reports/open-whatsapp', { phone: cleanDigits, message });
    }
    return url;
  },
  sendWhatsAppReceiptDocument: async (payload: {
    customer_name: string;
    customer_phone?: string;
    receipt_type: string;
    amount: number;
    total_credit: number;
    total_repaid: number;
    current_balance: number;
    description?: string;
    receipt_id?: string;
    receipt_filename?: string;
    caption?: string;
    open_whatsapp?: boolean;
    copy_to_clipboard?: boolean;
    skipNativeShare?: boolean;
  }) => {
    const response = await apiClient.post('/reports/receipt-pdf', payload, {
      responseType: 'blob',
    });

    const contentDisp = String(response.headers?.['content-disposition'] || '');
    const headerNameMatch = contentDisp.match(/filename="?([^";]+)"?/i);
    const safeName = (payload.customer_name || 'Customer').replace(/[^a-zA-Z0-9]/g, '_');
    const fileName =
      headerNameMatch?.[1] ||
      payload.receipt_filename ||
      `DukaanSathi_Receipt_${safeName}.pdf`;

    const pdfBlob =
      response.data instanceof Blob
        ? response.data.type === 'application/pdf'
          ? response.data
          : new Blob([response.data], { type: 'application/pdf' })
        : new Blob([response.data], { type: 'application/pdf' });

    if (!pdfBlob || pdfBlob.size === 0) {
      throw new Error('Server returned an empty PDF receipt.');
    }

    const pdfFile = new File([pdfBlob], fileName, { type: 'application/pdf' });
    const canNativeShare =
      typeof navigator !== 'undefined' &&
      typeof navigator.canShare === 'function' &&
      (() => {
        try {
          return navigator.canShare({ files: [pdfFile] });
        } catch {
          return false;
        }
      })();

    const clipboardCopied = String(response.headers?.['x-pdf-clipboard-copied'] || '') === 'true';
    const attachmentMethod = String(response.headers?.['x-pdf-attachment-method'] || 'pdf_downloaded');

    // 1. Try native Web Share API with PDF file attachment ONLY when invoked from a user gesture (!skipNativeShare)
    if (!payload.skipNativeShare && canNativeShare && typeof navigator.share === 'function') {
      try {
        await navigator.share({
          title: `DukaanSathi Receipt — ${payload.customer_name}`,
          text: payload.caption || `Official Receipt for ${payload.customer_name}`,
          files: [pdfFile],
        });
        return {
          fileName,
          pdfBlob,
          pdfFile,
          downloaded: false,
          sharedNatively: true,
          canNativeShare,
          clipboardCopied,
          attachmentMethod,
        };
      } catch {
        // Fall through to guaranteed local browser PDF download
      }
    }

    // 2. Always trigger a real local browser PDF download (<a download="...">)
    triggerBlobFileDownload(pdfBlob, fileName);

    return {
      fileName,
      pdfBlob,
      pdfFile,
      downloaded: true,
      sharedNatively: false,
      canNativeShare,
      clipboardCopied,
      attachmentMethod,
    };
  },
  downloadExcel: async () => {
    const response = await apiClient.get('/reports/export-excel', {
      responseType: 'blob',
    });
    const blob = new Blob([response.data], {
      type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    });
    const url = window.URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    const today = new Date().toISOString().slice(0, 10);
    link.setAttribute('download', `dukaansathi_store_data_${today}.xlsx`);
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.URL.revokeObjectURL(url);
  },
  importExcel: async (file: File) => {
    const formData = new FormData();
    formData.append('file', file);
    const { data } = await apiClient.post<{
      added_customers: number;
      added_products: number;
      excel_file_path: string;
      synced_at: string;
    }>('/reports/import-excel', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    });
    return data;
  },
};

export function triggerBlobFileDownload(blob: Blob, fileName: string): void {
  const url = window.URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.setAttribute('download', fileName);
  link.style.display = 'none';
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.setTimeout(() => {
    try {
      window.URL.revokeObjectURL(url);
    } catch {
      // ignore
    }
  }, 1500);
}

/**
 * Uniform handler for automatic WhatsApp receipt & missing-number top alerts
 * across Voice, Customers, Udhaar Ledger, Transactions, and Live Excel views.
 *
 * Guarantees:
 *  - Missing phone -> Prominent localized top alert banner (never crashes khata update).
 *  - Saved 10-digit phone -> ALWAYS downloads the receipt PDF locally (zero silent failures),
 *    shows a clear visible top status banner with WhatsApp + PDF + clipboard state, and
 *    provides immediate one-click Share PDF (Web Share API), Re-Download PDF, and
 *    Copy PDF & Open WhatsApp actions.
 */
export async function handleWhatsAppReceiptOutcome(
  outcome: WhatsAppReceiptOutcome | null | undefined,
  callbacks: {
    showToast: (type: 'success' | 'error' | 'warning' | 'info', title: string, message?: string) => void;
    showTopAlert: (alert: {
      type: 'warning' | 'error' | 'info' | 'success';
      title: string;
      message: string;
      customerId?: string | null;
      customerName?: string | null;
      actions?: {
        label: string;
        onClick: () => void;
        variant?: 'primary' | 'secondary';
        testId?: string;
      }[];
      durationMs?: number;
    }) => void;
    dismissTopAlert?: () => void;
  },
  options?: { triggerBrowserPdfDownload?: boolean }
): Promise<void> {
  if (!outcome) return;

  if (outcome.status === 'missing_phone') {
    callbacks.showTopAlert({
      type: 'warning',
      title: outcome.alert_title || `Mobile Number Not Saved — ${outcome.customer_name}`,
      message:
        outcome.alert_message ||
        `${outcome.customer_name} ka mobile number save nahi hai, isliye WhatsApp receipt nahi bheji ja saki.`,
      customerId: outcome.customer_id,
      customerName: outcome.customer_name,
    });
    return;
  }

  if (outcome.status !== 'triggered') return;

  callbacks.dismissTopAlert?.();
  const baseFileName = outcome.receipt_filename || `DukaanSathi_Receipt_${outcome.customer_name}.pdf`;
  const delivery = outcome.delivery_status || outcome.attachment_method || 'pdf_downloaded';
  const isCloudSent = delivery === 'whatsapp_cloud_api';
  let isClipboardReady = Boolean(outcome.clipboard_copied || delivery === 'attached_to_clipboard');

  const pdfPayload = {
    customer_name: outcome.customer_name,
    customer_phone: outcome.customer_phone || '',
    receipt_type: 'Official Digital Khata Receipt',
    amount: outcome.amount,
    total_credit: outcome.total_credit,
    total_repaid: outcome.total_repaid,
    current_balance: outcome.current_balance,
    description: outcome.description || undefined,
    receipt_id: outcome.receipt_id || undefined,
    receipt_filename: baseFileName,
    caption: outcome.message || undefined,
    open_whatsapp: false,
    ...(!isCloudSent && !isClipboardReady ? { copy_to_clipboard: true } : {}),
    skipNativeShare: true,
  };

  const shouldDownload =
    options?.triggerBrowserPdfDownload !== false &&
    typeof reportsApi.sendWhatsAppReceiptDocument === 'function';

  let downloadedFileName = baseFileName;
  let downloadedBlob: Blob | null = null;
  let downloadedFile: File | null = null;
  let canNativeShare = false;

  if (shouldDownload) {
    try {
      const dlRes = await reportsApi.sendWhatsAppReceiptDocument(pdfPayload);
      downloadedFileName = dlRes.fileName || baseFileName;
      downloadedBlob = dlRes.pdfBlob || null;
      downloadedFile = dlRes.pdfFile || null;
      canNativeShare = Boolean(dlRes.canNativeShare);
      if (dlRes.clipboardCopied) {
        isClipboardReady = true;
      }
    } catch (err) {
      const errMsg = extractErrorMessage(err);
      callbacks.showToast(
        'error',
        `PDF Receipt Download Failed (${outcome.customer_name})`,
        `WhatsApp text was prepared, but downloading ${baseFileName} failed: ${errMsg}`
      );
      callbacks.showTopAlert({
        type: 'error',
        title: `PDF Receipt Download Failed — ${outcome.customer_name}`,
        message: `WhatsApp message was prepared for ${outcome.customer_phone || 'customer'}, but ${baseFileName} could not be downloaded (${errMsg}). Click Retry below.`,
        customerId: outcome.customer_id,
        customerName: outcome.customer_name,
        actions: [
          {
            label: 'Retry Download PDF',
            variant: 'primary',
            testId: 'receipt-retry-download-btn',
            onClick: () => {
              void handleWhatsAppReceiptOutcome(outcome, callbacks, { triggerBrowserPdfDownload: true });
            },
          },
        ],
      });
      return;
    }
  }

  const bannerTitle = isCloudSent
    ? `WhatsApp PDF Sent & Downloaded — ${outcome.customer_name}`
    : isClipboardReady
    ? `WhatsApp Ready + PDF Downloaded & Copied — ${outcome.customer_name}`
    : `WhatsApp Ready + PDF Downloaded — ${outcome.customer_name}`;

  const bannerMessage = isCloudSent
    ? `PDF receipt (${downloadedFileName}) was delivered via WhatsApp Cloud API to +91 ${outcome.customer_phone} and saved to your downloads.`
    : isClipboardReady
    ? `WhatsApp opened for +91 ${outcome.customer_phone}. ${downloadedFileName} is downloaded locally AND copied to your clipboard — press Ctrl+V in WhatsApp to attach!`
    : `WhatsApp prepared for +91 ${outcome.customer_phone}. ${downloadedFileName} is downloaded locally — attach it in WhatsApp or use Share PDF below.`;

  const bannerActions: {
    label: string;
    onClick: () => void;
    variant?: 'primary' | 'secondary';
    testId?: string;
  }[] = [];

  if (canNativeShare && downloadedFile && typeof navigator !== 'undefined' && typeof navigator.share === 'function') {
    const fileToShare = downloadedFile;
    bannerActions.push({
      label: 'Share PDF',
      variant: 'primary',
      testId: 'receipt-web-share-btn',
      onClick: () => {
        void navigator
          .share({
            title: `DukaanSathi Receipt — ${outcome.customer_name}`,
            text: outcome.message || `Official Receipt for ${outcome.customer_name}`,
            files: [fileToShare],
          })
          .catch((shareErr) => {
            if ((shareErr as Error)?.name !== 'AbortError') {
              callbacks.showToast('warning', 'Native Share Unavailable', 'Attach the downloaded PDF file in WhatsApp.');
            }
          });
      },
    });
  }

  bannerActions.push({
    label: 'Download PDF',
    variant: bannerActions.length === 0 ? 'primary' : 'secondary',
    testId: 'receipt-redownload-btn',
    onClick: () => {
      if (downloadedBlob) {
        triggerBlobFileDownload(downloadedBlob, downloadedFileName);
        callbacks.showToast('success', 'PDF Downloaded', `Saved ${downloadedFileName}`);
      } else {
        void reportsApi.sendWhatsAppReceiptDocument(pdfPayload).catch((err) => {
          callbacks.showToast('error', 'PDF Download Failed', extractErrorMessage(err));
        });
      }
    },
  });

  if (!isCloudSent) {
    bannerActions.push({
      label: 'Copy PDF & Open WhatsApp',
      variant: 'secondary',
      testId: 'receipt-copy-open-whatsapp-btn',
      onClick: () => {
        void reportsApi
          .sendWhatsAppReceiptDocument({ ...pdfPayload, open_whatsapp: true, skipNativeShare: true })
          .then((res) => {
            callbacks.showToast(
              'success',
              res.clipboardCopied ? 'PDF Copied to Clipboard!' : 'WhatsApp Opened',
              res.clipboardCopied
                ? `Press Ctrl+V inside WhatsApp chat for ${outcome.customer_name} to attach ${res.fileName}.`
                : `Attach ${res.fileName} from your Downloads folder.`
            );
          })
          .catch(() => {
            if (outcome.whatsapp_url) {
              window.open(outcome.whatsapp_url, '_blank', 'noopener,noreferrer');
            }
          });
      },
    });
  }

  callbacks.showToast('success', bannerTitle, bannerMessage);
  callbacks.showTopAlert({
    type: 'success',
    title: bannerTitle,
    message: bannerMessage,
    customerId: outcome.customer_id,
    customerName: outcome.customer_name,
    actions: bannerActions,
    durationMs: 15000,
  });
}
