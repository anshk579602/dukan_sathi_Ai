import React, { useState, useMemo } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import {
  Users,
  UserPlus,
  Search,
  Phone,
  MapPin,
  BookOpen,
  Edit3,
  PlusCircle,
  MinusCircle,
  Trash2,
  MessageSquare,
  Copy,
  ExternalLink,
  CheckCircle2,
  ArrowUpDown,
  FileText,
} from 'lucide-react';
import {
  customersApi,
  transactionsApi,
  reportsApi,
  extractErrorMessage,
  handleWhatsAppReceiptOutcome,
} from '../services/api';
import type { Customer } from '../types';
import { useAuth } from '../context/AuthContext';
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

const customerSchema = z.object({
  name: z.string().min(1, 'Customer name is required').max(120),
  phone: z.string().max(20).optional().or(z.literal('')),
  address: z.string().max(255).optional().or(z.literal('')),
  notes: z.string().optional().or(z.literal('')),
  credit_limit: z.coerce.number().min(0).optional(),
  opening_balance: z.coerce.number().min(0).default(0),
});

type CustomerFormValues = z.infer<typeof customerSchema>;

export const CustomersPage: React.FC = () => {
  const queryClient = useQueryClient();
  const { activeShop } = useAuth();
  const { showToast, showTopAlert, dismissTopAlert } = useToast();
  const waSentStorageKey = `dukaansathi_wa_sent_log_${activeShop?.id || 'default'}`;

  const [search, setSearch] = useState('');
  const [onlyWithBalance, setOnlyWithBalance] = useState(false);
  const [sortBy, setSortBy] = useState<'highest_due' | 'lowest_due' | 'name_asc'>('highest_due');
  const [isAddModalOpen, setIsAddModalOpen] = useState(false);
  const [editingCustomer, setEditingCustomer] = useState<Customer | null>(null);
  const [selectedLedgerCustomerId, setSelectedLedgerCustomerId] = useState<string | null>(null);

  const [quickTxModal, setQuickTxModal] = useState<{
    customer: Customer;
    type: 'credit_sale' | 'repayment';
  } | null>(null);
  const [quickAmount, setQuickAmount] = useState<string>('');
  const [quickPaymentMode, setQuickPaymentMode] = useState<'cash' | 'upi'>('cash');
  const [quickNote, setQuickNote] = useState<string>('');

  // WhatsApp Receipt & Gentle Reminder Flow State
  const [whatsappModalCustomer, setWhatsappModalCustomer] = useState<Customer | null>(null);
  const [waMode, setWaMode] = useState<'reminder' | 'receipt'>('reminder');
  const [waPhone, setWaPhone] = useState<string>('');
  const [waMessage, setWaMessage] = useState<string>('');
  const [sentCustomers, setSentCustomers] = useState<Record<string, string>>(() => {
    try {
      return JSON.parse(localStorage.getItem(waSentStorageKey) || '{}');
    } catch {
      return {};
    }
  });

  const {
    data: customers = [],
    isLoading,
    isError,
    error,
    refetch,
  } = useQuery({
    queryKey: ['customers', search, onlyWithBalance],
    queryFn: () =>
      customersApi.list({
        search: search || undefined,
        only_with_balance: onlyWithBalance,
      }),
  });

  const sortedCustomers = useMemo(() => {
    const copy = [...customers];
    if (sortBy === 'highest_due') {
      copy.sort((a, b) => b.current_balance - a.current_balance);
    } else if (sortBy === 'lowest_due') {
      copy.sort((a, b) => a.current_balance - b.current_balance);
    } else {
      copy.sort((a, b) => a.name.localeCompare(b.name));
    }
    return copy;
  }, [customers, sortBy]);

  const { data: ledgerData, isLoading: ledgerLoading } = useQuery({
    queryKey: ['customerLedger', selectedLedgerCustomerId],
    queryFn: () => customersApi.getLedger(selectedLedgerCustomerId!),
    enabled: Boolean(selectedLedgerCustomerId),
  });

  const form = useForm<CustomerFormValues>({
    resolver: zodResolver(customerSchema),
    defaultValues: {
      name: '',
      phone: '',
      address: '',
      notes: '',
      credit_limit: 5000,
      opening_balance: 0,
    },
  });

  const createMutation = useMutation({
    mutationFn: (values: CustomerFormValues) =>
      customersApi.create({
        name: values.name,
        phone: values.phone || undefined,
        address: values.address || undefined,
        notes: values.notes || undefined,
        credit_limit: values.credit_limit || null,
        opening_balance: values.opening_balance || 0,
      }),
    onSuccess: (created) => {
      showToast('success', 'Customer Added', `${created.name} added to your shop khata.`);
      handleWhatsAppReceiptOutcome(
        created.whatsapp_receipt,
        { showToast, showTopAlert, dismissTopAlert },
        { triggerBrowserPdfDownload: true }
      );
      setIsAddModalOpen(false);
      form.reset();
      void queryClient.invalidateQueries({ queryKey: ['customers'] });
      void queryClient.invalidateQueries({ queryKey: ['dailyReport'] });
    },
    onError: (err) => {
      showToast('error', 'Could not add customer', extractErrorMessage(err));
    },
  });

  const updateMutation = useMutation({
    mutationFn: (payload: { id: string; values: CustomerFormValues }) =>
      customersApi.update(payload.id, {
        name: payload.values.name,
        phone: payload.values.phone || undefined,
        address: payload.values.address || undefined,
        notes: payload.values.notes || undefined,
        credit_limit: payload.values.credit_limit || null,
      }),
    onSuccess: (updated) => {
      showToast('success', 'Customer Updated', `${updated.name}'s profile updated.`);
      setIsAddModalOpen(false);
      setEditingCustomer(null);
      void queryClient.invalidateQueries({ queryKey: ['customers'] });
    },
    onError: (err) => {
      showToast('error', 'Update Failed', extractErrorMessage(err));
    },
  });

  const quickTxMutation = useMutation({
    mutationFn: () => {
      if (!quickTxModal) throw new Error('No customer selected');
      return transactionsApi.create({
        transaction_type: quickTxModal.type,
        customer_id: quickTxModal.customer.id,
        amount: Number(quickAmount),
        payment_mode: quickTxModal.type === 'credit_sale' ? 'khata' : quickPaymentMode,
        description:
          quickNote ||
          (quickTxModal.type === 'credit_sale'
            ? 'Itemized udhaar entry'
            : `Udhaar repayment via ${quickPaymentMode.toUpperCase()}`),
        idempotency_key: `qtx-${quickTxModal.customer.id}-${Date.now()}`,
      });
    },
    onSuccess: (tx) => {
      showToast('success', 'Khata Updated', 'Customer balance & Excel workbook updated.');
      handleWhatsAppReceiptOutcome(
        tx.whatsapp_receipt,
        { showToast, showTopAlert, dismissTopAlert },
        { triggerBrowserPdfDownload: true }
      );
      setQuickTxModal(null);
      setQuickAmount('');
      setQuickNote('');
      void queryClient.invalidateQueries({ queryKey: ['customers'] });
      void queryClient.invalidateQueries({ queryKey: ['transactions'] });
      void queryClient.invalidateQueries({ queryKey: ['dailyReport'] });
      void queryClient.invalidateQueries({ queryKey: ['customerLedger'] });
      void queryClient.invalidateQueries({ queryKey: ['excelPreview'] });
    },
    onError: (err) => {
      showToast('error', 'Transaction Failed', extractErrorMessage(err));
    },
  });

  const deleteCustomerMutation = useMutation({
    mutationFn: (id: string) => customersApi.delete(id),
    onSuccess: (res) => {
      showToast('success', 'Customer Removed', res.message);
      void queryClient.invalidateQueries({ queryKey: ['customers'] });
      void queryClient.invalidateQueries({ queryKey: ['dailyReport'] });
    },
    onError: (err) => {
      showToast('error', 'Delete Failed', extractErrorMessage(err));
    },
  });

  const buildWhatsAppText = (c: Customer, mode: 'reminder' | 'receipt') => {
    const shopTitle = activeShop?.name || 'DukaanSathi Store';
    if (mode === 'reminder') {
      return (
        `🙏 *Namaste ${c.name} ji*,\n` +
        `*${shopTitle}* se vinamra yaad dila rahe hain ki aapke udhaar khaate mein *${formatINR(
          c.current_balance
        )}* baki hai.\n` +
        `Total Credit: ${formatINR(c.total_credit)} | Paid: ${formatINR(c.total_repaid)}\n` +
        `Kripya suvidhanusar Cash ya UPI se bhugtan karein. Dhanyawad! 🙏`
      );
    }
    return (
      `🧾 *Digital Hisaab Receipt — ${shopTitle}*\n` +
      `Customer: *${c.name}*\n` +
      `Total Credit Taken: ${formatINR(c.total_credit)}\n` +
      `Total Repaid (Jama): ${formatINR(c.total_repaid)}\n` +
      `Current Balance Due: *${formatINR(c.current_balance)}*\n` +
      `Date: ${new Date().toLocaleDateString('en-IN')}\n` +
      `Dhanyawad! Bolkar hisaab, bina rukawat dukaan.`
    );
  };

  const openWhatsAppModal = (c: Customer, mode: 'reminder' | 'receipt' = 'reminder') => {
    setWhatsappModalCustomer(c);
    setWaMode(mode);
    setWaPhone(c.phone || '');
    setWaMessage(buildWhatsAppText(c, mode));
  };

  const handleMarkAsSent = (customerId: string) => {
    const nowStr = new Date().toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit' });
    const next = { ...sentCustomers, [customerId]: nowStr };
    setSentCustomers(next);
    try {
      localStorage.setItem(waSentStorageKey, JSON.stringify(next));
    } catch {
      // ignore
    }
    showToast('success', 'Marked as Sent!', 'WhatsApp receipt/reminder logged.');
    setWhatsappModalCustomer(null);
  };

  const openAddModal = () => {
    setEditingCustomer(null);
    form.reset({
      name: '',
      phone: '',
      address: '',
      notes: '',
      credit_limit: 5000,
      opening_balance: 0,
    });
    setIsAddModalOpen(true);
  };

  const openEditModal = (c: Customer) => {
    setEditingCustomer(c);
    form.reset({
      name: c.name,
      phone: c.phone || '',
      address: c.address || '',
      notes: c.notes || '',
      credit_limit: c.credit_limit ?? 5000,
      opening_balance: 0,
    });
    setIsAddModalOpen(true);
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Customers & Udhaar Khata (ग्राहक खाता)"
        subtitle="Sort by highest pending balance, record Cash/UPI repayments, and send itemized WhatsApp receipts & reminders"
        actions={
          <button
            type="button"
            onClick={openAddModal}
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-[#166534] hover:bg-[#14532D] text-white text-sm font-bold shadow-sm"
          >
            <UserPlus className="w-4 h-4" />
            Add Customer
          </button>
        }
      />

      {/* Search, Due Sorting & Filter Controls */}
      <div className="bg-white rounded-2xl border border-[#E5E7EB] p-4 flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div className="relative flex-1">
          <Search className="w-4 h-4 text-[#667085] absolute left-3.5 top-3" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search customer by name or phone (e.g. Ramesh, Aman, Raju)..."
            className="w-full rounded-xl border border-[#E5E7EB] pl-10 pr-4 py-2 text-sm focus:border-[#166534] focus:outline-none"
          />
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <div className="inline-flex items-center gap-1.5 bg-[#F8FAF7] border border-[#E5E7EB] rounded-xl px-3 py-1.5">
            <ArrowUpDown className="w-3.5 h-3.5 text-[#166534]" />
            <select
              value={sortBy}
              onChange={(e) =>
                setSortBy(e.target.value as 'highest_due' | 'lowest_due' | 'name_asc')
              }
              className="text-xs font-bold text-[#17211B] bg-transparent focus:outline-none"
            >
              <option value="highest_due">Sort: Sabse Zyada Baaki Upar</option>
              <option value="lowest_due">Sort: Lowest Balance First</option>
              <option value="name_asc">Sort: Name (A → Z)</option>
            </select>
          </div>

          <label className="inline-flex items-center gap-2 text-xs font-semibold text-[#17211B] cursor-pointer">
            <input
              type="checkbox"
              checked={onlyWithBalance}
              onChange={(e) => setOnlyWithBalance(e.target.checked)}
              className="rounded text-[#166534] focus:ring-[#166534]"
            />
            <span>Pending Udhaar Only</span>
          </label>
        </div>
      </div>

      {isLoading ? (
        <LoadingSkeleton rows={4} />
      ) : isError ? (
        <ErrorState message={extractErrorMessage(error)} onRetry={() => void refetch()} />
      ) : sortedCustomers.length === 0 ? (
        <EmptyState
          icon={<Users className="w-6 h-6" />}
          title="No customers yet"
          description="Add your first customer manually or speak a command like '<Name> ka khata banao aur usme 50 rupaye jod do' in Voice Copilot."
          action={
            <button
              type="button"
              onClick={openAddModal}
              className="px-4 py-2.5 rounded-xl bg-[#166534] text-white text-xs font-bold"
            >
              + Add First Customer
            </button>
          }
        />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {sortedCustomers.map((c) => (
            <div
              key={c.id}
              className="bg-white rounded-2xl border border-[#E5E7EB] p-5 shadow-sm pro-card-lift flex flex-col justify-between gap-4"
            >
              <div>
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="flex items-center gap-2">
                      <h3 className="text-base font-extrabold text-[#17211B]">{c.name}</h3>
                      {sentCustomers[c.id] && (
                        <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-[#DCFCE7] text-[#15803D]">
                          ✓ Sent {sentCustomers[c.id]}
                        </span>
                      )}
                    </div>
                    {c.phone && (
                      <p className="text-xs text-[#667085] flex items-center gap-1 mt-0.5">
                        <Phone className="w-3 h-3" />
                        {c.phone}
                      </p>
                    )}
                    {c.address && (
                      <p className="text-xs text-[#667085] flex items-center gap-1 mt-0.5">
                        <MapPin className="w-3 h-3" />
                        {c.address}
                      </p>
                    )}
                  </div>
                  <div className="flex items-center gap-1">
                    <button
                      type="button"
                      onClick={() => openEditModal(c)}
                      className="p-1.5 rounded-lg text-[#667085] hover:text-[#17211B] hover:bg-gray-100"
                      aria-label={`Edit ${c.name}`}
                    >
                      <Edit3 className="w-4 h-4" />
                    </button>
                    <button
                      type="button"
                      onClick={() => deleteCustomerMutation.mutate(c.id)}
                      className="p-1.5 rounded-lg text-[#667085] hover:text-[#DC2626] hover:bg-red-50"
                      aria-label={`Delete ${c.name}`}
                    >
                      <Trash2 className="w-4 h-4" />
                    </button>
                  </div>
                </div>

                <div className="mt-4 p-3.5 rounded-xl bg-[#F8FAF7] border border-[#E5E7EB] flex items-center justify-between">
                  <div>
                    <span className="text-[11px] font-bold uppercase tracking-wider text-[#667085] block">
                      Outstanding Udhaar
                    </span>
                    <span
                      className={`text-xl font-extrabold ${
                        c.current_balance > 0 ? 'text-[#D97706]' : 'text-[#15803D]'
                      }`}
                    >
                      {formatINR(c.current_balance)}
                    </span>
                  </div>
                  <div className="text-right text-xs">
                    <span className="text-[#667085] block">Repaid: {formatINR(c.total_repaid)}</span>
                    <span className="text-[#667085] block">Credit: {formatINR(c.total_credit)}</span>
                  </div>
                </div>
              </div>

              <div className="space-y-2 pt-2 border-t border-[#E5E7EB]">
                <div className="grid grid-cols-3 gap-1.5">
                  <button
                    type="button"
                    onClick={() => setQuickTxModal({ customer: c, type: 'credit_sale' })}
                    className="inline-flex items-center justify-center gap-1 py-2 px-2 rounded-xl bg-amber-50 hover:bg-amber-100 text-[#D97706] text-xs font-bold"
                  >
                    <PlusCircle className="w-3.5 h-3.5" />
                    Udhaar
                  </button>
                  <button
                    type="button"
                    onClick={() => setQuickTxModal({ customer: c, type: 'repayment' })}
                    disabled={c.current_balance <= 0}
                    className="inline-flex items-center justify-center gap-1 py-2 px-2 rounded-xl bg-[#DCFCE7] hover:bg-green-200 text-[#15803D] text-xs font-bold disabled:opacity-40"
                  >
                    <MinusCircle className="w-3.5 h-3.5" />
                    Wapas
                  </button>
                  <button
                    type="button"
                    onClick={() => setSelectedLedgerCustomerId(c.id)}
                    className="inline-flex items-center justify-center gap-1 py-2 px-2 rounded-xl bg-gray-100 hover:bg-gray-200 text-[#17211B] text-xs font-bold"
                  >
                    <BookOpen className="w-3.5 h-3.5" />
                    History
                  </button>
                </div>

                {/* One-Tap WhatsApp Receipt & Reminder Button */}
                <button
                  type="button"
                  onClick={() =>
                    openWhatsAppModal(c, c.current_balance > 0 ? 'reminder' : 'receipt')
                  }
                  className="w-full inline-flex items-center justify-center gap-2 py-2 px-3 rounded-xl bg-[#166534] hover:bg-[#14532D] text-white text-xs font-bold shadow-sm"
                >
                  <MessageSquare className="w-3.5 h-3.5 text-[#F59E0B]" />
                  <span>WhatsApp Receipt / Reminder</span>
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* WhatsApp Receipt & Gentle Reminder Preview Modal */}
      <Modal
        isOpen={Boolean(whatsappModalCustomer)}
        onClose={() => setWhatsappModalCustomer(null)}
        title={`WhatsApp Receipt & Reminder — ${whatsappModalCustomer?.name || ''}`}
        subtitle="Preview, edit message & phone number, open wa.me, or mark as sent"
      >
        {whatsappModalCustomer && (
          <div className="space-y-4">
            <div className="grid grid-cols-2 gap-2 p-1 bg-[#F8FAF7] rounded-xl border border-[#E5E7EB]">
              <button
                type="button"
                onClick={() => {
                  setWaMode('reminder');
                  setWaMessage(buildWhatsAppText(whatsappModalCustomer, 'reminder'));
                }}
                className={`py-2 rounded-lg text-xs font-bold ${
                  waMode === 'reminder'
                    ? 'bg-[#166534] text-white'
                    : 'text-[#667085] hover:text-[#17211B]'
                }`}
              >
                Gentle Payment Reminder
              </button>
              <button
                type="button"
                onClick={() => {
                  setWaMode('receipt');
                  setWaMessage(buildWhatsAppText(whatsappModalCustomer, 'receipt'));
                }}
                className={`py-2 rounded-lg text-xs font-bold ${
                  waMode === 'receipt'
                    ? 'bg-[#166534] text-white'
                    : 'text-[#667085] hover:text-[#17211B]'
                }`}
              >
                Itemized Balance Receipt
              </button>
            </div>

            <div>
              <label className="block text-xs font-bold text-[#17211B] mb-1">
                Customer WhatsApp Phone Number (Editable)
              </label>
              <input
                type="text"
                value={waPhone}
                onChange={(e) => setWaPhone(e.target.value)}
                placeholder="10-digit mobile number"
                className="w-full rounded-xl border border-[#E5E7EB] px-3.5 py-2 text-sm font-semibold"
              />
            </div>

            <div>
              <label className="block text-xs font-bold text-[#17211B] mb-1">
                Message Preview (Editable)
              </label>
              <textarea
                rows={6}
                value={waMessage}
                onChange={(e) => setWaMessage(e.target.value)}
                className="w-full rounded-xl border border-[#E5E7EB] p-3 text-xs font-medium bg-[#F8FAF7] leading-relaxed"
              />
            </div>

            <div className="p-3 rounded-xl bg-[#DCFCE7]/50 border border-green-300 text-xs text-[#166534] flex items-start gap-2.5">
              <FileText className="w-4 h-4 shrink-0 mt-0.5" />
              <div>
                <strong>Official PDF Receipt Document Mode:</strong> Clicking{' '}
                <strong>&ldquo;Send PDF Document on WhatsApp&rdquo;</strong> generates{' '}
                <code className="font-mono font-bold">
                  DukaanSathi_Receipt_{whatsappModalCustomer.name.replace(/\s+/g, '_')}.pdf
                </code>
                , copies the PDF Document file directly to your Windows Clipboard, and opens
                WhatsApp — simply press <strong>Ctrl + V</strong> inside the WhatsApp chat to attach
                the PDF Document!
              </div>
            </div>

            <div className="flex flex-wrap items-center justify-between gap-2 pt-2">
              <button
                type="button"
                onClick={async () => {
                  try {
                    const dlRes = await reportsApi.sendWhatsAppReceiptDocument({
                      customer_name: whatsappModalCustomer.name,
                      customer_phone: waPhone,
                      receipt_type:
                        waMode === 'reminder'
                          ? 'Udhaar Payment Reminder Statement'
                          : 'Official Digital Khata Receipt',
                      amount: whatsappModalCustomer.current_balance,
                      total_credit: whatsappModalCustomer.total_credit,
                      total_repaid: whatsappModalCustomer.total_repaid,
                      current_balance: whatsappModalCustomer.current_balance,
                      description: `Khata Statement for ${whatsappModalCustomer.name}`,
                      receipt_id: whatsappModalCustomer.id,
                      caption: waMessage,
                      open_whatsapp: false,
                      skipNativeShare: true,
                    });
                    showToast(
                      'success',
                      'PDF Document Downloaded!',
                      `Saved ${dlRes.fileName}`
                    );
                  } catch (err) {
                    showToast('error', 'PDF Error', extractErrorMessage(err));
                  }
                }}
                className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl border border-[#E5E7EB] text-xs font-bold text-[#17211B] hover:bg-gray-50"
              >
                <FileText className="w-3.5 h-3.5 text-[#166534]" />
                Download PDF Only
              </button>

              <div className="flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  onClick={async () => {
                    const cleanDigits = (waPhone || '').replace(/\D/g, '').slice(-10);
                    if (cleanDigits.length !== 10) {
                      showTopAlert({
                        type: 'warning',
                        title: `Mobile Number Saved Nahi Hai — ${whatsappModalCustomer.name}`,
                        message: `${whatsappModalCustomer.name} ka 10-digit mobile number save nahi hai, isliye WhatsApp par message aur PDF receipt nahi bheji ja saki. Kripya unka mobile number enter karein.`,
                        customerId: whatsappModalCustomer.id,
                        customerName: whatsappModalCustomer.name,
                      });
                      return;
                    }
                    try {
                      const res = await reportsApi.sendWhatsAppReceiptDocument({
                        customer_name: whatsappModalCustomer.name,
                        customer_phone: cleanDigits,
                        receipt_type:
                          waMode === 'reminder'
                            ? 'Udhaar Payment Reminder Statement'
                            : 'Official Digital Khata Receipt',
                        amount: whatsappModalCustomer.current_balance,
                        total_credit: whatsappModalCustomer.total_credit,
                        total_repaid: whatsappModalCustomer.total_repaid,
                        current_balance: whatsappModalCustomer.current_balance,
                        description: `Khata Statement for ${whatsappModalCustomer.name}`,
                        receipt_id: whatsappModalCustomer.id,
                        caption: waMessage,
                        open_whatsapp: true,
                      });
                      showToast(
                        'success',
                        res.sharedNatively
                          ? 'PDF Shared Successfully!'
                          : res.clipboardCopied
                          ? 'PDF Downloaded, Copied & WhatsApp Opened!'
                          : 'PDF Downloaded & WhatsApp Opened!',
                        res.sharedNatively
                          ? `${res.fileName} shared via native share sheet.`
                          : res.clipboardCopied
                          ? `${res.fileName} downloaded locally & copied to clipboard — press Ctrl + V inside WhatsApp to attach!`
                          : `${res.fileName} downloaded locally — attach it directly inside the opened WhatsApp chat.`
                      );
                    } catch (err) {
                      showToast('error', 'WhatsApp PDF Error', extractErrorMessage(err));
                    }
                  }}
                  className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-bold shadow-sm"
                >
                  <ExternalLink className="w-3.5 h-3.5" />
                  Send PDF Document on WhatsApp
                </button>

                <button
                  type="button"
                  onClick={() => handleMarkAsSent(whatsappModalCustomer.id)}
                  className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-[#166534] hover:bg-[#14532D] text-white text-xs font-bold"
                >
                  <CheckCircle2 className="w-3.5 h-3.5" />
                  Mark as Sent
                </button>
              </div>
            </div>
          </div>
        )}
      </Modal>

      {/* Add / Edit Customer Modal */}
      <Modal
        isOpen={isAddModalOpen}
        onClose={() => setIsAddModalOpen(false)}
        title={editingCustomer ? `Edit ${editingCustomer.name}` : 'Add New Customer'}
      >
        <form
          onSubmit={form.handleSubmit((values) =>
            editingCustomer
              ? updateMutation.mutate({ id: editingCustomer.id, values })
              : createMutation.mutate(values)
          )}
          className="space-y-4"
        >
          <div>
            <label className="block text-xs font-bold text-[#17211B] mb-1">Customer Name *</label>
            <input
              type="text"
              {...form.register('name')}
              placeholder="e.g. Ramesh Kumar"
              className="w-full rounded-xl border border-[#E5E7EB] px-3.5 py-2.5 text-sm"
            />
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-bold text-[#17211B] mb-1">Phone Number</label>
              <input
                type="text"
                {...form.register('phone')}
                placeholder="9876543210"
                className="w-full rounded-xl border border-[#E5E7EB] px-3.5 py-2.5 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-bold text-[#17211B] mb-1">
                Credit Limit (₹)
              </label>
              <input
                type="number"
                {...form.register('credit_limit')}
                className="w-full rounded-xl border border-[#E5E7EB] px-3.5 py-2.5 text-sm"
              />
            </div>
          </div>

          {!editingCustomer && (
            <div>
              <label className="block text-xs font-bold text-[#17211B] mb-1">
                Opening Udhaar Balance (₹)
              </label>
              <input
                type="number"
                step="0.01"
                {...form.register('opening_balance')}
                className="w-full rounded-xl border border-[#E5E7EB] px-3.5 py-2.5 text-sm"
              />
            </div>
          )}

          <div>
            <label className="block text-xs font-bold text-[#17211B] mb-1">Address</label>
            <input
              type="text"
              {...form.register('address')}
              placeholder="Locality / Landmark"
              className="w-full rounded-xl border border-[#E5E7EB] px-3.5 py-2.5 text-sm"
            />
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={() => setIsAddModalOpen(false)}
              className="px-4 py-2.5 rounded-xl border border-[#E5E7EB] text-xs font-bold"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={createMutation.isPending || updateMutation.isPending}
              className="px-5 py-2.5 rounded-xl bg-[#166534] text-white text-xs font-bold"
            >
              {editingCustomer ? 'Save Changes' : 'Add Customer'}
            </button>
          </div>
        </form>
      </Modal>

      {/* Quick Udhaar / Repayment Modal */}
      <Modal
        isOpen={Boolean(quickTxModal)}
        onClose={() => setQuickTxModal(null)}
        title={
          quickTxModal?.type === 'credit_sale'
            ? `Add Udhaar — ${quickTxModal.customer.name}`
            : `Quick Repayment — ${quickTxModal?.customer.name}`
        }
        subtitle={`Current Udhaar Balance: ${formatINR(quickTxModal?.customer.current_balance)}`}
      >
        <div className="space-y-4">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-bold text-[#17211B] mb-1">Amount (₹) *</label>
              <input
                type="number"
                min="1"
                step="0.01"
                value={quickAmount}
                onChange={(e) => setQuickAmount(e.target.value)}
                placeholder="Enter ₹"
                className="w-full rounded-xl border border-[#E5E7EB] px-3.5 py-2.5 text-sm font-bold"
              />
            </div>
            {quickTxModal?.type === 'repayment' && (
              <div>
                <label className="block text-xs font-bold text-[#17211B] mb-1">Payment Mode</label>
                <select
                  value={quickPaymentMode}
                  onChange={(e) => setQuickPaymentMode(e.target.value as 'cash' | 'upi')}
                  className="w-full rounded-xl border border-[#E5E7EB] px-3.5 py-2.5 text-sm font-bold bg-white"
                >
                  <option value="cash">Cash (Nagad)</option>
                  <option value="upi">UPI / QR</option>
                </select>
              </div>
            )}
          </div>
          <div>
            <label className="block text-xs font-bold text-[#17211B] mb-1">
              Items / Description
            </label>
            <input
              type="text"
              value={quickNote}
              onChange={(e) => setQuickNote(e.target.value)}
              placeholder="e.g. 2kg Chini aur 1kg Toor Dal"
              className="w-full rounded-xl border border-[#E5E7EB] px-3.5 py-2.5 text-sm"
            />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={() => setQuickTxModal(null)}
              className="px-4 py-2 rounded-xl border border-[#E5E7EB] text-xs font-bold"
            >
              Cancel
            </button>
            <button
              type="button"
              onClick={() => quickTxMutation.mutate()}
              disabled={!quickAmount || Number(quickAmount) <= 0 || quickTxMutation.isPending}
              className="px-5 py-2 rounded-xl bg-[#166534] text-white text-xs font-bold disabled:opacity-50"
            >
              {quickTxMutation.isPending ? 'Saving...' : 'Confirm Entry'}
            </button>
          </div>
        </div>
      </Modal>

      {/* Customer Transaction History Modal */}
      <Modal
        isOpen={Boolean(selectedLedgerCustomerId)}
        onClose={() => setSelectedLedgerCustomerId(null)}
        title={
          ledgerData ? `${ledgerData.customer.name} — Transaction History` : 'Customer History'
        }
        subtitle={
          ledgerData
            ? `Remaining Due: ${formatINR(ledgerData.customer.current_balance)} • Total Credit: ${formatINR(
                ledgerData.customer.total_credit
              )} • Paid: ${formatINR(ledgerData.customer.total_repaid)}`
            : undefined
        }
      >
        {ledgerLoading || !ledgerData ? (
          <p className="text-xs text-[#667085]">Loading ledger entries...</p>
        ) : ledgerData.transactions.length === 0 ? (
          <p className="text-xs text-[#667085]">No transactions recorded for this customer yet.</p>
        ) : (
          <div className="divide-y divide-[#E5E7EB] max-h-96 overflow-y-auto">
            {ledgerData.transactions.map((tx) => (
              <div
                key={tx.id}
                className={`py-3 flex items-center justify-between gap-2 ${
                  tx.is_reversed ? 'opacity-50 line-through' : ''
                }`}
              >
                <div>
                  <span className="text-xs font-bold uppercase text-[#17211B]">
                    {tx.transaction_type.replace('_', ' ')} ({tx.payment_mode.toUpperCase()})
                  </span>
                  <p className="text-xs text-[#667085]">{tx.description || 'Entry'}</p>
                  <p className="text-[11px] text-[#667085]">{formatDateTime(tx.created_at)}</p>
                </div>
                <div className="text-right">
                  <span
                    className={`text-sm font-extrabold ${
                      tx.transaction_type === 'repayment' ? 'text-[#15803D]' : 'text-[#D97706]'
                    }`}
                  >
                    {tx.transaction_type === 'repayment' ? '-' : '+'}
                    {formatINR(tx.amount)}
                  </span>
                  {tx.customer_balance_after !== null && (
                    <span className="block text-[11px] text-[#667085]">
                      Bal: {formatINR(tx.customer_balance_after)}
                    </span>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </Modal>
    </div>
  );
};
