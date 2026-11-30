import React from 'react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { AuthProvider } from '../context/AuthContext';
import { ToastProvider } from '../context/ToastContext';
import { VoiceAssistantPanel } from '../components/voice/VoiceAssistantPanel';
import { MetricCard, StockStatusBadge, formatINR } from '../components/ui/CommonUI';
import { IntroSplash } from '../components/ui/IntroSplash';
import { extractLivePhoneDigits, formatExactNumber, isValidIndianMobile } from '../utils/numberParser';
import { getQuickActionChips, getDynamicVoiceGuide } from '../utils/shopVoiceSuggestions';
import type { Shop } from '../types';
import * as apiModule from '../services/api';

vi.mock('../services/api', async () => {
  const actual = await vi.importActual<typeof import('../services/api')>('../services/api');
  return {
    ...actual,
    customersApi: {
      ...actual.customersApi,
      list: vi.fn().mockResolvedValue([
        { id: 'c1', name: 'Ramesh', current_balance: 100 },
        { id: 'c2', name: 'Aman', current_balance: 300 },
      ]),
    },
    inventoryApi: {
      ...actual.inventoryApi,
      list: vi.fn().mockResolvedValue([
        { id: 'p1', name: 'Pyaj', unit: 'kg', current_stock: 12 },
      ]),
    },
    voiceApi: {
      parse: vi.fn(),
      clarify: vi.fn(),
      execute: vi.fn(),
      directExecute: vi.fn(),
      resetSession: vi.fn().mockResolvedValue({ cleared: true }),
      history: vi.fn().mockResolvedValue([]),
    },
  };
});

function renderWithProviders(ui: React.ReactElement) {
  const qc = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={qc}>
      <ToastProvider>
        <AuthProvider>{ui}</AuthProvider>
      </ToastProvider>
    </QueryClientProvider>
  );
}

