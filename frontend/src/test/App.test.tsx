import React from 'react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { AuthProvider } from '../context/AuthContext';
import { ToastProvider } from '../context/ToastContext';
import { VoiceAssistantPanel } from '../components/voice/VoiceAssistantPanel';
import { MetricCard, StockStatusBadge, formatINR } from '../components/ui/CommonUI';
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

describe('DukaanSathi AI — Frontend Component & Voice State Tests', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('formats INR currency and renders MetricCard and StockStatusBadge properly', () => {
    expect(formatINR(250)).toContain('250');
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

    // 1. Verify Idle State
    expect(screen.getByTestId('voice-state-banner')).toHaveTextContent(/Idle/i);

    // 2. Enter command and click Extract Actions
    const input = screen.getByTestId('voice-transcript-input');
    fireEvent.change(input, {
      target: {
        value:
          'Ramesh ke khaate mein 250 rupaye chini aur dal ke likh do, Aman ne aaj 100 rupaye udhaar wapas diye, aur pyaj ka stock kam hai.',
      },
    });
    fireEvent.click(screen.getByTestId('voice-parse-button'));

    // 3. Wait for Transaction Preview with 3 extracted action cards
    await waitFor(() => {
      expect(screen.getByTestId('voice-preview-panel')).toBeInTheDocument();
    });
    expect(screen.getByTestId('voice-action-card-0')).toHaveTextContent('Ramesh');
    expect(screen.getByTestId('voice-action-card-1')).toHaveTextContent('Aman');
    expect(screen.getByTestId('voice-action-card-2')).toHaveTextContent('Pyaj');

    // 4. Confirm & Execute only succeeds after backend confirms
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
});
