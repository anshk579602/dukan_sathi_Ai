import React, { useState, useEffect, useRef } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import {
  BarChart3,
  Printer,
  ShieldCheck,
  Store,
  Sparkles,
  TrendingUp,
  BookOpen,
  FileSpreadsheet,
  Download,
  Upload,
  RefreshCw,
} from 'lucide-react';
import { reportsApi, authApi, extractErrorMessage } from '../services/api';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import {
  PageHeader,
  MetricCard,
  LoadingSkeleton,
  ErrorState,
  formatINR,
} from '../components/ui/CommonUI';

export const ReportsPage: React.FC = () => {
  const { showToast } = useToast();
  const [days, setDays] = useState<number>(7);
  const [downloading, setDownloading] = useState(false);

  const {
    data: salesData,
    isLoading: salesLoading,
    isError: salesError,
    error: sErr,
  } = useQuery({
    queryKey: ['salesReport', days],
    queryFn: () => reportsApi.sales(days),
  });

  const { data: udhaarData, isLoading: udhaarLoading } = useQuery({
    queryKey: ['udhaarReport'],
    queryFn: () => reportsApi.udhaar(),
  });

  const { data: excelInfo, refetch: refetchExcel } = useQuery({
    queryKey: ['excelStatus'],
    queryFn: () => reportsApi.excelStatus(),
  });

  const handleDownloadExcel = async () => {
    setDownloading(true);
    try {
      const res = await reportsApi.openLiveExcel();
      showToast('success', 'Live Excel Updated & Opened', res.message);
      void refetchExcel();
    } catch (err) {
      showToast('error', 'Excel Error', extractErrorMessage(err));
    } finally {
      setDownloading(false);
    }
  };

  if (salesLoading || udhaarLoading) {
    return (
      <div className="space-y-6">
        <PageHeader title="Business Reports & Daily Closing Summary" />
        <LoadingSkeleton rows={5} />
      </div>
    );
  }

  if (salesError || !salesData || !udhaarData) {
    return (
      <div className="space-y-6">
        <PageHeader title="Business Reports" />
        <ErrorState message={extractErrorMessage(sErr)} />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Business Reports & Daily Closing (रिपोर्ट्स)"
        subtitle="Cash & credit sales are accounted separately — credit sales are never treated as cash received"
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <select
              value={days}
              onChange={(e) => setDays(Number(e.target.value))}
              className="rounded-xl border border-[#E5E7EB] px-3 py-2 text-xs font-bold bg-white"
            >
              <option value={7}>Last 7 Days</option>
              <option value={14}>Last 14 Days</option>
              <option value={30}>Last 30 Days</option>
            </select>
            <button
              type="button"
              onClick={() => void handleDownloadExcel()}
              disabled={downloading}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-[#DCFCE7] border border-green-300 text-[#166534] text-xs font-bold hover:bg-green-200"
            >
              <FileSpreadsheet className="w-3.5 h-3.5" />
              {downloading ? 'Exporting...' : 'Download Excel (.xlsx)'}
            </button>
            <button
              type="button"
              onClick={() => window.print()}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-[#166534] text-white text-xs font-bold"
            >
              <Printer className="w-3.5 h-3.5" />
              Print Closing Report
            </button>
          </div>
        }
      />

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <MetricCard
          label={`${days}-Day Total Sales`}
          value={formatINR(salesData.totals.total_sales)}
          sublabel={`Cash: ${formatINR(salesData.totals.cash_sales)}`}
          icon={<TrendingUp className="w-6 h-6" />}
          tone="green"
        />
        <MetricCard
          label={`${days}-Day Credit Sales`}
          value={formatINR(salesData.totals.credit_sales)}
          sublabel="Sold on Khata (Udhaar)"
          icon={<BookOpen className="w-6 h-6" />}
          tone="orange"
        />
        <MetricCard
          label="Udhaar Recovery Rate"
          value={`${udhaarData.recovery_rate_percent}%`}
          sublabel={`Repaid: ${formatINR(udhaarData.total_repaid)} of ${formatINR(
            udhaarData.total_credit_extended
          )}`}
          icon={<BarChart3 className="w-6 h-6" />}
          tone="green"
        />
        <MetricCard
          label="Total Pending Udhaar"
          value={formatINR(udhaarData.total_outstanding_udhaar)}
          sublabel={`${udhaarData.customers_with_balance_count} customer(s) due`}
          icon={<BookOpen className="w-6 h-6" />}
          tone="orange"
        />
      </div>

      {/* Excel Workbook Sheets Breakdown */}
      {excelInfo && (
        <div className="bg-white rounded-2xl border border-[#E5E7EB] p-5 shadow-sm">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div>
              <h3 className="text-base font-bold text-[#17211B] flex items-center gap-2">
                <FileSpreadsheet className="w-5 h-5 text-[#166534]" />
                <span>Persistent Excel Workbook ({excelInfo.file_name})</span>
              </h3>
              <p className="text-xs text-[#667085] mt-0.5">
                Stored on disk at:{' '}
                <code className="font-mono text-[#17211B] bg-gray-100 px-1.5 py-0.5 rounded">
                  {excelInfo.file_path}
                </code>{' '}
                ({excelInfo.size_kb} KB)
              </p>
            </div>
            <div className="flex flex-wrap gap-1.5">
              {excelInfo.sheets.map((sheet) => (
                <span
                  key={sheet}
                  className="px-2.5 py-1 rounded-lg bg-[#F8FAF7] border border-[#E5E7EB] text-xs font-semibold text-[#166534]"
                >
                  📄 {sheet}
                </span>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* Day-by-Day Closing Summary Table */}
      <div className="bg-white rounded-2xl border border-[#E5E7EB] p-5 shadow-sm overflow-x-auto">
        <h3 className="text-base font-bold text-[#17211B] mb-1">
          Day-by-Day Cash vs. Credit Closing Summary
        </h3>
        <p className="text-xs text-[#667085] mb-4">
          Formula: Net Cash Movement = (Cash Sales + Udhaar Payments Collected) - Expenses
        </p>
        <table className="w-full text-left border-collapse">
          <thead>
            <tr className="border-b border-[#E5E7EB] bg-[#F8FAF7] text-[11px] font-bold uppercase tracking-wider text-[#667085]">
              <th className="py-3 px-4">Date</th>
              <th className="py-3 px-4 text-right">Cash Sales</th>
              <th className="py-3 px-4 text-right">Credit Sales (Udhaar)</th>
              <th className="py-3 px-4 text-right">Total Sales</th>
              <th className="py-3 px-4 text-right">Payments Collected</th>
              <th className="py-3 px-4 text-right">Expenses</th>
              <th className="py-3 px-4 text-right">Net Cash Inflow</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#E5E7EB] text-sm">
            {salesData.series.map((row) => (
              <tr key={row.date} className="hover:bg-gray-50">
                <td className="py-3 px-4 font-semibold text-xs">{row.date}</td>
                <td className="py-3 px-4 text-right font-semibold text-[#15803D]">
                  {formatINR(row.cash_sales)}
                </td>
                <td className="py-3 px-4 text-right font-semibold text-[#D97706]">
                  {formatINR(row.credit_sales)}
                </td>
                <td className="py-3 px-4 text-right font-bold">{formatINR(row.total_sales)}</td>
                <td className="py-3 px-4 text-right font-semibold text-[#166534]">
                  {formatINR(row.payments_collected)}
                </td>
                <td className="py-3 px-4 text-right text-[#DC2626]">{formatINR(row.expenses)}</td>
                <td className="py-3 px-4 text-right font-extrabold text-[#17211B]">
                  {formatINR(row.net_cash)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
};

export const SettingsPage: React.FC = () => {
  const { activeShop, refreshUser } = useAuth();
  const { showToast } = useToast();
  const queryClient = useQueryClient();
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const [name, setName] = useState(activeShop?.name || '');
  const [category, setCategory] = useState(activeShop?.category || 'Kirana & General Store');
  const [phone, setPhone] = useState(activeShop?.phone || '');
  const [address, setAddress] = useState(activeShop?.address || '');
  const [gstNumber, setGstNumber] = useState(activeShop?.gst_number || '');
  const [allowOverpayment, setAllowOverpayment] = useState(
    Boolean(activeShop?.allow_overpayment)
  );

  useEffect(() => {
    if (activeShop) {
      setName(activeShop.name || '');
      setCategory(activeShop.category || 'Kirana & General Store');
      setPhone(activeShop.phone || '');
      setAddress(activeShop.address || '');
      setGstNumber(activeShop.gst_number || '');
      setAllowOverpayment(Boolean(activeShop.allow_overpayment));
    }
  }, [activeShop]);

  const { data: excelInfo, refetch: refetchExcel } = useQuery({
    queryKey: ['excelStatus'],
    queryFn: () => reportsApi.excelStatus(),
  });

  const updateShopMutation = useMutation({
    mutationFn: () =>
      authApi.updateShop({
        name,
        category,
        phone,
        address,
        gst_number: gstNumber,
        allow_overpayment: allowOverpayment,
      }),
    onSuccess: async () => {
      await refreshUser();
      showToast('success', 'Shop Settings Saved', 'Your dukaan profile has been updated.');
    },
    onError: (err) => {
      showToast('error', 'Failed to update settings', extractErrorMessage(err));
    },
  });

  const seedDemoMutation = useMutation({
    mutationFn: () => authApi.seedDemo(),
    onSuccess: (res) => {
      showToast('success', 'Demo Data Loaded', res.message);
      void queryClient.invalidateQueries();
    },
    onError: (err) => {
      showToast('error', 'Seed Failed', extractErrorMessage(err));
    },
  });

  const syncExcelMutation = useMutation({
    mutationFn: () => reportsApi.syncExcel(),
    onSuccess: (res) => {
      showToast('success', 'Excel File Updated on Disk!', res.message);
      void refetchExcel();
    },
    onError: (err) => {
      showToast('error', 'Excel Sync Error', extractErrorMessage(err));
    },
  });

  const importExcelMutation = useMutation({
    mutationFn: (file: File) => reportsApi.importExcel(file),
    onSuccess: (res) => {
      showToast(
        'success',
        'Excel Data Imported!',
        `Added ${res.added_customers} customer(s) and ${res.added_products} product(s).`
      );
      void queryClient.invalidateQueries();
    },
    onError: (err) => {
      showToast('error', 'Excel Import Failed', extractErrorMessage(err));
    },
  });

  return (
    <div className="space-y-6 max-w-3xl">
      <PageHeader
        title="Dukaan Settings & Excel Storage (सेटिंग्स)"
        subtitle="Configure shop details, udhaar repayment policies, and Excel (.xlsx) file persistence"
      />

      {/* Excel File Storage & Import/Export Card */}
      <div className="bg-white rounded-2xl border-2 border-[#166534] p-6 shadow-sm space-y-4">
        <div className="flex items-center justify-between pb-3 border-b border-[#E5E7EB]">
          <div className="flex items-center gap-2.5">
            <FileSpreadsheet className="w-5 h-5 text-[#166534]" />
            <div>
              <h3 className="text-base font-bold text-[#17211B]">
                Microsoft Excel (.xlsx) Data Storage & Auto-Sync
              </h3>
              <p className="text-xs text-[#667085]">
                All customers, transactions, inventory, expenses & voice logs are automatically
                stored in an Excel workbook.
              </p>
            </div>
          </div>
          <span className="px-2.5 py-1 rounded-full text-xs font-bold bg-[#DCFCE7] text-[#15803D]">
            Auto-Sync Active
          </span>
        </div>

        <div className="p-3.5 rounded-xl bg-[#F8FAF7] border border-[#E5E7EB] text-xs space-y-1.5">
          <div className="flex justify-between">
            <span className="text-[#667085] font-semibold">Local Excel File Location:</span>
            <code className="font-mono font-bold text-[#17211B]">
              {excelInfo?.file_path || 'dukaansathi_store_data.xlsx'}
            </code>
          </div>
          <div className="flex justify-between">
            <span className="text-[#667085] font-semibold">Worksheets Included:</span>
            <span className="text-[#166534] font-bold">
              Daily_Summary, Customers_Khata, Transactions_Ledger, Inventory_Stock, Expenses,
              Voice_Commands_Log
            </span>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <button
            type="button"
            onClick={() => void reportsApi.openLiveExcel()}
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-[#166534] hover:bg-[#14532D] text-white text-xs font-bold shadow-sm"
          >
            <Download className="w-4 h-4" />
            Open Live Excel File (.xlsx)
          </button>

          <button
            type="button"
            onClick={() => syncExcelMutation.mutate()}
            disabled={syncExcelMutation.isPending}
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-[#DCFCE7] hover:bg-green-200 text-[#166534] text-xs font-bold"
          >
            <RefreshCw className={`w-4 h-4 ${syncExcelMutation.isPending ? 'animate-spin' : ''}`} />
            {syncExcelMutation.isPending ? 'Syncing...' : 'Force Save to Disk Excel Now'}
          </button>

          <input
            ref={fileInputRef}
            type="file"
            accept=".xlsx"
            className="hidden"
            onChange={(e) => {
              const f = e.target.files?.[0];
              if (f) {
                importExcelMutation.mutate(f);
                e.target.value = '';
              }
            }}
          />
          <button
            type="button"
            onClick={() => fileInputRef.current?.click()}
            disabled={importExcelMutation.isPending}
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-white border border-[#E5E7EB] hover:border-[#166534] text-[#17211B] text-xs font-bold"
          >
            <Upload className="w-4 h-4 text-[#166534]" />
            {importExcelMutation.isPending ? 'Importing...' : 'Import from Excel (.xlsx)'}
          </button>
        </div>
      </div>

      {/* Shop Profile & Khata Rules */}
      <div className="bg-white rounded-2xl border border-[#E5E7EB] p-6 shadow-sm space-y-4">
        <div className="flex items-center gap-2.5 pb-3 border-b border-[#E5E7EB]">
          <Store className="w-5 h-5 text-[#166534]" />
          <h3 className="text-base font-bold text-[#17211B]">Shop Profile & Khata Rules</h3>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-bold text-[#17211B] mb-1">Dukaan Name</label>
            <input
              type="text"
              value={name}
              onChange={(e) => setName(e.target.value)}
              className="w-full rounded-xl border border-[#E5E7EB] px-3.5 py-2.5 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-bold text-[#17211B] mb-1">Category</label>
            <input
              type="text"
              value={category}
              onChange={(e) => setCategory(e.target.value)}
              className="w-full rounded-xl border border-[#E5E7EB] px-3.5 py-2.5 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-bold text-[#17211B] mb-1">Shop Phone</label>
            <input
              type="text"
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
              className="w-full rounded-xl border border-[#E5E7EB] px-3.5 py-2.5 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-bold text-[#17211B] mb-1">
              GSTIN (Optional)
            </label>
            <input
              type="text"
              value={gstNumber}
              onChange={(e) => setGstNumber(e.target.value)}
              placeholder="e.g. 07ABCDE1234F1Z5"
              className="w-full rounded-xl border border-[#E5E7EB] px-3.5 py-2.5 text-sm"
            />
          </div>
        </div>

        <div>
          <label className="block text-xs font-bold text-[#17211B] mb-1">Shop Address</label>
          <input
            type="text"
            value={address}
            onChange={(e) => setAddress(e.target.value)}
            className="w-full rounded-xl border border-[#E5E7EB] px-3.5 py-2.5 text-sm"
          />
        </div>

        <label className="flex items-start gap-2.5 p-3.5 rounded-xl bg-[#F8FAF7] border border-[#E5E7EB] cursor-pointer">
          <input
            type="checkbox"
            checked={allowOverpayment}
            onChange={(e) => setAllowOverpayment(e.target.checked)}
            className="mt-0.5 rounded text-[#166534] focus:ring-[#166534]"
          />
          <div className="text-xs">
            <strong className="text-[#17211B] block">
              Allow Customer Overpayment (Advance Deposit)
            </strong>
            <span className="text-[#667085]">
              By default, repayments cannot exceed a customer&apos;s outstanding udhaar balance.
              Enable this only if you allow advance customer deposits.
            </span>
          </div>
        </label>

        <div className="flex justify-end pt-2">
          <button
            type="button"
            onClick={() => updateShopMutation.mutate()}
            disabled={updateShopMutation.isPending}
            className="px-5 py-2.5 rounded-xl bg-[#166534] hover:bg-[#14532D] text-white text-xs font-bold"
          >
            {updateShopMutation.isPending ? 'Saving...' : 'Save Settings'}
          </button>
        </div>
      </div>

      {/* Hackathon Demo Dataset Loader */}
      <div className="bg-white rounded-2xl border border-[#E5E7EB] p-6 shadow-sm flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div className="space-y-1">
          <div className="flex items-center gap-2">
            <Sparkles className="w-4 h-4 text-[#F59E0B]" />
            <h4 className="text-sm font-bold text-[#17211B]">
              Hackathon Sample Dataset (Development / Demo Mode)
            </h4>
          </div>
          <p className="text-xs text-[#667085]">
            If your shop is currently empty, click here to add Ramesh, Aman, Chini, Toor Dal, and
            Pyaj so you can demonstrate the multi-action voice command immediately.
          </p>
        </div>
        <button
          type="button"
          onClick={() => seedDemoMutation.mutate()}
          disabled={seedDemoMutation.isPending}
          className="px-4 py-2.5 rounded-xl bg-[#FEF3C7] border border-[#F59E0B] text-[#17211B] text-xs font-bold shrink-0 hover:bg-amber-200/70"
        >
          {seedDemoMutation.isPending ? 'Loading...' : 'Load Demo Customers & Stock'}
        </button>
      </div>

      <div className="bg-white rounded-2xl border border-[#E5E7EB] p-5 flex items-center gap-3 text-xs text-[#667085]">
        <ShieldCheck className="w-5 h-5 text-[#166534] shrink-0" />
        <span>
          <strong>Security & Data Isolation:</strong> Every customer, product, transaction, and
          voice log is bound to Shop ID <code className="font-mono">{activeShop?.id}</code> and
          protected by JWT Bearer authorization.
        </span>
      </div>
    </div>
  );
};
