import React, { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { Wallet, Plus, Trash2 } from 'lucide-react';
import { transactionsApi, extractErrorMessage } from '../services/api';
import { useToast } from '../context/ToastContext';
import {
  PageHeader,
  EmptyState,
  LoadingSkeleton,
  ErrorState,
  Modal,
  DateRangeSelector,
  formatINR,
  formatDateTime,
} from '../components/ui/CommonUI';

const EXPENSE_CATEGORIES = [
  'Shop Operations',
  'Electricity & Utility',
  'Transport & Delivery',
  'Staff & Helper',
  'Rent & Maintenance',
  'Tea & Refreshments',
];

export const ExpensesPage: React.FC = () => {
  const queryClient = useQueryClient();
  const { showToast } = useToast();

  const todayStr = new Date().toISOString().slice(0, 10);
  const thirtyDaysAgo = new Date(Date.now() - 29 * 86400000).toISOString().slice(0, 10);
  const [startDate, setStartDate] = useState(thirtyDaysAgo);
  const [endDate, setEndDate] = useState(todayStr);
  const [categoryFilter, setCategoryFilter] = useState('');

  const [isModalOpen, setIsModalOpen] = useState(false);
  const [title, setTitle] = useState('');
  const [category, setCategory] = useState('Shop Operations');
  const [amount, setAmount] = useState('');
  const [paymentMode, setPaymentMode] = useState<'cash' | 'upi' | 'bank'>('cash');
  const [notes, setNotes] = useState('');

  const {
    data: expenses = [],
    isLoading,
    isError,
    error,
    refetch,
  } = useQuery({
    queryKey: ['expenses', categoryFilter, startDate, endDate],
    queryFn: () =>
      transactionsApi.listExpenses({
        category: categoryFilter || undefined,
        start_date: startDate || undefined,
        end_date: endDate || undefined,
      }),
  });

  const createMutation = useMutation({
    mutationFn: () =>
      transactionsApi.createExpense({
        title,
        category,
        amount: Number(amount),
        payment_mode: paymentMode,
        notes: notes || undefined,
        idempotency_key: `exp-${Date.now()}`,
      }),
    onSuccess: () => {
      showToast('success', 'Expense Saved', 'Dukaan expense added to daily accounts.');
      setIsModalOpen(false);
      setTitle('');
      setAmount('');
      setNotes('');
      void queryClient.invalidateQueries({ queryKey: ['expenses'] });
      void queryClient.invalidateQueries({ queryKey: ['dailyReport'] });
    },
    onError: (err) => {
      showToast('error', 'Failed to save expense', extractErrorMessage(err));
    },
  });

  const deleteExpenseMutation = useMutation({
    mutationFn: (id: string) => transactionsApi.deleteExpense(id),
    onSuccess: () => {
      showToast('success', 'Expense Deleted', 'Expense removed from accounts.');
      void queryClient.invalidateQueries({ queryKey: ['expenses'] });
      void queryClient.invalidateQueries({ queryKey: ['dailyReport'] });
    },
    onError: (err) => {
      showToast('error', 'Delete Failed', extractErrorMessage(err));
    },
  });

  const totalExpenses = expenses.reduce((sum, e) => sum + e.amount, 0);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Shop Expenses (दुकान के खर्चे)"
        subtitle={`Total Filtered Expenses: ${formatINR(totalExpenses)} • Deducted from daily net cash movement`}
        actions={
          <button
            type="button"
            onClick={() => setIsModalOpen(true)}
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-[#166534] hover:bg-[#14532D] text-white text-sm font-bold shadow-sm"
          >
            <Plus className="w-4 h-4" />
            Add Expense
          </button>
        }
      />

      <div className="bg-white rounded-2xl border border-[#E5E7EB] p-4 flex flex-wrap items-center justify-between gap-3">
        <select
          value={categoryFilter}
          onChange={(e) => setCategoryFilter(e.target.value)}
          className="rounded-xl border border-[#E5E7EB] px-3.5 py-2 text-xs font-semibold bg-white"
        >
          <option value="">All Categories</option>
          {EXPENSE_CATEGORIES.map((c) => (
            <option key={c} value={c}>
              {c}
            </option>
          ))}
        </select>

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
        <LoadingSkeleton rows={4} />
      ) : isError ? (
        <ErrorState message={extractErrorMessage(error)} onRetry={() => void refetch()} />
      ) : expenses.length === 0 ? (
        <EmptyState
          icon={<Wallet className="w-6 h-6" />}
          title="No expenses recorded for this period"
          description="Track electricity bills, transport, helper wages, and daily shop costs."
        />
      ) : (
        <div className="bg-white rounded-2xl border border-[#E5E7EB] shadow-sm divide-y divide-[#E5E7EB]">
          {expenses.map((exp) => (
            <div key={exp.id} className="p-4 flex items-center justify-between gap-4">
              <div>
                <div className="flex items-center gap-2">
                  <span className="px-2.5 py-0.5 rounded-full text-xs font-bold bg-gray-100 text-[#17211B]">
                    {exp.category}
                  </span>
                  <span className="text-xs text-[#667085] uppercase">{exp.payment_mode}</span>
                </div>
                <h4 className="text-sm font-bold text-[#17211B] mt-1">{exp.title}</h4>
                {exp.notes && <p className="text-xs text-[#667085]">{exp.notes}</p>}
                <p className="text-[11px] text-[#667085] mt-0.5">
                  {formatDateTime(exp.created_at)}
                </p>
              </div>
              <div className="flex items-center gap-3">
                <span className="text-base font-extrabold text-[#DC2626]">
                  -{formatINR(exp.amount)}
                </span>
                <button
                  type="button"
                  onClick={() => deleteExpenseMutation.mutate(exp.id)}
                  className="p-1.5 rounded-lg text-[#667085] hover:text-[#DC2626] hover:bg-red-50"
                  aria-label="Delete expense"
                >
                  <Trash2 className="w-4 h-4" />
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      <Modal
        isOpen={isModalOpen}
        onClose={() => setIsModalOpen(false)}
        title="Record Dukaan Expense"
      >
        <div className="space-y-4">
          <div>
            <label className="block text-xs font-bold text-[#17211B] mb-1">Expense Title *</label>
            <input
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="e.g. Wholesale tempo transport / Electricity bill"
              className="w-full rounded-xl border border-[#E5E7EB] px-3.5 py-2.5 text-sm"
            />
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-bold text-[#17211B] mb-1">Category</label>
              <select
                value={category}
                onChange={(e) => setCategory(e.target.value)}
                className="w-full rounded-xl border border-[#E5E7EB] px-3.5 py-2.5 text-sm bg-white"
              >
                {EXPENSE_CATEGORIES.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-bold text-[#17211B] mb-1">Amount (₹) *</label>
              <input
                type="number"
                min="1"
                step="0.01"
                value={amount}
                onChange={(e) => setAmount(e.target.value)}
                placeholder="e.g. 150"
                className="w-full rounded-xl border border-[#E5E7EB] px-3.5 py-2.5 text-sm font-bold"
              />
            </div>
          </div>

          <div>
            <label className="block text-xs font-bold text-[#17211B] mb-1">Payment Mode</label>
            <select
              value={paymentMode}
              onChange={(e) => setPaymentMode(e.target.value as 'cash' | 'upi' | 'bank')}
              className="w-full rounded-xl border border-[#E5E7EB] px-3.5 py-2.5 text-sm bg-white"
            >
              <option value="cash">Cash (Galla)</option>
              <option value="upi">UPI</option>
              <option value="bank">Bank Transfer</option>
            </select>
          </div>

          <div>
            <label className="block text-xs font-bold text-[#17211B] mb-1">Notes</label>
            <input
              type="text"
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="Optional note"
              className="w-full rounded-xl border border-[#E5E7EB] px-3.5 py-2 text-sm"
            />
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={() => setIsModalOpen(false)}
              className="px-4 py-2 rounded-xl border border-[#E5E7EB] text-xs font-bold"
            >
              Cancel
            </button>
            <button
              type="button"
              onClick={() => createMutation.mutate()}
              disabled={!title.trim() || !amount || Number(amount) <= 0 || createMutation.isPending}
              className="px-5 py-2 rounded-xl bg-[#166534] text-white text-xs font-bold disabled:opacity-50"
            >
              {createMutation.isPending ? 'Saving...' : 'Save Expense'}
            </button>
          </div>
        </div>
      </Modal>
    </div>
  );
};
