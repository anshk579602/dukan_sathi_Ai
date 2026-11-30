import React, { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { BookOpen, RotateCcw, Printer, Plus, Search, CheckCircle2, MessageSquare } from 'lucide-react';
import {
  transactionsApi,
  customersApi,
  reportsApi,
  extractErrorMessage,
  handleWhatsAppReceiptOutcome,
} from '../services/api';
import type { Transaction } from '../types';
import { useToast } from '../context/ToastContext';
import {
  PageHeader,
  EmptyState,
  LoadingSkeleton,
  ErrorState,
  Modal,
  ConfirmDialog,
  DateRangeSelector,
  formatINR,
  formatDateTime,
} from '../components/ui/CommonUI';

export const UdhaarLedgerPage: React.FC = () => {
  const queryClient = useQueryClient();
  const { showToast, showTopAlert, dismissTopAlert } = useToast();

  const todayStr = new Date().toISOString().slice(0, 10);
  const thirtyDaysAgo = new Date(Date.now() - 29 * 86400000).toISOString().slice(0, 10);
  const [startDate, setStartDate] = useState(thirtyDaysAgo);
  const [endDate, setEndDate] = useState(todayStr);
  const [filterCustomerId, setFilterCustomerId] = useState('');
  const [filterType, setFilterType] = useState('');
  const [search, setSearch] = useState('');

  const [entryModalType, setEntryModalType] = useState<'credit_sale' | 'repayment' | null>(null);
  const [selectedCustomerId, setSelectedCustomerId] = useState('');
  const [amount, setAmount] = useState('');
  const [paymentMode, setPaymentMode] = useState<'cash' | 'upi' | 'khata'>('cash');
  const [description, setDescription] = useState('');

  const [receiptTx, setReceiptTx] = useState<Transaction | null>(null);
  const [reversingTx, setReversingTx] = useState<Transaction | null>(null);

  const { data: customers = [] } = useQuery({
    queryKey: ['customers'],
    queryFn: () => customersApi.list(),
  });

  const {
    data: transactions = [],
    isLoading,
    isError,
    error,
    refetch,
  } = useQuery({
    queryKey: ['transactions', filterType, filterCustomerId, startDate, endDate, search],
    queryFn: () =>
      transactionsApi.list({
        transaction_type: filterType || undefined,
        customer_id: filterCustomerId || undefined,
        start_date: startDate || undefined,
        end_date: endDate || undefined,
        search: search || undefined,
      }),
  });

  const createTxMutation = useMutation({
    mutationFn: () => {
      if (!entryModalType || !selectedCustomerId) throw new Error('Customer is required');
      return transactionsApi.create({
        transaction_type: entryModalType,
        customer_id: selectedCustomerId,
        amount: Number(amount),
        payment_mode: entryModalType === 'credit_sale' ? 'khata' : paymentMode,
        description:
          description ||
          (entryModalType === 'credit_sale' ? 'Udhaar khata sale' : 'Udhaar repayment'),
        idempotency_key: `ledger-${selectedCustomerId}-${Date.now()}`,
      });
    },
    onSuccess: (tx) => {
      showToast('success', 'Ledger Entry Recorded', `Transaction #${tx.id.slice(0, 8)} saved.`);
      handleWhatsAppReceiptOutcome(
        tx.whatsapp_receipt,
        { showToast, showTopAlert, dismissTopAlert },
        { triggerBrowserPdfDownload: true }
      );
      setEntryModalType(null);
      setAmount('');
      setDescription('');
      void queryClient.invalidateQueries({ queryKey: ['transactions'] });
      void queryClient.invalidateQueries({ queryKey: ['customers'] });
      void queryClient.invalidateQueries({ queryKey: ['dailyReport'] });
    },
    onError: (err) => {
      showToast('error', 'Validation Failed', extractErrorMessage(err));
    },
  });

  const reverseMutation = useMutation({
    mutationFn: (txId: string) =>
      transactionsApi.reverse(txId, 'Shopkeeper ledger correction / undo'),
    onSuccess: () => {
      showToast(
        'success',
        'Transaction Reversed',
        'Reversal entry created and customer balance restored.'
      );
      setReversingTx(null);
      void queryClient.invalidateQueries({ queryKey: ['transactions'] });
      void queryClient.invalidateQueries({ queryKey: ['customers'] });
      void queryClient.invalidateQueries({ queryKey: ['dailyReport'] });
    },
    onError: (err) => {
      showToast('error', 'Reversal Failed', extractErrorMessage(err));
    },
  });

  const totalOutstanding = customers.reduce((acc, c) => acc + c.current_balance, 0);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Udhaar Ledger (डिजिटल उधार खाता)"
        subtitle={`Total Shop Outstanding Udhaar: ${formatINR(totalOutstanding)} • Immutable transaction audit trail`}
        actions={
          <div className="flex flex-wrap items-center gap-2.5">
            <button
              type="button"
              onClick={() => {
                setEntryModalType('credit_sale');
                setSelectedCustomerId(customers[0]?.id || '');
              }}
              className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl bg-[#F59E0B] hover:bg-[#D97706] text-white text-xs sm:text-sm font-bold shadow-sm"
            >
              <Plus className="w-4 h-4" />
              New Udhaar (Credit Sale)
            </button>
            <button
              type="button"
              onClick={() => {
                setEntryModalType('repayment');
                setSelectedCustomerId(customers[0]?.id || '');
              }}
              className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl bg-[#166534] hover:bg-[#14532D] text-white text-xs sm:text-sm font-bold shadow-sm"
            >
              <CheckCircle2 className="w-4 h-4" />
              Receive Payment (Wapas)
            </button>
          </div>
        }
      />

      <div className="bg-white rounded-2xl border border-[#E5E7EB] p-4 flex flex-col lg:flex-row lg:items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2.5 flex-1">
          <div className="relative flex-1 min-w-[180px]">
            <Search className="w-4 h-4 text-[#667085] absolute left-3.5 top-2.5" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search description..."
              className="w-full rounded-xl border border-[#E5E7EB] pl-9 pr-3 py-2 text-xs"
            />
          </div>

          <select
            value={filterCustomerId}
            onChange={(e) => setFilterCustomerId(e.target.value)}
            className="rounded-xl border border-[#E5E7EB] px-3 py-2 text-xs font-semibold bg-white"
          >
            <option value="">All Customers</option>
            {customers.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name} ({formatINR(c.current_balance)})
              </option>
            ))}
          </select>

          <select
            value={filterType}
            onChange={(e) => setFilterType(e.target.value)}
            className="rounded-xl border border-[#E5E7EB] px-3 py-2 text-xs font-semibold bg-white"
          >
            <option value="">All Ledger Types</option>
            <option value="credit_sale">Udhaar (Credit Sales)</option>
            <option value="repayment">Repayments (Wasooli)</option>
            <option value="reversal">Reversals / Corrections</option>
          </select>
        </div>

        <DateRangeSelector
          startDate={startDate}
          endDate={endDate}
          onChange={(s, e) => {
            setStartDate(s);
            setEndDate(e);
          }}
        />
      </div>

      {isLoading ? (
        <LoadingSkeleton rows={5} />
      ) : isError ? (
        <ErrorState message={extractErrorMessage(error)} onRetry={() => void refetch()} />
      ) : transactions.length === 0 ? (
        <EmptyState
          icon={<BookOpen className="w-6 h-6" />}
          title="No ledger entries match your filter"
          description="Record a credit sale or repayment via voice or the buttons above."
        />
      ) : (
        <div className="bg-white rounded-2xl border border-[#E5E7EB] shadow-sm overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="border-b border-[#E5E7EB] bg-[#F8FAF7] text-[11px] font-bold uppercase tracking-wider text-[#667085]">
                <th className="py-3.5 px-4">Date & ID</th>
                <th className="py-3.5 px-4">Customer</th>
                <th className="py-3.5 px-4">Type & Source</th>
                <th className="py-3.5 px-4">Details / Items</th>
                <th className="py-3.5 px-4 text-right">Amount</th>
                <th className="py-3.5 px-4 text-right">Balance After</th>
                <th className="py-3.5 px-4 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#E5E7EB] text-sm">
              {transactions.map((tx) => {
                const isCredit = tx.transaction_type === 'credit_sale';
                const isRepay = tx.transaction_type === 'repayment';
                return (
                  <tr
                    key={tx.id}
                    className={`hover:bg-gray-50/70 ${tx.is_reversed ? 'opacity-50 bg-gray-50' : ''}`}
                  >
                    <td className="py-3.5 px-4 whitespace-nowrap">
                      <span className="font-semibold text-xs text-[#17211B] block">
                        {formatDateTime(tx.created_at)}
                      </span>
                      <span className="text-[11px] text-[#667085] font-mono">
                        #{tx.id.slice(0, 8)}
                      </span>
                    </td>
                    <td className="py-3.5 px-4 font-bold text-[#17211B]">
                      {tx.customer_name || 'Walk-in'}
                    </td>
                    <td className="py-3.5 px-4">
                      <div className="flex items-center gap-1.5">
                        <span
                          className={`px-2.5 py-0.5 rounded-full text-xs font-bold ${
                            isCredit
                              ? 'bg-amber-100 text-[#D97706]'
                              : isRepay
                              ? 'bg-[#DCFCE7] text-[#15803D]'
                              : 'bg-gray-100 text-[#17211B]'
                          }`}
                        >
                          {tx.transaction_type.replace('_', ' ')}
                        </span>
                        {tx.source === 'voice' && <span className="text-xs">🎙️</span>}
                      </div>
                      {tx.is_reversed && (
                        <span className="text-[11px] text-[#DC2626] font-semibold block mt-0.5">
                          Reversed
                        </span>
                      )}
                    </td>
                    <td className="py-3.5 px-4 max-w-xs">
                      <p className="text-xs text-[#17211B] truncate">
                        {tx.description || 'Ledger transaction'}
                      </p>
                    </td>
                    <td className="py-3.5 px-4 text-right font-extrabold whitespace-nowrap">
                      <span className={isCredit ? 'text-[#D97706]' : isRepay ? 'text-[#15803D]' : ''}>
                        {isRepay ? '-' : '+'}
                        {formatINR(tx.amount)}
                      </span>
                    </td>
                    <td className="py-3.5 px-4 text-right font-semibold text-xs text-[#667085] whitespace-nowrap">
                      {tx.customer_balance_after !== null && tx.customer_balance_after !== undefined
                        ? formatINR(tx.customer_balance_after)
                        : '—'}
                    </td>
                    <td className="py-3.5 px-4 text-right whitespace-nowrap">
                      <div className="inline-flex items-center gap-1.5">
                        <button
                          type="button"
                          onClick={() => setReceiptTx(tx)}
                          className="p-1.5 rounded-lg border border-[#E5E7EB] text-[#667085] hover:text-[#17211B]"
                        >
                          <Printer className="w-3.5 h-3.5" />
                        </button>
                        {!tx.is_reversed && tx.transaction_type !== 'reversal' && (
                          <button
                            type="button"
                            onClick={() => setReversingTx(tx)}
                            className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg border border-red-200 text-[#DC2626] hover:bg-red-50 text-xs font-semibold"
                          >
                            <RotateCcw className="w-3 h-3" />
                            Undo
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}

      <Modal
        isOpen={Boolean(entryModalType)}
        onClose={() => setEntryModalType(null)}
        title={
          entryModalType === 'credit_sale'
            ? 'Record Udhaar (Credit Sale)'
            : 'Record Udhaar Repayment (Wasooli)'
        }
      >
        <div className="space-y-4">
          <div>
            <label className="block text-xs font-bold text-[#17211B] mb-1">Select Customer *</label>
            <select
              value={selectedCustomerId}
              onChange={(e) => setSelectedCustomerId(e.target.value)}
              className="w-full rounded-xl border border-[#E5E7EB] px-3.5 py-2.5 text-sm bg-white"
            >
              <option value="">-- Choose Customer --</option>
              {customers.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name} (Pending Udhaar: {formatINR(c.current_balance)})
                </option>
              ))}
            </select>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-bold text-[#17211B] mb-1">Amount (₹) *</label>
              <input
                type="number"
                min="1"
                step="0.01"
                value={amount}
                onChange={(e) => setAmount(e.target.value)}
                placeholder="e.g. 250"
                className="w-full rounded-xl border border-[#E5E7EB] px-3.5 py-2.5 text-sm font-bold"
              />
            </div>
            {entryModalType === 'repayment' && (
              <div>
                <label className="block text-xs font-bold text-[#17211B] mb-1">Payment Mode</label>
                <select
                  value={paymentMode}
                  onChange={(e) => setPaymentMode(e.target.value as 'cash' | 'upi')}
                  className="w-full rounded-xl border border-[#E5E7EB] px-3.5 py-2.5 text-sm bg-white"
                >
                  <option value="cash">Cash (Nagad)</option>
                  <option value="upi">UPI / QR Code</option>
                </select>
              </div>
            )}
          </div>

          <div>
            <label className="block text-xs font-bold text-[#17211B] mb-1">
              Description / Items
            </label>
            <input
              type="text"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="e.g. Chini aur Dal"
              className="w-full rounded-xl border border-[#E5E7EB] px-3.5 py-2.5 text-sm"
            />
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={() => setEntryModalType(null)}
              className="px-4 py-2.5 rounded-xl border border-[#E5E7EB] text-xs font-bold"
            >
              Cancel
            </button>
            <button
              type="button"
              onClick={() => createTxMutation.mutate()}
              disabled={
                !selectedCustomerId ||
                !amount ||
                Number(amount) <= 0 ||
                createTxMutation.isPending
              }
              className="px-5 py-2.5 rounded-xl bg-[#166534] text-white text-xs font-bold disabled:opacity-50"
            >
              {createTxMutation.isPending ? 'Saving...' : 'Save Ledger Entry'}
            </button>
          </div>
        </div>
      </Modal>

      <Modal
        isOpen={Boolean(receiptTx)}
        onClose={() => setReceiptTx(null)}
        title="Transaction Receipt (रसीद)"
      >
        {receiptTx && (
          <div className="space-y-4">
            <div className="p-4 rounded-xl bg-[#F8FAF7] border border-[#E5E7EB] space-y-2 text-sm">
              <div className="flex justify-between">
                <span className="text-[#667085]">Customer:</span>
                <span className="font-bold">{receiptTx.customer_name || 'Walk-in'}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-[#667085]">Type:</span>
                <span className="font-bold uppercase">{receiptTx.transaction_type}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-[#667085]">Amount:</span>
                <span className="text-lg font-extrabold text-[#166534]">
                  {formatINR(receiptTx.amount)}
                </span>
              </div>
              {receiptTx.customer_balance_after !== null && (
                <div className="flex justify-between">
                  <span className="text-[#667085]">Balance After:</span>
                  <span className="font-bold text-[#D97706]">
                    {formatINR(receiptTx.customer_balance_after)}
                  </span>
                </div>
              )}
            </div>
            <div className="flex flex-wrap justify-end gap-2">
              <button
                type="button"
                onClick={async () => {
                  const matchedCustomer = customers.find((c) => c.id === receiptTx.customer_id);
                  const phone = (matchedCustomer?.phone || '').replace(/\D/g, '').slice(-10);
                  if (phone.length !== 10) {
                    const cname = receiptTx.customer_name || 'Customer';
                    showTopAlert({
                      type: 'warning',
                      title: `Mobile Number Saved Nahi Hai — ${cname}`,
                      message: `${cname} ka mobile number save nahi hai, isliye WhatsApp par message aur PDF receipt nahi bheji ja saki. Kripya unka number add karein.`,
                      customerId: receiptTx.customer_id,
                      customerName: cname,
                    });
                    return;
                  }
                  const msg =
                    `🧾 *DukaanSathi Official PDF Receipt*\n` +
                    `Customer: *${receiptTx.customer_name || 'Walk-in'}*\n` +
                    `Type: ${receiptTx.transaction_type.replace('_', ' ').toUpperCase()}\n` +
                    `Amount: *${formatINR(receiptTx.amount)}*\n` +
                    (receiptTx.customer_balance_after !== null &&
                    receiptTx.customer_balance_after !== undefined
                      ? `Updated Balance Due: *${formatINR(receiptTx.customer_balance_after)}*\n`
                      : '') +
                    `Date: ${formatDateTime(receiptTx.created_at)}\n` +
                    `Dhanyawad!`;
                  try {
                    await reportsApi.sendWhatsAppReceiptDocument({
                      customer_name: receiptTx.customer_name || 'Customer',
                      customer_phone: phone,
                      receipt_type: receiptTx.transaction_type.replace('_', ' ').toUpperCase(),
                      amount: receiptTx.amount,
                      total_credit: matchedCustomer?.total_credit ?? receiptTx.amount,
                      total_repaid: matchedCustomer?.total_repaid ?? 0,
                      current_balance:
                        receiptTx.customer_balance_after ??
                        matchedCustomer?.current_balance ??
                        0,
                      description: receiptTx.description || 'Transaction Receipt',
                      receipt_id: receiptTx.id,
                      caption: msg,
                      open_whatsapp: true,
                    });
                    showToast(
                      'success',
                      'PDF Receipt Copied to Clipboard & WhatsApp Opened!',
                      'Press Ctrl + V inside the WhatsApp chat to attach the PDF Document!'
                    );
                  } catch (err) {
                    showToast('error', 'PDF Receipt Error', extractErrorMessage(err));
                  }
                }}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-bold"
              >
                <MessageSquare className="w-3.5 h-3.5" />
                Send PDF Document on WhatsApp
              </button>
              <button
                type="button"
                onClick={() => window.print()}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-[#166534] text-white text-xs font-bold"
              >
                <Printer className="w-3.5 h-3.5" />
                Print Receipt
              </button>
            </div>
          </div>
        )}
      </Modal>

      <ConfirmDialog
        isOpen={Boolean(reversingTx)}
        title="Reverse / Undo Transaction?"
        description={
          reversingTx
            ? `This creates an immutable reversal entry for #${reversingTx.id.slice(
                0,
                8
              )} (${formatINR(reversingTx.amount)}) and restores the customer balance.`
            : ''
        }
        confirmLabel="Confirm Reversal"
        tone="danger"
        isLoading={reverseMutation.isPending}
        onConfirm={() => reversingTx && reverseMutation.mutate(reversingTx.id)}
        onCancel={() => setReversingTx(null)}
      />
    </div>
  );
};