describe('DukaanSathi AI — Frontend Component, Exact Numbers, Isolation & Voice State Tests', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('formats exact non-round INR currency, exact numbers, and spoken phone digits properly', () => {
    expect(formatINR(250)).toContain('250');
    expect(formatINR(145.5)).toContain('145.5');
    expect(formatINR(230)).toContain('230');
    expect(formatExactNumber(165)).toBe('165');
    expect(formatExactNumber(99.75)).toBe('99.75');
    expect(extractLivePhoneDigits('98765 four three two one zero')).toBe('9876543210');
    expect(extractLivePhoneDigits('nau aath double saat 654321')).toBe('9877654321');

    render(
      <div>
        <MetricCard label="Today Sales" value="₹1,250" icon={<span>₹</span>} tone="green" />
        <StockStatusBadge status="flagged_low" manualFlag={true} />
      </div>
    );
    expect(screen.getByText('Today Sales')).toBeInTheDocument();
    expect(screen.getByText('₹1,250')).toBeInTheDocument();
    expect(screen.getByText('Voice Low-Stock Alert')).toBeInTheDocument();
  });

  it('never injects fake hardcoded customer chips or Switch Store Mode into fresh real shop accounts', () => {
    const freshCafeShop: Shop = {
      id: 'shop-cafe-1',
      name: 'Moonlight Cafe',
      category: 'Tea Stall & Cafe',
      owner_user_id: 'u1',
      currency: 'INR',
      allow_overpayment: false,
      is_demo: false,
      created_at: new Date().toISOString(),
    };

    const chips = getQuickActionChips({ shop: freshCafeShop, customers: [], products: [] });
    const labels = chips.map((c) => c.label).join(' ');
    expect(labels).not.toContain('Rahul +₹60');
    expect(labels).not.toContain('Vikash -₹100');
    expect(labels).not.toContain('Ramesh');

    // Starter templates for fresh shops must NOT auto-execute mutating commands
    const templateChips = chips.filter((c) => c.tone === 'template');
    expect(templateChips.length).toBeGreaterThan(0);
    for (const tc of templateChips) {
      expect(tc.executeDirectly).toBe(false);
    }

    const guide = getDynamicVoiceGuide({ shop: freshCafeShop, customers: [], products: [] });
    const guideText = guide.map((g) => `${g.title} ${g.example}`).join(' ');
    expect(guideText).not.toContain('Switch Store Mode');
    expect(guideText).not.toContain('Ramesh');
  });

  it('transitions Voice Assistant through Idle -> Processing -> Awaiting Confirmation -> Executed Success', async () => {
    const mockedParse = vi.mocked(apiModule.voiceApi.parse);
    const mockedExecute = vi.mocked(apiModule.voiceApi.execute);

    mockedParse.mockResolvedValueOnce({
      voice_command_id: 'vcmd-123',
      raw_transcript:
        'Ramesh ke khaate mein 250 rupaye chini aur dal ke likh do, Aman ne aaj 100 rupaye udhaar wapas diye, aur pyaj ka stock kam hai.',
      normalized_transcript:
        'Ramesh ke khaate mein 250 rupaye chini aur dal ke likh do, Aman ne aaj 100 rupaye udhaar wapas diye, aur pyaj ka stock kam hai.',
      detected_language: 'hinglish',
      provider_used: 'dukaansathi-nlp-engine',
      status: 'awaiting_confirmation',
      overall_summary: 'Detected 3 actions',
      actions: [
        {
          action_id: 'a1',
          intent: 'credit_sale',
          customer_name: 'Ramesh',
          customer_id: 'c1',
          customer_candidates: [],
          amount: 250,
          payment_mode: 'khata',
          items: [
            { name: 'chini', quantity: null, unit: null },
            { name: 'dal', quantity: null, unit: null },
          ],
          requires_confirmation: true,
          needs_clarification: false,
          validation_errors: [],
          summary_text: 'Udhaar ₹250 to Ramesh',
        },
        {
          action_id: 'a2',
          intent: 'repayment',
          customer_name: 'Aman',
          customer_id: 'c2',
          customer_candidates: [],
          amount: 100,
          payment_mode: 'cash',
          items: [],
          requires_confirmation: true,
          needs_clarification: false,
          validation_errors: [],
          summary_text: 'Repayment ₹100 from Aman',
        },
        {
          action_id: 'a3',
          intent: 'low_stock_alert',
          product_name: 'Pyaj',
          product_id: 'p1',
          customer_candidates: [],
          payment_mode: 'cash',
          items: [],
          requires_confirmation: false,
          needs_clarification: false,
          validation_errors: [],
          summary_text: 'Low stock alert Pyaj',
        },
      ],
    });

    mockedExecute.mockResolvedValueOnce({
      voice_command_id: 'vcmd-123',
      idempotency_key: 'idem-123',
      executed_count: 3,
      summary_message: 'Successfully processed 3 action(s) (3 database update(s)).',
      results: [
        {
          action_id: 'a1',
          intent: 'credit_sale',
          status: 'executed',
          title: 'Udhaar Added: Ramesh (+₹250)',
          detail: 'New balance: ₹350',
        },
        {
          action_id: 'a2',
          intent: 'repayment',
          status: 'executed',
          title: 'Repayment Received: Aman (-₹100)',
          detail: 'Remaining balance: ₹200',
        },
        {
          action_id: 'a3',
          intent: 'low_stock_alert',
          status: 'executed',
          title: 'Low-Stock Flagged: Pyaj',
          detail: 'Marked low stock',
        },
      ],
    });

    renderWithProviders(<VoiceAssistantPanel />);

    expect(screen.getByTestId('voice-state-banner')).toHaveTextContent(/Idle/i);

    const input = screen.getByTestId('voice-transcript-input');
    fireEvent.change(input, {
      target: {
        value:
          'Ramesh ke khaate mein 250 rupaye chini aur dal ke likh do, Aman ne aaj 100 rupaye udhaar wapas diye, aur pyaj ka stock kam hai.',
      },
    });
    fireEvent.click(screen.getByTestId('voice-parse-button'));

    await waitFor(() => {
      expect(screen.getByTestId('voice-preview-panel')).toBeInTheDocument();
    });
    expect(screen.getByTestId('voice-action-card-0')).toHaveTextContent('Ramesh');
    expect(screen.getByTestId('voice-action-card-1')).toHaveTextContent('Aman');
    expect(screen.getByTestId('voice-action-card-2')).toHaveTextContent('Pyaj');

    await waitFor(() => {
      expect(screen.getByTestId('voice-confirm-execute-button')).not.toBeDisabled();
    });
    fireEvent.click(screen.getByTestId('voice-confirm-execute-button'));

    await waitFor(() => {
      expect(screen.getByTestId('voice-success-summary')).toBeInTheDocument();
    });
    expect(screen.getByTestId('voice-success-summary')).toHaveTextContent(
      'Udhaar Added: Ramesh (+₹250)'
    );
  });

  it('displays prominent top-of-screen alert and multi-turn phone follow-up when customer phone is missing', async () => {
    const mockedDirect = vi.mocked(apiModule.voiceApi.directExecute);
    mockedDirect.mockResolvedValueOnce({
      status: 'executed',
      parsed: null,
      tts_message:
        'Ramesh ka khata ban gaya aur ₹50 (Bhindi) jod diya gaya hai. Kripya Ramesh ka 10-digit mobile number batayein.',
      conversation_state: {
        is_expecting_reply: true,
        pending_flow: 'awaiting_customer_phone',
        listen_mode: 'phone_number',
        detected_language: 'hinglish',
        prompt_text:
          'Ramesh ka khata ban gaya aur ₹50 (Bhindi) jod diya gaya hai. Kripya Ramesh ka 10-digit mobile number batayein.',
        pending_context: { customer_id: 'c-new', customer_name: 'Ramesh', collected_digits: '' },
      },
      whatsapp_receipts: [
        {
          status: 'missing_phone',
          customer_id: 'c-new',
          customer_name: 'Ramesh',
          amount: 50,
          total_credit: 50,
          total_repaid: 0,
          current_balance: 50,
          language: 'hinglish',
          alert_title: 'Mobile Number Saved Nahi Hai — Ramesh',
          alert_message:
            'Ramesh ka mobile number save nahi hai, isliye WhatsApp par message aur receipt nahi bheji ja saki.',
        },
      ],
      executed: {
        idempotency_key: 'direct-1',
        executed_count: 1,
        summary_message: 'Executed',
        results: [
          {
            action_id: 'act-1',
            intent: 'credit_sale',
            status: 'executed',
            title: 'Udhaar Added: Ramesh (+₹50)',
            detail: 'Recorded ₹50 credit sale (Bhindi). New balance: ₹50.',
          },
        ],
      },
    });

    renderWithProviders(<VoiceAssistantPanel />);

    const input = screen.getByTestId('voice-transcript-input');
    fireEvent.change(input, {
      target: { value: 'Ramesh ka khata banao or usme 50 rupee bhindi ke jod do' },
    });
    fireEvent.click(screen.getByTestId('voice-direct-submit-button'));

    await waitFor(() => {
      expect(screen.getByTestId('top-alert-banner')).toBeInTheDocument();
    });
    expect(screen.getByTestId('top-alert-banner')).toHaveTextContent(
      'Mobile Number Saved Nahi Hai — Ramesh'
    );
    expect(screen.getByTestId('voice-followup-card')).toBeInTheDocument();
    expect(screen.getByTestId('skip-customer-phone-button')).toBeInTheDocument();
  });

  it('handles API error gracefully without showing false success', async () => {
    const mockedParse = vi.mocked(apiModule.voiceApi.parse);
    mockedParse.mockRejectedValueOnce(new Error('Network timeout while contacting parser'));

    renderWithProviders(<VoiceAssistantPanel />);
    const input = screen.getByTestId('voice-transcript-input');
    fireEvent.change(input, { target: { value: 'Ramesh ko 250 udhaar' } });
    fireEvent.click(screen.getByTestId('voice-parse-button'));

    await waitFor(() => {
      expect(screen.getByTestId('voice-error-box')).toBeInTheDocument();
    });
    expect(screen.getByTestId('voice-error-box')).toHaveTextContent(
      'Network timeout while contacting parser'
    );
    expect(screen.queryByTestId('voice-success-summary')).not.toBeInTheDocument();
  });

  it('renders DukaanSathi AI intro splash screen with logo and tagline and dismisses cleanly via Skip', async () => {
    const onComplete = vi.fn();
    render(<IntroSplash onComplete={onComplete} durationMs={8000} />);

    expect(screen.getByTestId('intro-splash')).toBeInTheDocument();
    expect(screen.getByAltText('DukaanSathi AI Logo')).toHaveAttribute('src', '/dukaansathi_logo.jpg');
    expect(screen.getByText(/Bolkar hisaab, bina rukawat dukaan/i)).toBeInTheDocument();

    fireEvent.click(screen.getByTestId('intro-splash-skip'));
    await waitFor(
      () => {
        expect(onComplete).toHaveBeenCalledTimes(1);
      },
      { timeout: 1500 }
    );
  });

  it('always downloads PDF receipt locally and displays visible status banner with Share, Download & WhatsApp actions', async () => {
    const showToast = vi.fn();
    const showTopAlert = vi.fn();
    const dismissTopAlert = vi.fn();
    const mockPdfBlob = new Blob(['%PDF-1.4 mock receipt'], { type: 'application/pdf' });
    const mockPdfFile = new File([mockPdfBlob], 'DukaanSathi_Receipt_Rajesh_tx1.pdf', {
      type: 'application/pdf',
    });

    const shareMock = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, 'share', {
      value: shareMock,
      configurable: true,
      writable: true,
    });

    const sendDocSpy = vi
      .spyOn(apiModule.reportsApi, 'sendWhatsAppReceiptDocument')
      .mockResolvedValue({
        fileName: 'DukaanSathi_Receipt_Rajesh_tx1.pdf',
        pdfBlob: mockPdfBlob,
        pdfFile: mockPdfFile,
        downloaded: true,
        sharedNatively: false,
        canNativeShare: true,
        clipboardCopied: true,
        attachmentMethod: 'attached_to_clipboard',
      });

    await apiModule.handleWhatsAppReceiptOutcome(
      {
        status: 'triggered',
        customer_id: 'c-rajesh',
        customer_name: 'Rajesh',
        customer_phone: '9811223344',
        whatsapp_url: 'https://web.whatsapp.com/send?phone=919811223344',
        receipt_filename: 'DukaanSathi_Receipt_Rajesh_tx1.pdf',
        pdf_generated: true,
        pdf_size_bytes: 1200,
        clipboard_copied: true,
        pdf_attached: true,
        delivery_status: 'attached_to_clipboard',
        attachment_method: 'attached_to_clipboard',
        amount: 50,
        total_credit: 50,
        total_repaid: 0,
        current_balance: 50,
        description: 'Bhindi',
        language: 'hinglish',
      },
      { showToast, showTopAlert, dismissTopAlert },
      { triggerBrowserPdfDownload: true }
    );

    expect(dismissTopAlert).toHaveBeenCalledTimes(1);
    // Regression guarantee: ALWAYS triggers real local PDF download even when clipboard copy succeeded!
    expect(sendDocSpy).toHaveBeenCalledTimes(1);
    expect(sendDocSpy).toHaveBeenCalledWith(
      expect.objectContaining({
        customer_name: 'Rajesh',
        amount: 50,
        open_whatsapp: false,
        skipNativeShare: true,
      })
    );
    expect(showToast).toHaveBeenCalledWith(
      'success',
      'WhatsApp Ready + PDF Downloaded & Copied — Rajesh',
      expect.stringContaining('downloaded locally AND copied to your clipboard')
    );
    expect(showTopAlert).toHaveBeenCalledTimes(1);
    const alertArg = showTopAlert.mock.calls[0][0];
    expect(alertArg.type).toBe('success');
    const actionLabels = (alertArg.actions || []).map((a: { label: string }) => a.label);
    expect(actionLabels).toContain('Share PDF');
    expect(actionLabels).toContain('Download PDF');
    expect(actionLabels).toContain('Copy PDF & Open WhatsApp');

    // Triggering the Share PDF action invokes navigator.share with the PDF File attached
    const shareAction = alertArg.actions.find((a: { label: string }) => a.label === 'Share PDF');
    shareAction.onClick();
    expect(shareMock).toHaveBeenCalledWith(
      expect.objectContaining({
        files: [mockPdfFile],
      })
    );

    sendDocSpy.mockRestore();
  });

  it('requests clipboard attachment fallback when initial clipboard_copied is false and promotes copied banner', async () => {
    const showToast = vi.fn();
    const showTopAlert = vi.fn();
    const dismissTopAlert = vi.fn();
    const mockPdfBlob = new Blob(['%PDF-1.4\n%mock'], { type: 'application/pdf' });
    const mockPdfFile = new File([mockPdfBlob], 'DukaanSathi_Receipt_Suhani_tx250.pdf', {
      type: 'application/pdf',
    });

    const sendDocSpy = vi
      .spyOn(apiModule.reportsApi, 'sendWhatsAppReceiptDocument')
      .mockResolvedValue({
        fileName: 'DukaanSathi_Receipt_Suhani_tx250.pdf',
        pdfBlob: mockPdfBlob,
        pdfFile: mockPdfFile,
        downloaded: true,
        sharedNatively: false,
        canNativeShare: false,
        clipboardCopied: true,
        attachmentMethod: 'attached_to_clipboard',
      });

    await apiModule.handleWhatsAppReceiptOutcome(
      {
        status: 'triggered',
        customer_id: 'c-suhani',
        customer_name: 'Suhani',
        customer_phone: '9812345678',
        receipt_filename: 'DukaanSathi_Receipt_Suhani_tx250.pdf',
        pdf_generated: true,
        clipboard_copied: false,
        delivery_status: 'pdf_downloaded',
        amount: 250,
        total_credit: 500,
        total_repaid: 250,
        current_balance: 250,
        language: 'hinglish',
      },
      { showToast, showTopAlert, dismissTopAlert },
      { triggerBrowserPdfDownload: true }
    );

    expect(sendDocSpy).toHaveBeenCalledWith(
      expect.objectContaining({
        customer_name: 'Suhani',
        amount: 250,
        open_whatsapp: false,
        copy_to_clipboard: true,
        skipNativeShare: true,
      })
    );
    expect(showToast).toHaveBeenCalledWith(
      'success',
      'WhatsApp Ready + PDF Downloaded & Copied — Suhani',
      expect.stringContaining('downloaded locally AND copied to your clipboard')
    );

    sendDocSpy.mockRestore();
  });

  it('never silently swallows PDF download errors and shows an explicit error toast and retry banner', async () => {
    const showToast = vi.fn();
    const showTopAlert = vi.fn();
    const dismissTopAlert = vi.fn();

    const sendDocSpy = vi
      .spyOn(apiModule.reportsApi, 'sendWhatsAppReceiptDocument')
      .mockRejectedValue(new Error('Receipt endpoint unavailable'));

    await apiModule.handleWhatsAppReceiptOutcome(
      {
        status: 'triggered',
        customer_id: 'c-ramesh',
        customer_name: 'Ramesh',
        customer_phone: '9876543210',
        receipt_filename: 'DukaanSathi_Receipt_Ramesh_tx50.pdf',
        pdf_generated: true,
        delivery_status: 'pdf_downloaded',
        amount: 50,
        total_credit: 50,
        total_repaid: 0,
        current_balance: 50,
        language: 'hinglish',
      },
      { showToast, showTopAlert, dismissTopAlert },
      { triggerBrowserPdfDownload: true }
    );

    expect(showToast).toHaveBeenCalledWith(
      'error',
      'PDF Receipt Download Failed (Ramesh)',
      expect.stringContaining('Receipt endpoint unavailable')
    );
    expect(showTopAlert).toHaveBeenCalledWith(
      expect.objectContaining({
        type: 'error',
        title: 'PDF Receipt Download Failed — Ramesh',
      })
    );
    const alertArg = showTopAlert.mock.calls[0][0];
    expect(alertArg.actions.some((a: { label: string }) => a.label === 'Retry Download PDF')).toBe(
      true
    );

    sendDocSpy.mockRestore();
  });

  it('extracts Hindi/Devanagari phone digits safely and renders structured Result Card with Instant Undo', async () => {
    // 1. Hindi/Devanagari/double/triple digit extraction + verb/homophone safety
    expect(extractLivePhoneDigits('नौ आठ सात छह पाँच चार तीन दो एक शून्य')).toBe('9876543210');
    expect(extractLivePhoneDigits('likh do 98 triple 7 65432')).toBe('9877765432');
    expect(extractLivePhoneDigits('for Ramesh 9876543210')).toBe('9876543210');
    expect(isValidIndianMobile('9876543210')).toBe(true);
    expect(isValidIndianMobile('1234567890')).toBe(false);

    // 2. Result card displays Customer, Action Type, Exact Amount, Phone Status, and triggers Instant Undo
    const mockedDirect = vi.mocked(apiModule.voiceApi.directExecute);
    const reverseSpy = vi.spyOn(apiModule.transactionsApi, 'reverse').mockResolvedValue({
      id: 'rev-tx-1',
      shop_id: 's1',
      transaction_type: 'reversal',
      amount: 200,
      amount_paise: 20000,
      payment_mode: 'cash',
      payment_status: 'completed',
      source: 'voice',
      is_reversed: false,
      items: [],
      created_at: new Date().toISOString(),
    });

    mockedDirect.mockResolvedValueOnce({
      status: 'executed',
      parsed: null,
      tts_message: 'Suhani ₹200 jama ho gaya.',
      conversation_state: {
        is_expecting_reply: false,
        pending_flow: null,
        listen_mode: 'normal',
        detected_language: 'hinglish',
        pending_context: {},
      },
      whatsapp_receipts: [],
      executed: {
        idempotency_key: 'direct-repay-200',
        executed_count: 1,
        summary_message: 'Executed repayment',
        results: [
          {
            action_id: 'act-repay-1',
            intent: 'repayment',
            status: 'executed',
            title: 'Repayment Received: Suhani (-₹200)',
            detail: 'Deducted ₹200 (CASH) from Suhani balance. Remaining balance: ₹300.',
            reference_id: 'tx-suhani-200',
            client_action: {
              type: 'khata_updated',
              customer_id: 'c-suhani',
              customer_name: 'Suhani',
              customer_phone: '9810001122',
              has_phone: true,
              phone_status: 'saved',
              amount: 200,
            },
          },
        ],
      },
    });

    renderWithProviders(<VoiceAssistantPanel />);

    const input = screen.getByTestId('voice-transcript-input');
    fireEvent.change(input, {
      target: { value: 'Suhani ke khate mein se 200 kaat do' },
    });
    fireEvent.click(screen.getByTestId('voice-direct-submit-button'));

    await waitFor(() => {
      expect(screen.getByTestId('voice-success-summary')).toBeInTheDocument();
    });
    const summaryCard = screen.getByTestId('voice-success-summary');
    expect(summaryCard).toHaveTextContent('Repayment (Jama / Wapas)');
    expect(summaryCard).toHaveTextContent('Suhani');
    expect(summaryCard).toHaveTextContent('-₹200');
    expect(summaryCard).toHaveTextContent('9810001122');

    // Click Instant Undo button -> reverses transaction immediately
    fireEvent.click(screen.getByTestId('instant-undo-button'));
    await waitFor(() => {
      expect(reverseSpy).toHaveBeenCalledWith(
        'tx-suhani-200',
        'Instant Undo from Voice Assistant Card'
      );
    });
    await waitFor(() => {
      expect(summaryCard).toHaveTextContent('Reversed (Undone)');
    });

    reverseSpy.mockRestore();
  });
});
