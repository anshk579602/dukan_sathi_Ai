import React, { createContext, useContext, useState, useCallback } from 'react';
import { CheckCircle2, AlertTriangle, XCircle, Info, X, PhoneOff } from 'lucide-react';

export type ToastType = 'success' | 'error' | 'warning' | 'info';

interface ToastItem {
  id: string;
  type: ToastType;
  title: string;
  message?: string;
}

export interface TopAlertAction {
  label: string;
  onClick: () => void;
  variant?: 'primary' | 'secondary';
  testId?: string;
}

export interface TopAlertItem {
  id: string;
  type: 'warning' | 'error' | 'info' | 'success';
  title: string;
  message: string;
  customerId?: string | null;
  customerName?: string | null;
  actions?: TopAlertAction[];
  durationMs?: number;
}

interface ToastContextValue {
  showToast: (type: ToastType, title: string, message?: string) => void;
  showTopAlert: (alert: Omit<TopAlertItem, 'id'>) => void;
  dismissTopAlert: (id?: string) => void;
}

const ToastContext = createContext<ToastContextValue | undefined>(undefined);

export const ToastProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [toasts, setToasts] = useState<ToastItem[]>([]);
  const [topAlerts, setTopAlerts] = useState<TopAlertItem[]>([]);

  const showToast = useCallback((type: ToastType, title: string, message?: string) => {
    const id = `${Date.now()}-${Math.random().toString(36).slice(2, 6)}`;
    setToasts((prev) => [...prev, { id, type, title, message }]);
    setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 4500);
  }, []);

  const showTopAlert = useCallback((alert: Omit<TopAlertItem, 'id'>) => {
    const id = `top-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`;
    setTopAlerts((prev) => {
      // Deduplicate identical active alert for the same customer
      const filtered = prev.filter(
        (a) => !(a.customerName && alert.customerName && a.customerName === alert.customerName && a.title === alert.title)
      );
      return [{ id, ...alert }, ...filtered].slice(0, 3);
    });
    const ttl = alert.durationMs ?? (alert.actions && alert.actions.length > 0 ? 14000 : 9500);
    setTimeout(() => {
      setTopAlerts((prev) => prev.filter((a) => a.id !== id));
    }, ttl);
  }, []);

  const dismissTopAlert = useCallback((id?: string) => {
    if (!id) {
      setTopAlerts([]);
      return;
    }
    setTopAlerts((prev) => prev.filter((a) => a.id !== id));
  }, []);

  const removeToast = (id: string) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  };

  return (
    <ToastContext.Provider value={{ showToast, showTopAlert, dismissTopAlert }}>
      {/* Prominent TOP-of-screen alert pop-up banner (e.g., Missing Customer Phone for WhatsApp Receipt) */}
      {topAlerts.length > 0 && (
        <div
          role="alert"
          aria-live="assertive"
          data-testid="top-alert-container"
          className="fixed top-3 inset-x-0 z-[60] flex flex-col items-center gap-2 px-4 pointer-events-none"
        >
          {topAlerts.map((alert) => {
            const palette =
              alert.type === 'error'
                ? 'bg-red-600 text-white border-red-800'
                : alert.type === 'success'
                ? 'bg-[#166534] text-white border-green-900'
                : 'bg-[#B45309] text-white border-amber-900';

            return (
              <div
                key={alert.id}
                data-testid="top-alert-banner"
                className={`pointer-events-auto max-w-2xl w-full rounded-2xl border-2 shadow-2xl px-4 py-3.5 flex items-start gap-3 animate-fade-up ${palette}`}
              >
                <div className="p-2 rounded-xl bg-white/15 shrink-0 mt-0.5">
                  {alert.type === 'warning' ? (
                    <PhoneOff className="w-5 h-5 text-amber-200" />
                  ) : alert.type === 'error' ? (
                    <XCircle className="w-5 h-5 text-red-100" />
                  ) : (
                    <CheckCircle2 className="w-5 h-5 text-emerald-200" />
                  )}
                </div>
                <div className="flex-1 min-w-0">
                  <p className="text-sm font-extrabold tracking-tight leading-snug">
                    {alert.title}
                  </p>
                  <p className="text-xs sm:text-sm text-white/95 mt-0.5 leading-relaxed font-medium">
                    {alert.message}
                  </p>
                  {alert.actions && alert.actions.length > 0 && (
                    <div className="flex flex-wrap items-center gap-2 mt-2.5">
                      {alert.actions.map((act, idx) => (
                        <button
                          key={`${alert.id}-act-${idx}`}
                          type="button"
                          data-testid={act.testId}
                          onClick={act.onClick}
                          className={`px-3 py-1 rounded-lg text-xs font-extrabold transition-colors shadow-sm ${
                            act.variant === 'primary'
                              ? 'bg-[#F59E0B] hover:bg-[#D97706] text-[#17211B]'
                              : 'bg-white/20 hover:bg-white/30 text-white border border-white/25'
                          }`}
                        >
                          {act.label}
                        </button>
                      ))}
                    </div>
                  )}
                </div>
                <button
                  type="button"
                  onClick={() => dismissTopAlert(alert.id)}
                  className="p-1.5 rounded-lg bg-white/15 hover:bg-white/25 text-white shrink-0"
                  aria-label="Dismiss top alert"
                >
                  <X className="w-4 h-4" />
                </button>
              </div>
            );
          })}
        </div>
      )}

      {children}

      {/* Bottom-right non-blocking toasts */}
      <div
        aria-live="polite"
        className="fixed bottom-20 md:bottom-6 right-4 z-50 flex flex-col gap-2.5 max-w-md w-full pointer-events-none px-4 md:px-0"
      >
        {toasts.map((t) => {
          const styles: Record<ToastType, { border: string; icon: React.ReactNode }> = {
            success: {
              border: 'border-l-4 border-l-[#15803D] bg-white',
              icon: <CheckCircle2 className="w-5 h-5 text-[#15803D] shrink-0" />,
            },
            error: {
              border: 'border-l-4 border-l-[#DC2626] bg-white',
              icon: <XCircle className="w-5 h-5 text-[#DC2626] shrink-0" />,
            },
            warning: {
              border: 'border-l-4 border-l-[#D97706] bg-white',
              icon: <AlertTriangle className="w-5 h-5 text-[#D97706] shrink-0" />,
            },
            info: {
              border: 'border-l-4 border-l-[#166534] bg-white',
              icon: <Info className="w-5 h-5 text-[#166534] shrink-0" />,
            },
          };
          const st = styles[t.type];
          return (
            <div
              key={t.id}
              className={`pointer-events-auto flex items-start gap-3 p-4 rounded-xl shadow-lg border border-[#E5E7EB] ${st.border}`}
            >
              {st.icon}
              <div className="flex-1 min-w-0">
                <p className="text-sm font-semibold text-[#17211B]">{t.title}</p>
                {t.message && <p className="text-xs text-[#667085] mt-0.5 leading-relaxed">{t.message}</p>}
              </div>
              <button
                onClick={() => removeToast(t.id)}
                className="text-[#667085] hover:text-[#17211B] p-1"
                aria-label="Close notification"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
          );
        })}
      </div>
    </ToastContext.Provider>
  );
};

export function useToast(): ToastContextValue {
  const ctx = useContext(ToastContext);
  if (!ctx) throw new Error('useToast must be used within ToastProvider');
  return ctx;
}
