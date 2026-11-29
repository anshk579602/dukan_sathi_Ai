import React from 'react';
import { AlertTriangle, CheckCircle2, PackageCheck, X, Calendar, RefreshCw } from 'lucide-react';
import type { StockStatus } from '../../types';

export function formatINR(amount: number | undefined | null): string {
  const val = Number(amount || 0);
  return new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency: 'INR',
    maximumFractionDigits: val % 1 === 0 ? 0 : 2,
  }).format(val);
}

export function formatDateTime(iso: string): string {
  try {
    return new Intl.DateTimeFormat('en-IN', {
      day: '2-digit',
      month: 'short',
      hour: '2-digit',
      minute: '2-digit',
    }).format(new Date(iso));
  } catch {
    return iso;
  }
}

export const BrandLogo: React.FC<{
  size?: 'sm' | 'md' | 'lg' | 'xl';
  animated?: boolean;
  showRipple?: boolean;
  className?: string;
}> = ({ size = 'md', animated = true, showRipple = false, className = '' }) => {
  const sizeMap = {
    sm: 'w-9 h-9 rounded-xl',
    md: 'w-11 h-11 rounded-2xl',
    lg: 'w-16 h-16 rounded-2xl',
    xl: 'w-20 h-20 rounded-3xl',
  };
  return (
    <div className={`relative inline-flex items-center justify-center shrink-0 group ${className}`}>
      {showRipple && (
        <>
          <span className="absolute inset-0 rounded-2xl bg-[#F59E0B]/30 animate-sonic-ripple pointer-events-none" />
          <span className="absolute inset-0 rounded-2xl bg-[#22C55E]/25 animate-sonic-ripple-delayed pointer-events-none" />
        </>
      )}
      <img
        src="/logo.svg"
        alt="DukaanSathi AI Official Logo"
        className={`${sizeMap[size]} relative z-10 shadow-md transition-transform duration-300 group-hover:scale-105 group-hover:rotate-2 ${
          animated ? 'animate-float-slow' : ''
        }`}
      />
      <span
        className="absolute -bottom-0.5 -right-0.5 z-20 w-3 h-3 rounded-full bg-[#22C55E] border-2 border-white shadow-sm"
        title="DukaanSathi Voice AI Online"
      />
    </div>
  );
};

export const PageHeader: React.FC<{
  title: string;
  subtitle?: string;
  badge?: string;
  actions?: React.ReactNode;
}> = ({ title, subtitle, badge, actions }) => (
  <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 mb-6">
    <div>
      <div className="flex items-center gap-2.5">
        <h1 className="text-2xl font-bold tracking-tight text-[#17211B]">{title}</h1>
        {badge && (
          <span className="px-2.5 py-0.5 text-xs font-semibold rounded-full bg-[#DCFCE7] text-[#166534]">
            {badge}
          </span>
        )}
      </div>
      {subtitle && <p className="text-sm text-[#667085] mt-1">{subtitle}</p>}
    </div>
    {actions && <div className="flex flex-wrap items-center gap-2.5">{actions}</div>}
  </div>
);

