import React, { useRef } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  FileSpreadsheet,
  Download,
  Upload,
  RefreshCw,
  ExternalLink,
  CheckCircle2,
} from 'lucide-react';
import { reportsApi, extractErrorMessage } from '../services/api';
import { useToast } from '../context/ToastContext';
import { PageHeader } from '../components/ui/CommonUI';
import { LiveExcelViewer } from '../components/excel/LiveExcelViewer';

export const ExcelManagerPage: React.FC = () => {
  const { showToast } = useToast();
  const queryClient = useQueryClient();
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const { data: excelInfo, refetch: refetchStatus } = useQuery({
    queryKey: ['excelStatus'],
    queryFn: () => reportsApi.excelStatus(),
  });

  const syncMutation = useMutation({
    mutationFn: () => reportsApi.syncExcel(),
    onSuccess: (res) => {
      showToast('success', 'Excel Updated In-Place!', res.message);
      void refetchStatus();
      void queryClient.invalidateQueries({ queryKey: ['excelPreview'] });
    },
    onError: (err) => {
      showToast('error', 'Sync Failed', extractErrorMessage(err));
    },
  });

  const openExcelMutation = useMutation({
    mutationFn: () => reportsApi.openLiveExcel(),
    onSuccess: (res) => {
      showToast('success', 'Opened in Microsoft Excel', res.message);
      void refetchStatus();
    },
    onError: (err) => {
      showToast('error', 'Open Failed', extractErrorMessage(err));
    },
  });

  const importMutation = useMutation({
    mutationFn: (file: File) => reportsApi.importExcel(file),
    onSuccess: (res) => {
      showToast(
        'success',
        'Excel Data Imported!',
        `Imported ${res.added_customers} customer(s) and ${res.added_products} product(s).`
      );
      void queryClient.invalidateQueries();
    },
    onError: (err) => {
      showToast('error', 'Import Failed', extractErrorMessage(err));
    },
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title="Excel Sheet Studio — View, Edit & Download (.xlsx)"
        subtitle="Dedicated section to view all 6 worksheets, edit customer/stock rows inline, and sync directly with Downloads/dukaansathi_store_data.xlsx"
        badge="IN-PLACE AUTO-SYNC"
      />

      {/* Action Control Panel */}
      <div className="bg-white rounded-2xl border border-[#E5E7EB] p-5 shadow-sm flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div className="space-y-1">
          <div className="flex items-center gap-2">
            <FileSpreadsheet className="w-5 h-5 text-[#166534]" />
            <h3 className="text-sm font-extrabold text-[#17211B]">
              Synced Local File: {excelInfo?.file_name || 'dukaansathi_store_data.xlsx'}
            </h3>
            <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-bold bg-[#DCFCE7] text-[#15803D]">
              <CheckCircle2 className="w-3 h-3" />
              Auto-Updating
            </span>
          </div>
          <p className="text-xs text-[#667085]">
            Location:{' '}
            <code className="font-mono bg-gray-100 px-1.5 py-0.5 rounded text-[#17211B]">
              {excelInfo?.file_path || 'Downloads\\dukaansathi_store_data.xlsx'}
            </code>{' '}
            • Click <strong>&ldquo;Edit Row&rdquo;</strong> inside the table below to update values
            directly!
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <button
            type="button"
            onClick={() => openExcelMutation.mutate()}
            disabled={openExcelMutation.isPending}
            className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl bg-[#F59E0B] hover:bg-[#D97706] text-[#17211B] text-xs font-extrabold shadow-sm"
          >
            <ExternalLink className="w-4 h-4" />
            {openExcelMutation.isPending ? 'Opening...' : 'Open in Microsoft Excel'}
          </button>

          <button
            type="button"
            onClick={() => syncMutation.mutate()}
            disabled={syncMutation.isPending}
            className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl bg-[#DCFCE7] hover:bg-green-200 text-[#166534] text-xs font-bold"
          >
            <RefreshCw className={`w-4 h-4 ${syncMutation.isPending ? 'animate-spin' : ''}`} />
            {syncMutation.isPending ? 'Updating...' : 'Update In-Place Now'}
          </button>

          <button
            type="button"
            onClick={() => void reportsApi.downloadExcel()}
            className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl bg-[#166534] hover:bg-[#14532D] text-white text-xs font-bold shadow-sm"
          >
            <Download className="w-4 h-4" />
            Download .xlsx Copy
          </button>

          <input
            ref={fileInputRef}
            type="file"
            accept=".xlsx"
            className="hidden"
            onChange={(e) => {
              const f = e.target.files?.[0];
              if (f) {
                importMutation.mutate(f);
                e.target.value = '';
              }
            }}
          />
          <button
            type="button"
            onClick={() => fileInputRef.current?.click()}
            disabled={importMutation.isPending}
            className="inline-flex items-center gap-1.5 px-3.5 py-2.5 rounded-xl bg-white border border-[#E5E7EB] hover:border-[#166534] text-[#17211B] text-xs font-bold"
          >
            <Upload className="w-4 h-4 text-[#166534]" />
            {importMutation.isPending ? 'Importing...' : 'Import .xlsx'}
          </button>
        </div>
      </div>

      {/* Interactive Multi-Sheet Live Excel Editor & Viewer */}
      <LiveExcelViewer />
    </div>
  );
};
