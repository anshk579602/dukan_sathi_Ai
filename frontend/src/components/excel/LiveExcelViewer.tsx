import React, { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import {
  FileSpreadsheet,
  RefreshCw,
  ExternalLink,
  Download,
  Search,
  CheckCircle2,
  Edit3,
  Save,
  X,
} from 'lucide-react';
import { reportsApi, extractErrorMessage, handleWhatsAppReceiptOutcome } from '../../services/api';
import { useToast } from '../../context/ToastContext';

const SHEET_DISPLAY_NAMES: Record<string, string> = {
  Customers_Khata: '📒 Customers_Khata (ग्राहक उधार)',
  Transactions_Ledger: '🧾 Transactions_Ledger (लेनदेन)',
  Inventory_Stock: '📦 Inventory_Stock (स्टॉक)',
  Daily_Summary: '📊 Daily_Summary (आज का हिसाब)',
  Expenses: '💸 Expenses (खर्चे)',
  Voice_Commands_Log: '🎙️ Voice_Commands_Log',
};

export const LiveExcelViewer: React.FC = () => {
  const { showToast, showTopAlert, dismissTopAlert } = useToast();
  const queryClient = useQueryClient();
  const [activeSheet, setActiveSheet] = useState<string>('Customers_Khata');
  const [searchQuery, setSearchQuery] = useState<string>('');
  const [openingDesktop, setOpeningDesktop] = useState<boolean>(false);

  // Inline Excel Row Editing State
  const [editingRowId, setEditingRowId] = useState<string | null>(null);
  const [editValues, setEditValues] = useState<{
    name: string;
    phone: string;
    balance: string;
    notes: string;
    stock: string;
    purchase_price: string;
    selling_price: string;
  }>({
    name: '',
    phone: '',
    balance: '',
    notes: '',
    stock: '',
    purchase_price: '',
    selling_price: '',
  });

  const {
    data: excelData,
    isLoading,
    refetch,
    isFetching,
  } = useQuery({
    queryKey: ['excelPreview'],
    queryFn: () => reportsApi.excelPreview(),
  });

  const updateRowMutation = useMutation({
    mutationFn: (payload: {
      sheet: 'Customers_Khata' | 'Inventory_Stock';
      id: string;
      name?: string;
      phone?: string;
      balance?: number;
      notes?: string;
      stock?: number;
      purchase_price?: number;
      selling_price?: number;
    }) => reportsApi.updateExcelRow(payload),
    onSuccess: (res) => {
      showToast('success', 'Excel Row Updated In-Place!', res.message);
      handleWhatsAppReceiptOutcome(
        res.whatsapp_receipt,
        { showToast, showTopAlert, dismissTopAlert },
        { triggerBrowserPdfDownload: true }
      );
      setEditingRowId(null);
      void refetch();
      void queryClient.invalidateQueries({ queryKey: ['customers'] });
      void queryClient.invalidateQueries({ queryKey: ['products'] });
      void queryClient.invalidateQueries({ queryKey: ['dailyReport'] });
    },
    onError: (err) => {
      showToast('error', 'Update Failed', extractErrorMessage(err));
    },
  });

  const handleOpenInDesktopExcel = async () => {
    setOpeningDesktop(true);
    try {
      const res = await reportsApi.openLiveExcel();
      showToast('success', 'Opened in Microsoft Excel', res.message);
      void refetch();
    } catch (err) {
      showToast('error', 'Could not open Excel', extractErrorMessage(err));
    } finally {
      setOpeningDesktop(false);
    }
  };

  const handleDownloadCopy = async () => {
    try {
      await reportsApi.downloadExcel();
      showToast('success', 'Excel File Downloaded', 'Saved dukaansathi_store_data.xlsx');
    } catch (err) {
      showToast('error', 'Download Failed', extractErrorMessage(err));
    }
  };

  const sheetNames = excelData?.sheet_names || [
    'Customers_Khata',
    'Transactions_Ledger',
    'Inventory_Stock',
    'Daily_Summary',
    'Expenses',
  ];
  const currentSheetKey = sheetNames.includes(activeSheet) ? activeSheet : sheetNames[0];
  const currentSheet = excelData?.sheets?.[currentSheetKey];
  const isEditableSheet =
    currentSheetKey === 'Customers_Khata' || currentSheetKey === 'Inventory_Stock';

  const filteredRows = (currentSheet?.rows || []).filter((row) => {
    if (!searchQuery.trim()) return true;
    const q = searchQuery.toLowerCase();
    return row.some((cell) => String(cell ?? '').toLowerCase().includes(q));
  });

  const startEditingRow = (row: (string | number)[]) => {
    const rowId = String(row[0] ?? '');
    setEditingRowId(rowId);
    if (currentSheetKey === 'Customers_Khata') {
      setEditValues({
        name: String(row[1] ?? ''),
        phone: String(row[2] ?? ''),
        balance: String(row[3] ?? '0'),
        notes: String(row[8] ?? ''),
        stock: '',
        purchase_price: '',
        selling_price: '',
      });
    } else if (currentSheetKey === 'Inventory_Stock') {
      setEditValues({
        name: String(row[1] ?? ''),
        phone: '',
        balance: '',
        notes: '',
        stock: String(row[5] ?? '0'),
        purchase_price: String(row[7] ?? '0'),
        selling_price: String(row[8] ?? '0'),
      });
    }
  };

  const saveEditedRow = (rowId: string) => {
    if (currentSheetKey === 'Customers_Khata') {
      updateRowMutation.mutate({
        sheet: 'Customers_Khata',
        id: rowId,
        name: editValues.name,
        phone: editValues.phone,
        balance: Number(editValues.balance || 0),
        notes: editValues.notes,
      });
    } else if (currentSheetKey === 'Inventory_Stock') {
      updateRowMutation.mutate({
        sheet: 'Inventory_Stock',
        id: rowId,
        name: editValues.name,
        stock: Number(editValues.stock || 0),
        purchase_price: Number(editValues.purchase_price || 0),
        selling_price: Number(editValues.selling_price || 0),
      });
    }
  };

  return (
    <div className="bg-white rounded-2xl border-2 border-[#166534] shadow-sm overflow-hidden">
      {/* Excel Workbook Top Title Bar */}
      <div className="bg-[#166534] text-white px-5 py-3.5 flex flex-col lg:flex-row lg:items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <div className="w-9 h-9 rounded-xl bg-white/15 flex items-center justify-center shrink-0">
            <FileSpreadsheet className="w-5 h-5 text-[#F59E0B]" />
          </div>
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h3 className="text-base font-extrabold tracking-tight">
                Live Excel Workbook: {excelData?.file_name || 'dukaansathi_store_data.xlsx'}
              </h3>
              <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-bold bg-[#DCFCE7] text-[#166534]">
                <CheckCircle2 className="w-3 h-3" />
                Live In-Place Auto-Sync
              </span>
            </div>
            <p className="text-xs text-green-100 truncate max-w-2xl">
              Local File Path:{' '}
              <code className="font-mono">
                {excelData?.file_path || 'Downloads\\dukaansathi_store_data.xlsx'}
              </code>
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="relative">
            <Search className="w-3.5 h-3.5 text-gray-500 absolute left-3 top-2.5" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search in sheet..."
              className="rounded-xl bg-white text-[#17211B] pl-8 pr-3 py-1.5 text-xs font-medium focus:outline-none w-44"
            />
          </div>

          <button
            type="button"
            onClick={() => void refetch()}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-white/15 hover:bg-white/25 text-white text-xs font-bold"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${isFetching ? 'animate-spin' : ''}`} />
            Refresh
          </button>

          <button
            type="button"
            onClick={() => void handleOpenInDesktopExcel()}
            disabled={openingDesktop}
            className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl bg-[#F59E0B] hover:bg-[#D97706] text-[#17211B] text-xs font-extrabold shadow-sm"
          >
            <ExternalLink className="w-3.5 h-3.5" />
            {openingDesktop ? 'Opening...' : 'Open in MS Excel App'}
          </button>

          <button
            type="button"
            onClick={() => void handleDownloadCopy()}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-white text-[#166534] hover:bg-green-50 text-xs font-bold"
          >
            <Download className="w-3.5 h-3.5" />
            Download .xlsx
          </button>
        </div>
      </div>

      {/* Excel Sheet Tabs Bar */}
      <div className="bg-[#F8FAF7] border-b border-[#E5E7EB] px-4 pt-2 flex items-center gap-1.5 overflow-x-auto">
        {sheetNames.map((sheet) => {
          const isActive = sheet === currentSheetKey;
          const count = excelData?.sheets?.[sheet]?.row_count ?? 0;
          return (
            <button
              key={sheet}
              type="button"
              onClick={() => {
                setActiveSheet(sheet);
                setEditingRowId(null);
              }}
              className={`px-3.5 py-2 rounded-t-xl text-xs font-bold border-t border-x transition-all whitespace-nowrap flex items-center gap-1.5 ${
                isActive
                  ? 'bg-white text-[#166534] border-[#E5E7EB] -mb-px shadow-sm'
                  : 'bg-gray-100/70 text-[#667085] border-transparent hover:text-[#17211B]'
              }`}
            >
              <span>{SHEET_DISPLAY_NAMES[sheet] || sheet}</span>
              <span
                className={`px-1.5 py-0.2 rounded-full text-[10px] ${
                  isActive ? 'bg-[#DCFCE7] text-[#166534]' : 'bg-gray-200 text-gray-700'
                }`}
              >
                {count}
              </span>
            </button>
          );
        })}
      </div>

      {/* Spreadsheet Grid Table with Inline Edit Support */}
      <div className="overflow-x-auto max-h-[520px] overflow-y-auto">
        {isLoading ? (
          <div className="p-8 text-center text-xs text-[#667085]">
            Loading live Excel workbook sheets...
          </div>
        ) : !currentSheet || currentSheet.headers.length === 0 ? (
          <div className="p-8 text-center text-xs text-[#667085]">
            No columns in this worksheet.
          </div>
        ) : (
          <table className="w-full text-left border-collapse text-xs">
            <thead className="sticky top-0 z-10">
              <tr className="bg-gray-100 border-b border-gray-300 text-[10px] font-mono text-gray-500 text-center">
                <th className="py-1 px-2 border-r border-gray-300 w-10">#</th>
                {currentSheet.headers.map((_, colIdx) => (
                  <th key={colIdx} className="py-1 px-3 border-r border-gray-300">
                    {String.fromCharCode(65 + (colIdx % 26))}
                  </th>
                ))}
                {isEditableSheet && (
                  <th className="py-1 px-3 border-r border-gray-300">EDIT</th>
                )}
              </tr>
              <tr className="bg-[#166534] text-white font-bold">
                <th className="py-2.5 px-2 border-r border-green-700 text-center w-10">1</th>
                {currentSheet.headers.map((header, idx) => (
                  <th key={idx} className="py-2.5 px-3 border-r border-green-700 whitespace-nowrap">
                    {header}
                  </th>
                ))}
                {isEditableSheet && (
                  <th className="py-2.5 px-3 border-r border-green-700 text-center whitespace-nowrap">
                    Inline Update
                  </th>
                )}
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-200 font-medium text-[#17211B]">
              {filteredRows.length === 0 ? (
                <tr>
                  <td
                    colSpan={currentSheet.headers.length + (isEditableSheet ? 2 : 1)}
                    className="py-8 text-center text-xs text-[#667085]"
                  >
                    No rows in this Excel sheet yet.
                  </td>
                </tr>
              ) : (
                filteredRows.map((row, rIdx) => {
                  const rowId = String(row[0] ?? '');
                  const isEditingThis = isEditableSheet && editingRowId === rowId;

                  return (
                    <tr
                      key={rIdx}
                      className={
                        isEditingThis
                          ? 'bg-amber-50'
                          : rIdx % 2 === 0
                          ? 'bg-white hover:bg-green-50/40'
                          : 'bg-[#F8FAF7] hover:bg-green-50/40'
                      }
                    >
                      <td className="py-2 px-2 border-r border-gray-200 bg-gray-100 text-center font-mono text-[11px] text-gray-500">
                        {rIdx + 2}
                      </td>
                      {row.map((cell, cIdx) => {
                        if (isEditingThis && currentSheetKey === 'Customers_Khata') {
                          if (cIdx === 1) {
                            return (
                              <td key={cIdx} className="py-1.5 px-2 border-r border-gray-200">
                                <input
                                  type="text"
                                  value={editValues.name}
                                  onChange={(e) =>
                                    setEditValues({ ...editValues, name: e.target.value })
                                  }
                                  className="w-32 rounded border border-[#166534] px-2 py-1 text-xs font-bold bg-white"
                                />
                              </td>
                            );
                          }
                          if (cIdx === 2) {
                            return (
                              <td key={cIdx} className="py-1.5 px-2 border-r border-gray-200">
                                <input
                                  type="text"
                                  value={editValues.phone}
                                  onChange={(e) =>
                                    setEditValues({ ...editValues, phone: e.target.value })
                                  }
                                  className="w-28 rounded border border-[#166534] px-2 py-1 text-xs bg-white"
                                />
                              </td>
                            );
                          }
                          if (cIdx === 3) {
                            return (
                              <td key={cIdx} className="py-1.5 px-2 border-r border-gray-200">
                                <input
                                  type="number"
                                  value={editValues.balance}
                                  onChange={(e) =>
                                    setEditValues({ ...editValues, balance: e.target.value })
                                  }
                                  className="w-24 rounded border border-[#166534] px-2 py-1 text-xs font-bold bg-white"
                                />
                              </td>
                            );
                          }
                          if (cIdx === 8) {
                            return (
                              <td key={cIdx} className="py-1.5 px-2 border-r border-gray-200">
                                <input
                                  type="text"
                                  value={editValues.notes}
                                  onChange={(e) =>
                                    setEditValues({ ...editValues, notes: e.target.value })
                                  }
                                  className="w-36 rounded border border-[#166534] px-2 py-1 text-xs bg-white"
                                />
                              </td>
                            );
                          }
                        }

                        if (isEditingThis && currentSheetKey === 'Inventory_Stock') {
                          if (cIdx === 1) {
                            return (
                              <td key={cIdx} className="py-1.5 px-2 border-r border-gray-200">
                                <input
                                  type="text"
                                  value={editValues.name}
                                  onChange={(e) =>
                                    setEditValues({ ...editValues, name: e.target.value })
                                  }
                                  className="w-32 rounded border border-[#166534] px-2 py-1 text-xs font-bold bg-white"
                                />
                              </td>
                            );
                          }
                          if (cIdx === 5) {
                            return (
                              <td key={cIdx} className="py-1.5 px-2 border-r border-gray-200">
                                <input
                                  type="number"
                                  value={editValues.stock}
                                  onChange={(e) =>
                                    setEditValues({ ...editValues, stock: e.target.value })
                                  }
                                  className="w-20 rounded border border-[#166534] px-2 py-1 text-xs font-bold bg-white"
                                />
                              </td>
                            );
                          }
                          if (cIdx === 7) {
                            return (
                              <td key={cIdx} className="py-1.5 px-2 border-r border-gray-200">
                                <input
                                  type="number"
                                  value={editValues.purchase_price}
                                  onChange={(e) =>
                                    setEditValues({
                                      ...editValues,
                                      purchase_price: e.target.value,
                                    })
                                  }
                                  className="w-20 rounded border border-[#166534] px-2 py-1 text-xs font-bold bg-white"
                                />
                              </td>
                            );
                          }
                          if (cIdx === 8) {
                            return (
                              <td key={cIdx} className="py-1.5 px-2 border-r border-gray-200">
                                <input
                                  type="number"
                                  value={editValues.selling_price}
                                  onChange={(e) =>
                                    setEditValues({
                                      ...editValues,
                                      selling_price: e.target.value,
                                    })
                                  }
                                  className="w-20 rounded border border-[#166534] px-2 py-1 text-xs font-bold bg-white"
                                />
                              </td>
                            );
                          }
                        }

                        const val = cell ?? '';
                        const isNumber = typeof val === 'number';
                        return (
                          <td
                            key={cIdx}
                            className={`py-2 px-3 border-r border-gray-200 whitespace-nowrap ${
                              isNumber ? 'text-right font-bold text-[#166534]' : ''
                            }`}
                          >
                            {isNumber && currentSheetKey !== 'Inventory_Stock'
                              ? `₹${val}`
                              : String(val)}
                          </td>
                        );
                      })}

                      {isEditableSheet && (
                        <td className="py-1.5 px-2 border-r border-gray-200 text-center whitespace-nowrap">
                          {isEditingThis ? (
                            <div className="inline-flex items-center gap-1">
                              <button
                                type="button"
                                onClick={() => saveEditedRow(rowId)}
                                disabled={updateRowMutation.isPending}
                                className="inline-flex items-center gap-1 px-2 py-1 rounded bg-[#166534] text-white text-[11px] font-bold"
                              >
                                <Save className="w-3 h-3" />
                                Save
                              </button>
                              <button
                                type="button"
                                onClick={() => setEditingRowId(null)}
                                className="p-1 rounded bg-gray-200 text-gray-700"
                              >
                                <X className="w-3 h-3" />
                              </button>
                            </div>
                          ) : (
                            <button
                              type="button"
                              onClick={() => startEditingRow(row)}
                              className="inline-flex items-center gap-1 px-2 py-1 rounded border border-[#E5E7EB] hover:border-[#166534] text-[11px] font-semibold text-[#166534] bg-white"
                            >
                              <Edit3 className="w-3 h-3" />
                              Edit Row
                            </button>
                          )}
                        </td>
                      )}
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
};
