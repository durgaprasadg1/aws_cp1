"use client";

import { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";

type ToastKind = "success" | "error" | "warning" | "info";
type Toast = { id: number; kind: ToastKind; message: string };
type ToastFn = (message: string, kind?: ToastKind) => void;
const ToastContext = createContext<ToastFn>(() => {});

const styles: Record<ToastKind, string> = {
  success: "border-emerald-200 bg-emerald-50 text-emerald-950",
  error: "border-red-200 bg-red-50 text-red-950",
  warning: "border-amber-200 bg-amber-50 text-amber-950",
  info: "border-slate-200 bg-white text-slate-900",
};

function ToastIcon({ kind }: { kind: ToastKind }) {
  return <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className="mt-0.5 h-5 w-5 shrink-0">
    {kind === "success" ? <><circle cx="12" cy="12" r="9" /><path d="m8 12 2.5 2.5L16 9" /></>
      : kind === "error" ? <><circle cx="12" cy="12" r="9" /><path d="M12 8v5m0 3h.01" /></>
        : kind === "warning" ? <><path d="m12 3 10 18H2L12 3Z" /><path d="M12 9v4m0 3h.01" /></>
          : <><circle cx="12" cy="12" r="9" /><path d="M12 11v5m0-8h.01" /></>}
  </svg>;
}

export function ToastProvider({ children }: { children: React.ReactNode }) {
  const [toasts, setToasts] = useState<Toast[]>([]);
  const nextId = useRef(0);
  const timers = useRef(new Map<number, number>());
  const dismiss = useCallback((id: number) => {
    const timer = timers.current.get(id);
    if (timer !== undefined) window.clearTimeout(timer);
    timers.current.delete(id);
    setToasts(current => current.filter(toast => toast.id !== id));
  }, []);
  const toast = useCallback<ToastFn>((message, kind = "info") => {
    const text = message.trim();
    if (!text) return;
    const id = ++nextId.current;
    setToasts(current => [...current.slice(-3), { id, kind, message: text }]);
    timers.current.set(id, window.setTimeout(() => dismiss(id), 4500));
  }, [dismiss]);
  useEffect(() => () => { for (const timer of timers.current.values()) window.clearTimeout(timer); }, []);

  return <ToastContext.Provider value={toast}>
    {children}
    <div aria-live="polite" aria-relevant="additions removals" className="pointer-events-none fixed inset-x-3 top-3 z-[200] flex flex-col items-end gap-2 sm:left-auto sm:right-5 sm:w-[min(26rem,calc(100vw-2.5rem))]">
      {toasts.map(item => <div key={item.id} role={item.kind === "error" ? "alert" : "status"} className={`toast-enter pointer-events-auto flex w-full items-start gap-3 rounded-xl border px-4 py-3 shadow-lg ${styles[item.kind]}`}>
        <ToastIcon kind={item.kind} />
        <p className="min-w-0 flex-1 text-sm font-medium leading-5">{item.message}</p>
        <button type="button" aria-label="Dismiss notification" onClick={() => dismiss(item.id)} className="rounded-md p-1 opacity-70 transition hover:bg-black/5 hover:opacity-100">×</button>
      </div>)}
    </div>
  </ToastContext.Provider>;
}

export function useToast() { return useContext(ToastContext); }
