import React, { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import {
  Package,
  Plus,
  Search,
  SlidersHorizontal,
  History,
  AlertTriangle,
  Edit3,
  Trash2,
  Share2,
  Copy,
  Flame,
} from 'lucide-react';
import { inventoryApi, reportsApi, extractErrorMessage } from '../services/api';
import type { Product, SupportedUnit } from '../types';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import {
  PageHeader,
  StockStatusBadge,
  EmptyState,
  LoadingSkeleton,
  ErrorState,
  Modal,
  formatINR,
  formatDateTime,
} from '../components/ui/CommonUI';

const UNITS: SupportedUnit[] = ['kg', 'gram', 'litre', 'ml', 'piece', 'packet', 'dozen'];

const productSchema = z.object({
  name: z.string().min(1, 'Product name is required').max(140),
  aliases: z.string().optional().or(z.literal('')),
  category: z.string().min(1, 'Category is required'),
  unit: z.enum(['kg', 'gram', 'litre', 'ml', 'piece', 'packet', 'dozen']),
  current_stock: z.coerce.number().min(0),
  min_stock_threshold: z.coerce.number().min(0),
  purchase_price: z.coerce.number().min(0),
  selling_price: z.coerce.number().min(0),
});

type ProductFormValues = z.infer<typeof productSchema>;

export const InventoryPage: React.FC = () => {
  const queryClient = useQueryClient();
  const { activeShop } = useAuth();
  const { showToast } = useToast();

  const [search, setSearch] = useState('');
  const [lowStockOnly, setLowStockOnly] = useState(false);
  const [isProductModalOpen, setIsProductModalOpen] = useState(false);
  const [editingProduct, setEditingProduct] = useState<Product | null>(null);
  const [restockListModalOpen, setRestockListModalOpen] = useState(false);

  const [adjustModalProduct, setAdjustModalProduct] = useState<Product | null>(null);
  const [adjOperation, setAdjOperation] = useState<
    'add' | 'subtract' | 'set' | 'flag_low_stock' | 'clear_low_stock'
  >('add');
  const [adjQuantity, setAdjQuantity] = useState('');
  const [adjUnit, setAdjUnit] = useState('');
  const [adjReason, setAdjReason] = useState('');
  const [historyProductId, setHistoryProductId] = useState<string | null>(null);

  const {
    data: products = [],
    isLoading,
    isError,
    error,
    refetch,
  } = useQuery({
    queryKey: ['products', search, lowStockOnly],
    queryFn: () =>
      inventoryApi.list({
        search: search || undefined,
        low_stock_only: lowStockOnly,
      }),
  });

  const { data: movements = [], isLoading: movementsLoading } = useQuery({
    queryKey: ['productMovements', historyProductId],
    queryFn: () => inventoryApi.movements(historyProductId!),
    enabled: Boolean(historyProductId),
  });

  const form = useForm<ProductFormValues>({
    resolver: zodResolver(productSchema),
    defaultValues: {
      name: '',
      aliases: '',
      category: 'Grocery',
      unit: 'kg',
      current_stock: 20,
      min_stock_threshold: 5,
      purchase_price: 40,
      selling_price: 45,
    },
  });

  const createMutation = useMutation({
    mutationFn: (values: ProductFormValues) => inventoryApi.create(values),
    onSuccess: (p) => {
      showToast('success', 'Product Added', `${p.name} added to inventory.`);
      setIsProductModalOpen(false);
      form.reset();
      void queryClient.invalidateQueries({ queryKey: ['products'] });
      void queryClient.invalidateQueries({ queryKey: ['dailyReport'] });
    },
    onError: (err) => {
      showToast('error', 'Failed to add product', extractErrorMessage(err));
    },
  });

  const updateMutation = useMutation({
    mutationFn: (payload: { id: string; values: ProductFormValues }) =>
      inventoryApi.update(payload.id, payload.values),
    onSuccess: (p) => {
      showToast('success', 'Product Updated', `${p.name} updated.`);
      setIsProductModalOpen(false);
      setEditingProduct(null);
      void queryClient.invalidateQueries({ queryKey: ['products'] });
      void queryClient.invalidateQueries({ queryKey: ['dailyReport'] });
    },
    onError: (err) => {
      showToast('error', 'Update Failed', extractErrorMessage(err));
    },
  });

  const oneTapRestockMutation = useMutation({
    mutationFn: (payload: { id: string; qty: number; unit: string }) =>
      inventoryApi.adjustStock(payload.id, {
        operation: 'add',
        quantity: payload.qty,
        unit: payload.unit,
        reason: `One-tap +${payload.qty} ${payload.unit} restock`,
      }),
    onSuccess: (updated) => {
      showToast(
        'success',
        'One-Tap Restocked!',
        `${updated.name} stock is now ${updated.current_stock} ${updated.unit}.`
      );
      void queryClient.invalidateQueries({ queryKey: ['products'] });
      void queryClient.invalidateQueries({ queryKey: ['dailyReport'] });
      void queryClient.invalidateQueries({ queryKey: ['excelPreview'] });
    },
    onError: (err) => {
      showToast('error', 'Restock Error', extractErrorMessage(err));
    },
  });

  const adjustMutation = useMutation({
    mutationFn: () => {
      if (!adjustModalProduct) throw new Error('No product selected');
      return inventoryApi.adjustStock(adjustModalProduct.id, {
        operation: adjOperation,
        quantity:
          adjOperation === 'flag_low_stock' || adjOperation === 'clear_low_stock'
            ? undefined
            : Number(adjQuantity),
        unit: adjUnit || adjustModalProduct.unit,
        reason: adjReason || `Manual ${adjOperation}`,
      });
    },
    onSuccess: (updated) => {
      showToast(
        'success',
        'Stock Updated',
        `${updated.name} stock is now ${updated.current_stock} ${updated.unit}.`
      );
      setAdjustModalProduct(null);
      setAdjQuantity('');
      setAdjReason('');
      void queryClient.invalidateQueries({ queryKey: ['products'] });
      void queryClient.invalidateQueries({ queryKey: ['dailyReport'] });
      void queryClient.invalidateQueries({ queryKey: ['excelPreview'] });
    },
    onError: (err) => {
      showToast('error', 'Stock Adjustment Error', extractErrorMessage(err));
    },
  });

  const deleteProductMutation = useMutation({
    mutationFn: (id: string) => inventoryApi.delete(id),
    onSuccess: (res) => {
      showToast('success', 'Product Removed', res.message);
      void queryClient.invalidateQueries({ queryKey: ['products'] });
      void queryClient.invalidateQueries({ queryKey: ['dailyReport'] });
    },
    onError: (err) => {
      showToast('error', 'Delete Failed', extractErrorMessage(err));
    },
  });

  const lowStockItems = products.filter((p) => p.is_low_stock);
  const restockOrderText =
    `📦 *Restock Order List — ${activeShop?.name || 'DukaanSathi Store'}*\n` +
    (lowStockItems.length > 0
      ? lowStockItems
          .map(
            (item, idx) =>
              `${idx + 1}. *${item.name}* — Current: ${item.current_stock} ${
                item.unit
              } (Order: ${Math.max(10, item.min_stock_threshold * 2)} ${item.unit})`
          )
          .join('\n')
      : products
          .slice(0, 5)
          .map((item, idx) => `${idx + 1}. *${item.name}* — 10 ${item.unit}`)
          .join('\n')) +
    `\nDate: ${new Date().toLocaleDateString('en-IN')}`;

  const openAddModal = () => {
    setEditingProduct(null);
    form.reset({
      name: '',
      aliases: '',
      category: 'Grocery',
      unit: 'kg',
      current_stock: 20,
      min_stock_threshold: 5,
      purchase_price: 40,
      selling_price: 45,
    });
    setIsProductModalOpen(true);
  };

  const openEditModal = (p: Product) => {
    setEditingProduct(p);
    form.reset({
      name: p.name,
      aliases: p.aliases || '',
      category: p.category,
      unit: p.unit,
      current_stock: p.current_stock,
      min_stock_threshold: p.min_stock_threshold,
      purchase_price: p.purchase_price,
      selling_price: p.selling_price,
    });
    setIsProductModalOpen(true);
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Inventory & Low Stock (स्टॉक और माल)"
        subtitle="One-tap restock buttons (+5 / +10), low-stock alerts, fast-moving tags & supplier restock list sharing"
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => setRestockListModalOpen(true)}
              className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl bg-[#FEF3C7] border border-[#F59E0B] text-[#17211B] text-xs font-extrabold hover:bg-amber-200/70"
            >
              <Share2 className="w-4 h-4 text-[#D97706]" />
              Share Restock List ({lowStockItems.length})
            </button>
            <button
              type="button"
              onClick={openAddModal}
              className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-[#166534] hover:bg-[#14532D] text-white text-xs sm:text-sm font-bold shadow-sm"
            >
              <Plus className="w-4 h-4" />
              Add Product
            </button>
          </div>
        }
      />

      <div className="bg-white rounded-2xl border border-[#E5E7EB] p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div className="relative flex-1">
          <Search className="w-4 h-4 text-[#667085] absolute left-3.5 top-3" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search products or Hindi names (e.g. Chini, Pyaj, Tamatar, Chai)..."
            className="w-full rounded-xl border border-[#E5E7EB] pl-10 pr-4 py-2 text-sm focus:border-[#166534] focus:outline-none"
          />
        </div>
        <label className="inline-flex items-center gap-2 text-xs font-semibold text-[#17211B] cursor-pointer">
          <input
            type="checkbox"
            checked={lowStockOnly}
            onChange={(e) => setLowStockOnly(e.target.checked)}
            className="rounded text-[#166534] focus:ring-[#166534]"
          />
          <AlertTriangle className="w-3.5 h-3.5 text-[#D97706]" />
          <span>Low-Stock Alerts Only ({lowStockItems.length})</span>
        </label>
      </div>

      {isLoading ? (
        <LoadingSkeleton rows={5} />
      ) : isError ? (
        <ErrorState message={extractErrorMessage(error)} onRetry={() => void refetch()} />
      ) : products.length === 0 ? (
        <EmptyState
          icon={<Package className="w-6 h-6" />}
          title="No products in inventory yet"
          description="Add your first product manually or speak a bulk stock list via Voice Copilot — rates will be asked automatically."
          action={
            <button
              type="button"
              onClick={openAddModal}
              className="px-4 py-2.5 rounded-xl bg-[#166534] text-white text-xs font-bold"
            >
              + Add First Product
            </button>
          }
        />
      ) : (
        <div className="bg-white rounded-2xl border border-[#E5E7EB] shadow-sm overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="border-b border-[#E5E7EB] bg-[#F8FAF7] text-[11px] font-bold uppercase tracking-wider text-[#667085]">
                <th className="py-3.5 px-4">Product & Demand</th>
                <th className="py-3.5 px-4">Current Stock</th>
                <th className="py-3.5 px-4">One-Tap Restock</th>
                <th className="py-3.5 px-4">Buy / Sell Price</th>
                <th className="py-3.5 px-4">Status</th>
                <th className="py-3.5 px-4 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#E5E7EB] text-sm">
              {products.map((p, idx) => (
                <tr key={p.id} className="hover:bg-gray-50/70">
                  <td className="py-3.5 px-4">
                    <div className="flex items-center gap-2">
                      <span className="font-bold text-[#17211B]">{p.name}</span>
                      {idx < 3 && (
                        <span className="inline-flex items-center gap-0.5 px-2 py-0.5 rounded-full text-[10px] font-bold bg-orange-100 text-[#D97706]">
                          <Flame className="w-3 h-3" />
                          Fast-Moving
                        </span>
                      )}
                    </div>
                    <span className="text-xs text-[#667085]">{p.category}</span>
                  </td>
                  <td className="py-3.5 px-4 font-extrabold text-[#17211B]">
                    {p.current_stock} <span className="text-xs font-semibold">{p.unit}</span>
                    <span className="block text-[11px] font-normal text-[#667085]">
                      Min: {p.min_stock_threshold} {p.unit}
                    </span>
                  </td>
                  <td className="py-3.5 px-4 whitespace-nowrap">
                    <div className="inline-flex items-center gap-1.5">
                      <button
                        type="button"
                        disabled={oneTapRestockMutation.isPending}
                        onClick={() =>
                          oneTapRestockMutation.mutate({ id: p.id, qty: 5, unit: p.unit })
                        }
                        className="px-2.5 py-1 rounded-lg bg-[#DCFCE7] hover:bg-green-200 text-[#166534] text-xs font-extrabold"
                      >
                        +5 {p.unit}
                      </button>
                      <button
                        type="button"
                        disabled={oneTapRestockMutation.isPending}
                        onClick={() =>
                          oneTapRestockMutation.mutate({ id: p.id, qty: 10, unit: p.unit })
                        }
                        className="px-2.5 py-1 rounded-lg bg-[#166534] hover:bg-[#14532D] text-white text-xs font-extrabold"
                      >
                        +10 {p.unit}
                      </button>
                    </div>
                  </td>
                  <td className="py-3.5 px-4 text-xs">
                    <span className="text-[#667085]">Buy: {formatINR(p.purchase_price)}</span>
                    <span className="block font-bold text-[#17211B]">
                      Sell: {formatINR(p.selling_price)}/{p.unit}
                    </span>
                  </td>
                  <td className="py-3.5 px-4">
                    <StockStatusBadge
                      status={p.stock_status}
                      manualFlag={p.manual_low_stock_flag}
                    />
                  </td>
                  <td className="py-3.5 px-4 text-right whitespace-nowrap">
                    <div className="inline-flex items-center gap-1.5">
                      <button
                        type="button"
                        onClick={() => {
                          setAdjustModalProduct(p);
                          setAdjOperation('add');
                          setAdjUnit(p.unit);
                        }}
                        className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-[#E5E7EB] text-[#17211B] text-xs font-bold hover:bg-gray-100"
                      >
                        <SlidersHorizontal className="w-3.5 h-3.5" />
                        Custom
                      </button>
                      <button
                        type="button"
                        onClick={() => setHistoryProductId(p.id)}
                        className="p-1.5 rounded-lg border border-[#E5E7EB] text-[#667085] hover:text-[#17211B]"
                      >
                        <History className="w-4 h-4" />
                      </button>
                      <button
                        type="button"
                        onClick={() => openEditModal(p)}
                        className="p-1.5 rounded-lg border border-[#E5E7EB] text-[#667085] hover:text-[#17211B]"
                      >
                        <Edit3 className="w-4 h-4" />
                      </button>
                      <button
                        type="button"
                        onClick={() => deleteProductMutation.mutate(p.id)}
                        className="p-1.5 rounded-lg border border-red-200 text-[#DC2626] hover:bg-red-50"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* Share / Copy Supplier Restock List Modal */}
      <Modal
        isOpen={restockListModalOpen}
        onClose={() => setRestockListModalOpen(false)}
        title="Supplier Restock List (माल मंगवाने की लिस्ट)"
        subtitle="Copy or share low-stock items directly with your wholesale supplier on WhatsApp"
      >
        <div className="space-y-4">
          <textarea
            rows={7}
            readOnly
            value={restockOrderText}
            className="w-full rounded-xl border border-[#E5E7EB] p-3 text-xs font-medium bg-[#F8FAF7]"
          />
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => {
                void navigator.clipboard.writeText(restockOrderText);
                showToast('success', 'Restock List Copied!', 'Ready to send to supplier.');
              }}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl border border-[#E5E7EB] text-xs font-bold"
            >
              <Copy className="w-3.5 h-3.5" />
              Copy List
            </button>
            <button
              type="button"
              onClick={() => void reportsApi.openWhatsApp('', restockOrderText)}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-[#166534] hover:bg-[#14532D] text-white text-xs font-bold"
            >
              <Share2 className="w-3.5 h-3.5" />
              Share on WhatsApp
            </button>
          </div>
        </div>
      </Modal>

      {/* Add / Edit Product Modal */}
      <Modal
        isOpen={isProductModalOpen}
        onClose={() => setIsProductModalOpen(false)}
        title={editingProduct ? `Edit ${editingProduct.name}` : 'Add Product to Inventory'}
      >
        <form
          onSubmit={form.handleSubmit((values) =>
            editingProduct
              ? updateMutation.mutate({ id: editingProduct.id, values })
              : createMutation.mutate(values)
          )}
          className="space-y-4"
        >
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-bold text-[#17211B] mb-1">Product Name *</label>
              <input
                type="text"
                {...form.register('name')}
                placeholder="e.g. Pyaj (Onion)"
                className="w-full rounded-xl border border-[#E5E7EB] px-3.5 py-2.5 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-bold text-[#17211B] mb-1">Category</label>
              <input
                type="text"
                {...form.register('category')}
                placeholder="Grocery / Vegetables"
                className="w-full rounded-xl border border-[#E5E7EB] px-3.5 py-2.5 text-sm"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <div>
              <label className="block text-xs font-bold text-[#17211B] mb-1">Base Unit *</label>
              <select
                {...form.register('unit')}
                className="w-full rounded-xl border border-[#E5E7EB] px-3 py-2.5 text-sm bg-white"
              >
                {UNITS.map((u) => (
                  <option key={u} value={u}>
                    {u}
                  </option>
                ))}
              </select>
            </div>
            {!editingProduct && (
              <div>
                <label className="block text-xs font-bold text-[#17211B] mb-1">Opening Stock</label>
                <input
                  type="number"
                  step="0.01"
                  {...form.register('current_stock')}
                  className="w-full rounded-xl border border-[#E5E7EB] px-3 py-2.5 text-sm"
                />
              </div>
            )}
            <div>
              <label className="block text-xs font-bold text-[#17211B] mb-1">
                Min Alert Threshold
              </label>
              <input
                type="number"
                step="0.01"
                {...form.register('min_stock_threshold')}
                className="w-full rounded-xl border border-[#E5E7EB] px-3 py-2.5 text-sm"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-bold text-[#17211B] mb-1">
                Purchase Price (₹)
              </label>
              <input
                type="number"
                step="0.01"
                {...form.register('purchase_price')}
                className="w-full rounded-xl border border-[#E5E7EB] px-3.5 py-2.5 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-bold text-[#17211B] mb-1">
                Selling Price (₹)
              </label>
              <input
                type="number"
                step="0.01"
                {...form.register('selling_price')}
                className="w-full rounded-xl border border-[#E5E7EB] px-3.5 py-2.5 text-sm"
              />
            </div>
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={() => setIsProductModalOpen(false)}
              className="px-4 py-2.5 rounded-xl border border-[#E5E7EB] text-xs font-bold"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={createMutation.isPending || updateMutation.isPending}
              className="px-5 py-2.5 rounded-xl bg-[#166534] text-white text-xs font-bold"
            >
              {editingProduct ? 'Save Product' : 'Create Product'}
            </button>
          </div>
        </form>
      </Modal>

      <Modal
        isOpen={Boolean(adjustModalProduct)}
        onClose={() => setAdjustModalProduct(null)}
        title={adjustModalProduct ? `Adjust Stock — ${adjustModalProduct.name}` : 'Adjust Stock'}
      >
        <div className="space-y-4">
          <div>
            <label className="block text-xs font-bold text-[#17211B] mb-1">Operation</label>
            <select
              value={adjOperation}
              onChange={(e) =>
                setAdjOperation(
                  e.target.value as
                    | 'add'
                    | 'subtract'
                    | 'set'
                    | 'flag_low_stock'
                    | 'clear_low_stock'
                )
              }
              className="w-full rounded-xl border border-[#E5E7EB] px-3.5 py-2.5 text-sm bg-white"
            >
              <option value="add">Add Stock (+ Restock)</option>
              <option value="subtract">Deduct Stock (- Damage / Use)</option>
              <option value="set">Set Exact Physical Stock Count</option>
              <option value="flag_low_stock">Flag Low-Stock Alert</option>
              <option value="clear_low_stock">Clear Low-Stock Alert Flag</option>
            </select>
          </div>

          {adjOperation !== 'flag_low_stock' && adjOperation !== 'clear_low_stock' && (
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-bold text-[#17211B] mb-1">Quantity *</label>
                <input
                  type="number"
                  min="0"
                  step="0.01"
                  value={adjQuantity}
                  onChange={(e) => setAdjQuantity(e.target.value)}
                  className="w-full rounded-xl border border-[#E5E7EB] px-3.5 py-2.5 text-sm font-bold"
                />
              </div>
              <div>
                <label className="block text-xs font-bold text-[#17211B] mb-1">Unit</label>
                <select
                  value={adjUnit}
                  onChange={(e) => setAdjUnit(e.target.value)}
                  className="w-full rounded-xl border border-[#E5E7EB] px-3.5 py-2.5 text-sm bg-white"
                >
                  {UNITS.map((u) => (
                    <option key={u} value={u}>
                      {u}
                    </option>
                  ))}
                </select>
              </div>
            </div>
          )}

          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={() => setAdjustModalProduct(null)}
              className="px-4 py-2 rounded-xl border border-[#E5E7EB] text-xs font-bold"
            >
              Cancel
            </button>
            <button
              type="button"
              onClick={() => adjustMutation.mutate()}
              disabled={adjustMutation.isPending}
              className="px-5 py-2 rounded-xl bg-[#166534] text-white text-xs font-bold"
            >
              {adjustMutation.isPending ? 'Updating...' : 'Apply Stock Update'}
            </button>
          </div>
        </div>
      </Modal>

      <Modal
        isOpen={Boolean(historyProductId)}
        onClose={() => setHistoryProductId(null)}
        title="Inventory Movement History"
      >
        {movementsLoading ? (
          <p className="text-xs text-[#667085]">Loading movements...</p>
        ) : movements.length === 0 ? (
          <p className="text-xs text-[#667085]">No stock movements recorded yet.</p>
        ) : (
          <div className="divide-y divide-[#E5E7EB] max-h-96 overflow-y-auto">
            {movements.map((m) => (
              <div key={m.id} className="py-2.5 flex items-center justify-between text-xs">
                <div>
                  <span className="font-bold uppercase text-[#17211B]">
                    {m.movement_type.replace('_', ' ')}
                  </span>
                  <p className="text-[#667085]">{m.reason}</p>
                  <p className="text-[11px] text-[#667085]">{formatDateTime(m.created_at)}</p>
                </div>
                <div className="text-right">
                  <span className="font-extrabold">
                    {m.delta_quantity > 0 ? `+${m.delta_quantity}` : m.delta_quantity} {m.unit}
                  </span>
                  <span className="block text-[11px] text-[#667085]">
                    Stock: {m.previous_stock} → {m.new_stock} {m.unit}
                  </span>
                </div>
              </div>
            ))}
          </div>
        )}
      </Modal>
    </div>
  );
};
