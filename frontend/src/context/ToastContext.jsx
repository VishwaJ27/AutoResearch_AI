import { createContext, useCallback, useContext, useState } from "react";
import { CheckCircle, XCircle, AlertTriangle, Info, X } from "lucide-react";

const ToastContext = createContext(null);

const ICONS = {
  success: <CheckCircle size={16} className="text-success shrink-0" />,
  error:   <XCircle    size={16} className="text-danger  shrink-0" />,
  warning: <AlertTriangle size={16} className="text-warning shrink-0" />,
  info:    <Info       size={16} className="text-info    shrink-0" />,
};

const BORDERS = {
  success: "border-l-success",
  error:   "border-l-danger",
  warning: "border-l-warning",
  info:    "border-l-accent",
};

let _id = 0;

export function ToastProvider({ children }) {
  const [toasts, setToasts] = useState([]);

  const dismiss = useCallback((id) =>
    setToasts((t) => t.filter((x) => x.id !== id)), []);

  const toast = useCallback((message, type = "info", duration = 4000) => {
    const id = ++_id;
    setToasts((t) => [...t, { id, message, type }]);
    if (duration > 0) setTimeout(() => dismiss(id), duration);
    return id;
  }, [dismiss]);

  return (
    <ToastContext.Provider value={toast}>
      {children}
      {/* Toast container */}
      <div
        aria-live="polite"
        className="fixed bottom-4 right-4 z-50 flex flex-col gap-2 w-80 max-w-[calc(100vw-2rem)]"
      >
        {toasts.map((t) => (
          <div
            key={t.id}
            className={`
              glass flex items-start gap-3 p-3 text-sm animate-slide-in
              border-l-2 ${BORDERS[t.type]}
            `}
          >
            {ICONS[t.type]}
            <p className="flex-1 text-text-primary leading-snug">{t.message}</p>
            <button
              onClick={() => dismiss(t.id)}
              className="text-text-secondary hover:text-text-primary mt-px shrink-0"
              aria-label="Dismiss"
            >
              <X size={14} />
            </button>
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  );
}

/** @returns {(message: string, type?: 'success'|'error'|'warning'|'info', duration?: number) => number} */
export const useToast = () => {
  const ctx = useContext(ToastContext);
  if (!ctx) throw new Error("useToast must be used inside <ToastProvider>");
  return ctx;
};
