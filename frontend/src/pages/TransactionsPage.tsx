import React, { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { Receipt, Plus, Trash2, ShoppingBag } from 'lucide-react';
import {
  transactionsApi,
  customersApi,
  inventoryApi,
  extractErrorMessage,
  handleWhatsAppReceiptOutcome,
} from '../services/api';
import { useToast } from '../context/ToastContext';
import {
  PageHeader,
  EmptyState,
  LoadingSkeleton,
  ErrorState,
  Modal,
  formatINR,
  formatDateTime,
} from '../components/ui/CommonUI';

export const TransactionsPage: React.FC = () => {
  const queryClient = useQueryClient();
  const { showToast, showTopAlert, dismissTopAlert } = useToast();

  const [isNewSaleOpen, setIsNewSaleOpen] = useState(false);
  const [txType, setTxType] = useState<'cash_sale' | 'credit_sale' | 'purchase'>('cash_sale');
  const [customerId, setCustomerId] = useState('');
  const [paymentMode, setPaymentMode] = useState<'cash' | 'upi' | 'khata'>('cash');
  const [amount, setAmount] = useState('');
  const [description, setDescription] = useState('');
  const [lineItems, setLineItems] = useState<
    { product_id: string; name: string; quantity: string; unit: string }[]
  >([]);

  const { data: customers = [] } = useQuery({
    queryKey: ['customers'],
    queryFn: () => customersApi.list(),
  });

  const { data: products = [] } = useQuery({
    queryKey: ['products'],
    queryFn: () => inventoryApi.list(),
  });

  const {
    data: transactions = [],
    isLoading,
    isError,
    error,
    refetch,
  } = useQuery({
    queryKey: ['transactions', 'all'],
    queryFn: () => transactionsApi.list(),
  });

  const addLineItem = () => {
    const firstProd = products[0];
    setLineItems((prev) => [
      ...prev,
      {
        product_id: firstProd?.id || '',
        name: firstProd?.name || '',
        quantity: '',
        unit: firstProd?.unit || 'kg',
      },
    ]);
  };

  const createSaleMutation = useMutation({
    mutationFn: () =>
      transactionsApi.create({
        transaction_type: txType,
        customer_id: customerId || null,
        amount: Number(amount),
        payment_mode: txType === 'credit_sale' ? 'khata' : paymentMode,
        description: description || `${txType.replace('_', ' ')} entry`,
        items: lineItems
          .filter((li) => li.name.trim())
          .map((li) => ({
            product_id: li.product_id || null,
            name: li.name,
            quantity: li.quantity ? Number(li.quantity) : null,
            unit: li.unit || null,
          })),
        idempotency_key: `sale-${Date.now()}`,
      }),
    onSuccess: (tx) => {
      showToast('success', 'Transaction Saved', 'Sales, ledger & inventory updated.');
      handleWhatsAppReceiptOutcome(
        tx.whatsapp_receipt,
        { showToast, showTopAlert, dismissTopAlert },
        { triggerBrowserPdfDownload: true }
      );
      setIsNewSaleOpen(false);
      setAmount('');
      setDescription('');
      setLineItems([]);
      void queryClient.invalidateQueries({ queryKey: ['transactions'] });
      void queryClient.invalidateQueries({ queryKey: ['products'] });
      void queryClient.invalidateQueries({ queryKey: ['customers'] });
      void queryClient.invalidateQueries({ queryKey: ['dailyReport'] });
    },
    onError: (err) => {
      showToast('error', 'Transaction Failed', extractErrorMessage(err));
    },
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title="Sales & Transactions (बिक्री और लेनदेन)"
        subtitle="Record cash sales, credit sales, or stock purchases with optional item quantity stock deduction"
        actions={
          <button
            type="button"
            onClick={() => setIsNewSaleOpen(true)}
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-[#166534] hover:bg-[#14532D] text-white text-sm font-bold shadow-sm"
          >
            <Plus className="w-4 h-4" />
            Record Sale / Purchase
          </button>
        }
      />

      {isLoading ? (
        <LoadingSkeleton rows={5} />
      ) : isError ? (
        <ErrorState message={extractErrorMessage(error)} onRetry={() => void refetch()} />
      ) : transactions.length === 0 ? (
        <EmptyState
          icon={<Receipt className="w-6 h-6" />}
          title="No transactions yet"
          description="Use the Voice Assistant or click Record Sale / Purchase above."
        />
      ) : (
        <div className="bg-white rounded-2xl border border-[#E5E7EB] shadow-sm divide-y divide-[#E5E7EB]">
          {transactions.map((tx) => (
            <div
              key={tx.id}
              className={`p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3 ${
                tx.is_reversed ? 'opacity-50 line-through' : ''
              }`}
            >
              <div className="space-y-1">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="px-2.5 py-0.5 rounded-full text-xs font-bold uppercase bg-gray-100 text-[#17211B]">
                    {tx.transaction_type.replace('_', ' ')}
                  </span>
                  <span className="text-xs font-semibold text-[#667085] uppercase">
                    Mode: {tx.payment_mode}
                  </span>
                  {tx.source === 'voice' && (
                    <span className="text-xs font-semibold text-[#166534] bg-[#DCFCE7] px-2 py-0.5 rounded">
                      🎙️ Voice Command
                    </span>
                  )}
                </div>
                <p className="text-sm font-bold text-[#17211B]">
                  {tx.customer_name ? `Customer: ${tx.customer_name}` : 'Counter Walk-in Sale'} —{' '}
                  <span className="font-normal text-[#667085]">{tx.description}</span>
                </p>
                {tx.items.length > 0 && (
                  <div className="flex flex-wrap gap-1.5 pt-1">
                    {tx.items.map((item) => (
                      <span
                        key={item.id}
                        className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-[#F8FAF7] border border-[#E5E7EB] text-xs text-[#17211B]"
                      >
                        <ShoppingBag className="w-3 h-3 text-[#166534]" />
                        {item.product_name}
                        {item.quantity ? ` (${item.quantity} ${item.unit || ''})` : ''}
                        {item.stock_deducted ? ' ✓ Stock updated' : ''}
                      </span>
                    ))}
                  </div>
                )}
              </div>

              <div className="text-right shrink-0">
                <span className="text-lg font-extrabold text-[#17211B] block">
                  {formatINR(tx.amount)}
                </span>
                <span className="text-xs text-[#667085]">{formatDateTime(tx.created_at)}</span>
              </div>
            </div>
          ))}
        </div>
      )}

      <Modal
        isOpen={isNewSaleOpen}
        onClose={() => setIsNewSaleOpen(false)}
        title="Record Sale or Purchase"
      >
        <div className="space-y-4">
          <div className="grid grid-cols-3 gap-2">
            {(['cash_sale', 'credit_sale', 'purchase'] as const).map((t) => (
              <button
                key={t}
                type="button"
                onClick={() => setTxType(t)}
                className={`py-2 px-3 rounded-xl text-xs font-bold uppercase border ${
                  txType === t
                    ? 'bg-[#166534] text-white border-[#166534]'
                    : 'bg-white text-[#17211B] border-[#E5E7EB]'
                }`}
              >
                {t.replace('_', ' ')}
              </button>
            ))}
          </div>

          {txType === 'credit_sale' && (
            <div>
              <label className="block text-xs font-bold text-[#17211B] mb-1">
                Select Customer (Required for Credit Sale) *
              </label>
              <select
                value={customerId}
                onChange={(e) => setCustomerId(e.target.value)}
                className="w-full rounded-xl border border-[#E5E7EB] px-3.5 py-2.5 text-sm bg-white"
              >
                <option value="">-- Choose Customer --</option>
                {customers.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name} (Bal: {formatINR(c.current_balance)})
                  </option>
                ))}
              </select>
            </div>
          )}

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-bold text-[#17211B] mb-1">
                Total Amount (₹) *
              </label>
              <input
                type="number"
                min="1"
                step="0.01"
                value={amount}
                onChange={(e) => setAmount(e.target.value)}
                placeholder="e.g. 180"
                className="w-full rounded-xl border border-[#E5E7EB] px-3.5 py-2.5 text-sm font-bold"
              />
            </div>
            {txType !== 'credit_sale' && (
              <div>
                <label className="block text-xs font-bold text-[#17211B] mb-1">Payment Mode</label>
                <select
                  value={paymentMode}
                  onChange={(e) => setPaymentMode(e.target.value as 'cash' | 'upi')}
                  className="w-full rounded-xl border border-[#E5E7EB] px-3.5 py-2.5 text-sm bg-white"
                >
                  <option value="cash">Cash (Nagad)</option>
                  <option value="upi">UPI / QR</option>
                </select>
              </div>
            )}
          </div>

          <div>
            <div className="flex items-center justify-between mb-2">
              <label className="text-xs font-bold text-[#17211B]">
                Products Sold (Optional — leave quantity empty if unknown)
              </label>
              <button
                type="button"
                onClick={addLineItem}
                className="text-xs font-bold text-[#166534] hover:underline"
              >
                + Add Product Item
              </button>
            </div>
            <div className="space-y-2">
              {lineItems.map((li, idx) => (
                <div key={idx} className="flex items-center gap-2">
                  <select
                    value={li.product_id}
                    onChange={(e) => {
                      const prod = products.find((p) => p.id === e.target.value);
                      setLineItems((prev) =>
                        prev.map((item, i) =>
                          i === idx
                            ? {
                                ...item,
                                product_id: prod?.id || '',
                                name: prod?.name || '',
                                unit: prod?.unit || 'kg',
                              }
                            : item
                        )
                      );
                    }}
                    className="flex-1 rounded-xl border border-[#E5E7EB] px-2.5 py-2 text-xs bg-white"
                  >
                    {products.map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.name} ({p.current_stock} {p.unit})
                      </option>
                    ))}
                  </select>
                  <input
                    type="number"
                    step="0.1"
                    min="0"
                    value={li.quantity}
                    onChange={(e) =>
                      setLineItems((prev) =>
                        prev.map((item, i) =>
                          i === idx ? { ...item, quantity: e.target.value } : item
                        )
                      )
                    }
                    placeholder={`Qty (${li.unit})`}
                    className="w-28 rounded-xl border border-[#E5E7EB] px-2.5 py-2 text-xs"
                  />
                  <button
                    type="button"
                    onClick={() => setLineItems((prev) => prev.filter((_, i) => i !== idx))}
                    className="p-1.5 text-[#DC2626]"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>
              ))}
            </div>
          </div>

          <div>
            <label className="block text-xs font-bold text-[#17211B] mb-1">Note</label>
            <input
              type="text"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Optional description"
              className="w-full rounded-xl border border-[#E5E7EB] px-3.5 py-2 text-sm"
            />
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={() => setIsNewSaleOpen(false)}
              className="px-4 py-2 rounded-xl border border-[#E5E7EB] text-xs font-bold"
            >
              Cancel
            </button>
            <button
              type="button"
              onClick={() => createSaleMutation.mutate()}
              disabled={
                !amount ||
                Number(amount) <= 0 ||
                (txType === 'credit_sale' && !customerId) ||
                createSaleMutation.isPending
              }
              className="px-5 py-2 rounded-xl bg-[#166534] text-white text-xs font-bold disabled:opacity-50"
            >
              {createSaleMutation.isPending ? 'Saving...' : 'Save Transaction'}
            </button>
          </div>
        </div>
      </Modal>
    </div>
  );
};