export const MetricCard: React.FC<{
  label: string;
  value: string | number;
  sublabel?: string;
  icon: React.ReactNode;
  tone?: 'green' | 'orange' | 'red' | 'neutral';
  onClick?: () => void;
}> = ({ label, value, sublabel, icon, tone = 'neutral', onClick }) => {
  const toneClasses = {
    green: 'bg-[#DCFCE7] text-[#166534]',
    orange: 'bg-[#FEF3C7] text-[#D97706]',
    red: 'bg-red-100 text-[#DC2626]',
    neutral: 'bg-gray-100 text-[#17211B]',
  };
  return (
    <div
      onClick={onClick}
      className={`bg-white rounded-2xl border border-[#E5E7EB] p-5 shadow-sm pro-card-lift animate-fade-up ${
        onClick ? 'cursor-pointer' : ''
      }`}
    >
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wider text-[#667085]">{label}</p>
          <p className="text-2xl font-extrabold text-[#17211B] mt-1.5">{value}</p>
          {sublabel && <p className="text-xs text-[#667085] mt-1">{sublabel}</p>}
        </div>
        <div className={`p-3 rounded-xl transition-transform duration-300 group-hover:scale-110 ${toneClasses[tone]}`}>{icon}</div>
      </div>
    </div>
  );
};

export const StockStatusBadge: React.FC<{ status: StockStatus; manualFlag?: boolean }> = ({
  status,
  manualFlag,
}) => {
  if (status === 'out_of_stock') {
    return (
      <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold bg-red-100 text-[#DC2626]">
        <AlertTriangle className="w-3.5 h-3.5" />
        Out of Stock
      </span>
    );
  }
  if (status === 'low_stock' || status === 'flagged_low' || manualFlag) {
    return (
      <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold bg-[#FEF3C7] text-[#D97706]">
        <AlertTriangle className="w-3.5 h-3.5" />
        {status === 'flagged_low' ? 'Voice Low-Stock Alert' : 'Kam Stock (Low)'}
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold bg-[#DCFCE7] text-[#15803D]">
      <PackageCheck className="w-3.5 h-3.5" />
      In Stock
    </span>
  );
};

export const EmptyState: React.FC<{
  icon: React.ReactNode;
  title: string;
  description: string;
  action?: React.ReactNode;
}> = ({ icon, title, description, action }) => (
  <div className="bg-white rounded-2xl border border-dashed border-[#E5E7EB] p-10 text-center flex flex-col items-center justify-center">
    <div className="w-12 h-12 rounded-2xl bg-[#F8FAF7] border border-[#E5E7EB] flex items-center justify-center text-[#166534] mb-3">
      {icon}
    </div>
    <h3 className="text-base font-bold text-[#17211B]">{title}</h3>
    <p className="text-sm text-[#667085] max-w-md mt-1 mb-4">{description}</p>
    {action}
  </div>
);

export const LoadingSkeleton: React.FC<{ rows?: number }> = ({ rows = 4 }) => (
  <div className="space-y-3 animate-pulse">
    {Array.from({ length: rows }).map((_, idx) => (
      <div key={idx} className="h-16 bg-white rounded-xl border border-[#E5E7EB] p-4 flex items-center justify-between">
        <div className="space-y-2 w-1/2">
          <div className="h-3.5 bg-gray-200 rounded w-3/4" />
          <div className="h-2.5 bg-gray-100 rounded w-1/2" />
        </div>
        <div className="h-6 bg-gray-200 rounded w-20" />
      </div>
    ))}
  </div>
);

export const ErrorState: React.FC<{ message: string; onRetry?: () => void }> = ({ message, onRetry }) => (
  <div className="bg-red-50 border border-red-200 rounded-2xl p-6 flex flex-col sm:flex-row items-center justify-between gap-4">
    <div className="flex items-center gap-3">
      <AlertTriangle className="w-6 h-6 text-[#DC2626] shrink-0" />
      <div>
        <h4 className="text-sm font-bold text-[#17211B]">Could not load data</h4>
        <p className="text-xs text-[#667085] mt-0.5">{message}</p>
      </div>
    </div>
    {onRetry && (
      <button
        onClick={onRetry}
        className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-white border border-[#E5E7EB] text-xs font-semibold text-[#17211B] hover:bg-gray-50"
      >
        <RefreshCw className="w-3.5 h-3.5" />
        Retry
      </button>
    )}
  </div>
);

export const Modal: React.FC<{
  isOpen: boolean;
  onClose: () => void;
  title: string;
  subtitle?: string;
  children: React.ReactNode;
}> = ({ isOpen, onClose, title, subtitle, children }) => {
  if (!isOpen) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4 overflow-y-auto">
      <div className="bg-white rounded-2xl border border-[#E5E7EB] shadow-xl max-w-lg w-full overflow-hidden my-8">
        <div className="flex items-center justify-between px-6 py-4 border-b border-[#E5E7EB]">
          <div>
            <h3 className="text-lg font-bold text-[#17211B]">{title}</h3>
            {subtitle && <p className="text-xs text-[#667085] mt-0.5">{subtitle}</p>}
          </div>
          <button
            onClick={onClose}
            className="p-2 rounded-lg text-[#667085] hover:text-[#17211B] hover:bg-gray-100"
            aria-label="Close modal"
          >
            <X className="w-5 h-5" />
          </button>
        </div>
        <div className="p-6">{children}</div>
      </div>
    </div>
  );
};

export const ConfirmDialog: React.FC<{
  isOpen: boolean;
  title: string;
  description: string;
  confirmLabel?: string;
  tone?: 'danger' | 'primary';
  isLoading?: boolean;
  onConfirm: () => void;
  onCancel: () => void;
}> = ({
  isOpen,
  title,
  description,
  confirmLabel = 'Confirm',
  tone = 'primary',
  isLoading,
  onConfirm,
  onCancel,
}) => {
  if (!isOpen) return null;
  return (
    <Modal isOpen={isOpen} onClose={onCancel} title={title}>
      <p className="text-sm text-[#667085] leading-relaxed mb-6">{description}</p>
      <div className="flex items-center justify-end gap-3">
        <button
          type="button"
          onClick={onCancel}
          disabled={isLoading}
          className="px-4 py-2.5 rounded-xl border border-[#E5E7EB] text-sm font-semibold text-[#17211B] hover:bg-gray-50"
        >
          Cancel
        </button>
        <button
          type="button"
          onClick={onConfirm}
          disabled={isLoading}
          className={`px-5 py-2.5 rounded-xl text-sm font-semibold text-white transition-colors ${
            tone === 'danger'
              ? 'bg-[#DC2626] hover:bg-red-700'
              : 'bg-[#166534] hover:bg-[#14532D]'
          } disabled:opacity-50`}
        >
          {isLoading ? 'Processing...' : confirmLabel}
        </button>
      </div>
    </Modal>
  );
};

export const DateRangeSelector: React.FC<{
  startDate: string;
  endDate: string;
  onChange: (start: string, end: string) => void;
}> = ({ startDate, endDate, onChange }) => {
  const todayStr = new Date().toISOString().slice(0, 10);
  const setPreset = (daysBack: number) => {
    const end = new Date();
    const start = new Date();
    start.setDate(end.getDate() - daysBack);
    onChange(start.toISOString().slice(0, 10), end.toISOString().slice(0, 10));
  };
  return (
    <div className="flex flex-wrap items-center gap-2 bg-white border border-[#E5E7EB] rounded-xl p-1.5">
      <button
        type="button"
        onClick={() => onChange(todayStr, todayStr)}
        className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-colors ${
          startDate === todayStr && endDate === todayStr
            ? 'bg-[#166534] text-white'
            : 'text-[#667085] hover:text-[#17211B]'
        }`}
      >
        Aaj (Today)
      </button>
      <button
        type="button"
        onClick={() => setPreset(6)}
        className="px-3 py-1.5 rounded-lg text-xs font-semibold text-[#667085] hover:text-[#17211B]"
      >
        7 Days
      </button>
      <button
        type="button"
        onClick={() => setPreset(29)}
        className="px-3 py-1.5 rounded-lg text-xs font-semibold text-[#667085] hover:text-[#17211B]"
      >
        30 Days
      </button>
      <div className="flex items-center gap-1.5 pl-2 border-l border-[#E5E7EB]">
        <Calendar className="w-3.5 h-3.5 text-[#667085]" />
        <input
          type="date"
          value={startDate}
          onChange={(e) => onChange(e.target.value, endDate)}
          className="text-xs text-[#17211B] bg-transparent focus:outline-none"
          aria-label="Start date"
        />
        <span className="text-xs text-[#667085]">–</span>
        <input
          type="date"
          value={endDate}
          onChange={(e) => onChange(startDate, e.target.value)}
          className="text-xs text-[#17211B] bg-transparent focus:outline-none"
          aria-label="End date"
        />
      </div>
    </div>
  );
};
