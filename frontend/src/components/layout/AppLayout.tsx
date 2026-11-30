import React, { useState } from 'react';
import { NavLink, Outlet, useLocation } from 'react-router-dom';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import {
  Mic,
  Users,
  BookOpen,
  Package,
  Wallet,
  Settings,
  ChevronLeft,
  ChevronRight,
  Store,
  LogOut,
  Menu,
  X,
  FileSpreadsheet,
  RotateCcw,
} from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { useToast } from '../../context/ToastContext';
import { authApi, reportsApi, extractErrorMessage } from '../../services/api';
import { Modal, BrandLogo, formatINR } from '../ui/CommonUI';
import { VoiceAssistantPanel } from '../voice/VoiceAssistantPanel';

// Separate, Dedicated Sections (No cramming onto a single page)
const NAV_ITEMS = [
  { to: '/', label: 'Voice Copilot', hiLabel: 'बोलकर हिसाब', icon: Mic, highlight: true },
  { to: '/customers', label: 'Customers', hiLabel: 'ग्राहक उधार', icon: Users },
  { to: '/inventory', label: 'Inventory', hiLabel: 'स्टॉक / माल', icon: Package },
  { to: '/ledger', label: 'Udhaar Ledger', hiLabel: 'दैनिक खाता', icon: BookOpen },
  { to: '/excel', label: 'Excel Sheet Studio', hiLabel: 'एक्सेल फ़ाइल', icon: FileSpreadsheet },
  { to: '/expenses', label: 'Shop Expenses', hiLabel: 'खर्चे', icon: Wallet },
  { to: '/settings', label: 'Settings', hiLabel: 'सेटिंग्स', icon: Settings },
];

