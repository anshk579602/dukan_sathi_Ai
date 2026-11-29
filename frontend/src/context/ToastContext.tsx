import React, { createContext, useContext, useState, useCallback } from 'react';
import { CheckCircle2, AlertTriangle, XCircle, Info, X } from 'lucide-react';

export type ToastType = 'success' | 'error' | 'warning' | 'info';

interface ToastItem {
  id: string;
  type: ToastType;
  title: string;
  message?: string;
}

interface ToastContextValue {
  showToast: (type: ToastType, title: string, message?: string) => void;
}

const ToastContext = createContext<ToastContextValue | undefined>(undefined);

export const ToastProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [toasts, setToasts] = useState<ToastItem[]>([]);

  const showToast = useCallback((type: ToastType, title: string, message?: string) => {
    const id = `${Date.now()}-${Math.random().toString(36).slice(2, 6)}`;
    setToasts((prev) => [...prev, { id, type, title, message }]);
    setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 4500);
  }, []);

  const removeToast = (id: string) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  };

  return (
    <ToastContext.Provider value={{ showToast }}>
      {children}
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