export const AppLayout: React.FC = () => {
  const { user, activeShop, refreshUser, logout } = useAuth();
  const { showToast } = useToast();
  const queryClient = useQueryClient();
  const location = useLocation();
  const [collapsed, setCollapsed] = useState(false);
  const [mobileDrawerOpen, setMobileDrawerOpen] = useState(false);
  const [quickVoiceOpen, setQuickVoiceOpen] = useState(false);

  const isVoicePage = location.pathname === '/' || location.pathname === '/voice';

  // Live Top Daily Hisaab Summary Strip query
  const { data: dailySummary } = useQuery({
    queryKey: ['dailyReport'],
    queryFn: () => reportsApi.daily(),
  });

  const categoryLower = (activeShop?.category || '').toLowerCase();
  const currentStoreMode: 'kirana' | 'sabzi' | 'cafe' =
    categoryLower.includes('sabzi') || categoryLower.includes('vegetable')
      ? 'sabzi'
      : categoryLower.includes('cafe') || categoryLower.includes('tea')
      ? 'cafe'
      : 'kirana';

  const switchModeMutation = useMutation({
    mutationFn: (mode: 'kirana' | 'sabzi' | 'cafe') => authApi.switchStoreMode(mode),
    onSuccess: async (res) => {
      await refreshUser();
      void queryClient.invalidateQueries();
      showToast('success', `Store Mode: ${res.shop_category}`, res.message);
    },
    onError: (err) => {
      showToast('error', 'Could not switch mode', extractErrorMessage(err));
    },
  });

  const m = dailySummary?.metrics;

  return (
    <div className="min-h-screen flex bg-[#F8FAF7] text-[#17211B]">
      {/* Desktop Collapsible Sidebar */}
      <aside
        className={`hidden md:flex flex-col bg-white border-r border-[#E5E7EB] transition-all duration-200 shrink-0 ${
          collapsed ? 'w-20' : 'w-64'
        }`}
      >
        <div className="h-16 px-4 flex items-center justify-between border-b border-[#E5E7EB]">
          <div className="flex items-center gap-3 overflow-hidden">
            <BrandLogo size="sm" animated />
            {!collapsed && (
              <div className="truncate">
                <span className="font-extrabold text-base text-[#17211B] block leading-none">
                  DukaanSathi <span className="text-[#166534]">AI</span>
                </span>
                <span className="text-[11px] text-[#667085] font-medium">
                  Bolkar hisaab, bina rukawat
                </span>
              </div>
            )}
          </div>
          <button
            type="button"
            onClick={() => setCollapsed(!collapsed)}
            className="p-1.5 rounded-lg text-[#667085] hover:text-[#17211B] hover:bg-gray-100"
            aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
          >
            {collapsed ? <ChevronRight className="w-4 h-4" /> : <ChevronLeft className="w-4 h-4" />}
          </button>
        </div>

        {/* Dedicated Section Navigation Links */}
        <nav className="flex-1 p-3 space-y-1.5 overflow-y-auto">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.to === '/'}
                className={({ isActive }) =>
                  `flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-semibold transition-all ${
                    isActive
                      ? 'bg-[#166534] text-white shadow-sm'
                      : item.highlight
                      ? 'bg-[#FEF3C7]/70 text-[#17211B] hover:bg-[#FEF3C7]'
                      : 'text-[#667085] hover:text-[#17211B] hover:bg-gray-100'
                  }`
                }
              >
                <Icon className="w-5 h-5 shrink-0" />
                {!collapsed && (
                  <div className="flex-1 flex items-center justify-between truncate">
                    <span>{item.label}</span>
                    <span className="text-[11px] opacity-75 font-normal">{item.hiLabel}</span>
                  </div>
                )}
              </NavLink>
            );
          })}
        </nav>

        <div className="p-3 border-t border-[#E5E7EB] space-y-2">
          {!collapsed && activeShop && (
            <div className="px-3 py-2 rounded-xl bg-[#F8FAF7] border border-[#E5E7EB]">
              <div className="flex items-center gap-2">
                <Store className="w-4 h-4 text-[#166534] shrink-0" />
                <span className="text-xs font-bold text-[#17211B] truncate">{activeShop.name}</span>
              </div>
              <span className="text-[11px] text-[#667085] block truncate mt-0.5">
                {activeShop.category}
                {activeShop.is_demo ? ' • Demo Account' : ''}
              </span>
            </div>
          )}
          <button
            type="button"
            onClick={() => void logout()}
            className="w-full flex items-center gap-3 px-3 py-2 rounded-xl text-xs font-semibold text-[#DC2626] hover:bg-red-50 transition-colors"
          >
            <LogOut className="w-4 h-4 shrink-0" />
            {!collapsed && <span>Sign Out ({user?.full_name.split(' ')[0]})</span>}
          </button>
        </div>
      </aside>

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col min-w-0 pb-24 md:pb-12">
        {/* Top Bar: Store-Type Switcher (Kirana Store, Sabzi Shop, Small Cafe) + Reset Demo */}
        <header className="bg-white border-b border-[#E5E7EB] px-4 sm:px-6 py-2.5 flex flex-wrap items-center justify-between gap-3 sticky top-0 z-30">
          <div className="flex items-center gap-2.5">
            <button
              type="button"
              onClick={() => setMobileDrawerOpen(true)}
              className="md:hidden p-2 rounded-xl border border-[#E5E7EB] text-[#17211B]"
              aria-label="Open menu"
            >
              <Menu className="w-5 h-5" />
            </button>
            <div>
              <div className="flex items-center gap-2">
                <span className="text-sm font-extrabold text-[#17211B]">
                  {activeShop?.name || 'My Dukaan'}
                </span>
                {activeShop?.is_demo ? (
                  <span className="hidden sm:inline-block px-2 py-0.5 rounded-full text-[10px] font-bold bg-amber-100 text-[#D97706]">
                    Demo Account
                  </span>
                ) : (
                  <span className="hidden sm:inline-block px-2 py-0.5 rounded-full text-[10px] font-bold bg-[#DCFCE7] text-[#166534]">
                    {activeShop?.category || 'Live Shop'}
                  </span>
                )}
              </div>
            </div>
          </div>

          {/* 1-Tap Store-Type Switcher & Reset Demo — Strictly Demo Account Only */}
          {activeShop?.is_demo && (
            <div className="flex flex-wrap items-center gap-2">
              <div className="inline-flex items-center bg-[#F8FAF7] p-1 rounded-xl border border-[#E5E7EB]">
                {(
                  [
                    { id: 'kirana', label: '🏪 Kirana Store' },
                    { id: 'sabzi', label: '🥦 Sabzi Shop' },
                    { id: 'cafe', label: '☕ Small Cafe' },
                  ] as const
                ).map((st) => (
                  <button
                    key={st.id}
                    type="button"
                    disabled={switchModeMutation.isPending}
                    onClick={() => switchModeMutation.mutate(st.id)}
                    className={`px-2.5 py-1 rounded-lg text-xs font-bold transition-all ${
                      currentStoreMode === st.id
                        ? 'bg-[#166534] text-white shadow-sm'
                        : 'text-[#667085] hover:text-[#17211B]'
                    }`}
                  >
                    {st.label}
                  </button>
                ))}
              </div>

              <button
                type="button"
                disabled={switchModeMutation.isPending}
                onClick={() => switchModeMutation.mutate(currentStoreMode)}
                title="Reset Demo to clean initial state"
                className="inline-flex items-center gap-1 px-3 py-1.5 rounded-xl bg-white border border-[#E5E7EB] hover:border-[#DC2626] text-xs font-bold text-[#17211B]"
              >
                <RotateCcw className={`w-3.5 h-3.5 ${switchModeMutation.isPending ? 'animate-spin' : ''}`} />
                <span>Reset Demo</span>
              </button>
            </div>
          )}
        </header>

        {/* Top Daily Hisaab Summary Strip (Always visible across all tabs) */}
        <div className="bg-[#166534] text-white px-4 sm:px-6 py-2.5 shadow-sm">
          <div className="max-w-7xl mx-auto grid grid-cols-2 sm:grid-cols-5 gap-2 text-xs">
            <div className="bg-white/10 rounded-xl px-3 py-1.5 flex items-center justify-between">
              <span className="text-green-100">Today Credit (Udhaar):</span>
              <span className="font-extrabold text-amber-300">{formatINR(m?.credit_sales)}</span>
            </div>
            <div className="bg-white/10 rounded-xl px-3 py-1.5 flex items-center justify-between">
              <span className="text-green-100">Cash/UPI Collected:</span>
              <span className="font-extrabold text-emerald-300">
                {formatINR((m?.cash_sales || 0) + (m?.payments_collected || 0))}
              </span>
            </div>
            <div className="bg-white/10 rounded-xl px-3 py-1.5 flex items-center justify-between">
              <span className="text-green-100">Total Pending Udhaar:</span>
              <span className="font-extrabold text-white">
                {formatINR(m?.total_outstanding_udhaar)}
              </span>
            </div>
            <div className="bg-white/10 rounded-xl px-3 py-1.5 flex items-center justify-between">
              <span className="text-green-100">Today Expenses:</span>
              <span className="font-extrabold text-red-200">{formatINR(m?.expenses)}</span>
            </div>
            <div className="col-span-2 sm:col-span-1 bg-white/10 rounded-xl px-3 py-1.5 flex items-center justify-between">
              <span className="text-green-100">Low-Stock Alerts:</span>
              <span className="font-extrabold text-[#F59E0B]">{m?.low_stock_count ?? 0} Items</span>
            </div>
          </div>
        </div>

        {/* Dedicated Section Content */}
        <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 py-6">
          <Outlet />
        </main>
      </div>

      {/* Prominent Bottom-Center Mic Button on Desktop when on other tabs */}
      {!isVoicePage && (
        <div className="hidden md:flex fixed bottom-5 left-1/2 -translate-x-1/2 z-40">
          <button
            type="button"
            onClick={() => setQuickVoiceOpen(true)}
            className="inline-flex items-center gap-2.5 px-6 py-3 rounded-full bg-[#166534] hover:bg-[#14532D] text-white font-extrabold text-sm shadow-xl border-2 border-[#F59E0B] transition-transform hover:scale-105"
          >
            <Mic className="w-5 h-5 text-[#F59E0B]" />
            <span>Push-to-Talk Voice Hisaab</span>
          </button>
        </div>
      )}

      {/* Mobile Compact Bottom Navigation with Prominent Bottom-Center Mic */}
      <nav className="md:hidden fixed bottom-0 inset-x-0 bg-white border-t border-[#E5E7EB] z-40 grid grid-cols-5 h-16 px-1">
        <NavLink
          to="/customers"
          className={({ isActive }) =>
            `flex flex-col items-center justify-center text-[11px] font-semibold ${
              isActive ? 'text-[#166534]' : 'text-[#667085]'
            }`
          }
        >
          <Users className="w-5 h-5 mb-0.5" />
          <span>Customers</span>
        </NavLink>

        <NavLink
          to="/inventory"
          className={({ isActive }) =>
            `flex flex-col items-center justify-center text-[11px] font-semibold ${
              isActive ? 'text-[#166534]' : 'text-[#667085]'
            }`
          }
        >
          <Package className="w-5 h-5 mb-0.5" />
          <span>Stock</span>
        </NavLink>

        <NavLink
          to="/"
          end
          className="flex flex-col items-center justify-center -mt-5"
        >
          <div className="w-14 h-14 rounded-full bg-[#166534] text-white shadow-xl flex items-center justify-center border-4 border-[#F8FAF7]">
            <Mic className="w-6 h-6 text-[#F59E0B]" />
          </div>
          <span className="text-[11px] font-extrabold text-[#166534] mt-0.5">Speak</span>
        </NavLink>

        <NavLink
          to="/ledger"
          className={({ isActive }) =>
            `flex flex-col items-center justify-center text-[11px] font-semibold ${
              isActive ? 'text-[#166534]' : 'text-[#667085]'
            }`
          }
        >
          <BookOpen className="w-5 h-5 mb-0.5" />
          <span>Ledger</span>
        </NavLink>

        <NavLink
          to="/excel"
          className={({ isActive }) =>
            `flex flex-col items-center justify-center text-[11px] font-semibold ${
              isActive ? 'text-[#166534]' : 'text-[#667085]'
            }`
          }
        >
          <FileSpreadsheet className="w-5 h-5 mb-0.5" />
          <span>Excel</span>
        </NavLink>
      </nav>

      {/* Mobile Full Navigation Drawer */}
      {mobileDrawerOpen && (
        <div className="fixed inset-0 z-50 md:hidden flex">
          <div className="fixed inset-0 bg-black/50" onClick={() => setMobileDrawerOpen(false)} />
          <div className="relative w-72 max-w-full bg-white h-full flex flex-col z-10 p-4">
            <div className="flex items-center justify-between pb-4 border-b border-[#E5E7EB]">
              <div className="flex items-center gap-2.5">
                <BrandLogo size="sm" animated />
                <div>
                  <p className="font-bold text-sm text-[#17211B]">DukaanSathi AI</p>
                  <p className="text-xs text-[#667085]">{activeShop?.name}</p>
                </div>
              </div>
              <button
                type="button"
                onClick={() => setMobileDrawerOpen(false)}
                className="p-1.5 rounded-lg text-[#667085]"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="flex-1 py-4 space-y-1 overflow-y-auto">
              {NAV_ITEMS.map((item) => {
                const Icon = item.icon;
                return (
                  <NavLink
                    key={item.to}
                    to={item.to}
                    end={item.to === '/'}
                    onClick={() => setMobileDrawerOpen(false)}
                    className={({ isActive }) =>
                      `flex items-center justify-between px-3.5 py-2.5 rounded-xl text-sm font-semibold ${
                        isActive ? 'bg-[#166534] text-white' : 'text-[#17211B] hover:bg-gray-100'
                      }`
                    }
                  >
                    <div className="flex items-center gap-3">
                      <Icon className="w-5 h-5" />
                      <span>{item.label}</span>
                    </div>
                    <span className="text-xs opacity-75">{item.hiLabel}</span>
                  </NavLink>
                );
              })}
            </div>

            <button
              type="button"
              onClick={() => void logout()}
              className="flex items-center gap-2 px-4 py-3 rounded-xl bg-red-50 text-[#DC2626] text-sm font-semibold"
            >
              <LogOut className="w-4 h-4" />
              Sign Out
            </button>
          </div>
        </div>
      )}

      {/* Global Push-to-Talk Modal (Auto-Starts Microphone When Opened) */}
      <Modal
        isOpen={quickVoiceOpen}
        onClose={() => setQuickVoiceOpen(false)}
        title="Push-to-Talk Voice Hisaab"
        subtitle="Microphone is active — speak naturally in Hindi, Hinglish, or English"
      >
        <div className="-m-4">
          <VoiceAssistantPanel
            compact
            autoStartMic={quickVoiceOpen}
            onSuccessCallback={() => {
              setTimeout(() => setQuickVoiceOpen(false), 1800);
            }}
          />
        </div>
      </Modal>
    </div>
  );
};
