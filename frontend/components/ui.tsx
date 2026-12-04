"use client";
import clsx from "clsx";
import React from "react";
import { useState } from "react";

// shadcn/ui-style primitives (hand-rolled, no extra deps; swap for `npx shadcn add` if preferred)
export const Button = ({ variant = "primary", className, ...p }: React.ButtonHTMLAttributes<HTMLButtonElement> & { variant?: "primary" | "ghost" | "danger" }) => (
  <button {...p} className={clsx("rounded-xl border px-4 py-2.5 text-sm font-semibold transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-55",
    variant === "primary" && "border-lav bg-lav text-white shadow-sm hover:bg-[#125943] focus-visible:ring-lav",
    variant === "ghost" && "border-[#D9DED1] bg-white text-ink hover:bg-[#E1E9DC] focus-visible:ring-lav",
    variant === "danger" && "border-red-700 bg-red-700 text-white hover:bg-red-800 focus-visible:ring-red-700", className)} />
);
export const Card = ({ className, ...p }: React.HTMLAttributes<HTMLDivElement>) =>
  <div {...p} className={clsx("rounded-2xl border border-[#E3E5DC] bg-white p-5 shadow-[0_8px_24px_rgba(32,40,32,0.04)] sm:p-6", className)} />;
const field = "w-full rounded-xl border border-[#DADDD3] bg-white px-3.5 py-2.5 text-sm text-ink placeholder:text-[#92998F] transition focus:border-lav focus:outline-none focus:ring-2 focus:ring-lav/20 disabled:cursor-not-allowed disabled:bg-[#F5F3EB]";
export const Input = (p: React.InputHTMLAttributes<HTMLInputElement>) => <input {...p} className={clsx(field, p.className)} />;
export function PasswordInput(p: React.InputHTMLAttributes<HTMLInputElement>) {
  const [visible, setVisible] = useState(false);
  return <div className="relative">
    <input {...p} type={visible ? "text" : "password"} className={clsx(field, "pr-12", p.className)} />
    <button type="button" aria-label={visible ? "Hide password" : "Show password"} aria-pressed={visible}
      onClick={() => setVisible(value => !value)} className="absolute inset-y-0 right-1 flex w-10 items-center justify-center rounded-lg text-[#737B70] transition hover:bg-[#F5F3EB] hover:text-[#176B52]">
      {visible ? <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" className="h-5 w-5"><path d="M3 3l18 18M10.6 10.6a2 2 0 0 0 2.8 2.8" /><path d="M9.9 5.2A10.7 10.7 0 0 1 12 5c5.8 0 9 7 9 7a14 14 0 0 1-3.1 3.8M6.2 6.2C4.1 7.7 3 12 3 12s3.2 7 9 7a9.9 9.9 0 0 0 3-.5" /></svg>
        : <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" className="h-5 w-5"><path d="M2.5 12s3.3-7 9.5-7 9.5 7 9.5 7-3.3 7-9.5 7-9.5-7-9.5-7Z" /><circle cx="12" cy="12" r="3" /></svg>}
    </button>
  </div>;
}
export const Textarea = (p: React.TextareaHTMLAttributes<HTMLTextAreaElement>) => <textarea rows={4} {...p} className={clsx(field, p.className)} />;
export const Select = (p: React.SelectHTMLAttributes<HTMLSelectElement>) => <select {...p} className={clsx(field, p.className)} />;
export const Label = ({ children, ...p }: React.LabelHTMLAttributes<HTMLLabelElement>) => <label {...p} className="mb-1.5 block text-sm font-semibold text-[#354039]">{children}</label>;
export const Field = ({ label, children }: { label: string; children: React.ReactNode }) => <div className="mb-4"><Label>{label}</Label>{children}</div>;
export const Badge = ({ children, tone = "olive" }: { children: React.ReactNode; tone?: "olive" | "lav" | "ink" }) =>
  <span className={clsx("inline-flex items-center rounded-full px-3 py-1 text-xs font-semibold", tone === "olive" && "bg-[#EEF1E8] text-[#456048]", tone === "lav" && "bg-[#E4EFE9] text-[#176B52]", tone === "ink" && "bg-[#202820] text-white")}>{children}</span>;
export const Skeleton = ({ className = "h-6 w-full" }: { className?: string }) => <div className={clsx("skeleton", className)} />;
export const SkeletonCards = ({ n = 3 }: { n?: number }) => <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">{Array.from({ length: n }).map((_, i) => <Card key={i}><Skeleton className="mb-3 h-6 w-2/3" /><Skeleton className="mb-2 h-4" /><Skeleton className="h-4 w-1/2" /></Card>)}</div>;
export const Calm = ({ text = "Working…" }: { text?: string }) => <span className="calm text-base">{text}</span>;
export const ErrorNote = ({ msg }: { msg: string }) => msg ? <p role="alert" className="mb-4 rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-800">⚠ {msg}</p> : null;
export const Empty = ({ text }: { text: string }) => <Card className="py-12 text-center text-base text-[#737B70]"><div className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-full bg-[#EEF1E8] text-xl text-[#176B52]">⌕</div>{text}</Card>;

export function DataTable({ cols, rows }: { cols: { key: string; label: string; render?: (r: any) => React.ReactNode }[]; rows: any[] }) {
  if (!rows.length) return <Empty text="Nothing to show yet." />;
  return (
    <div className="overflow-x-auto rounded-2xl border border-[#E3E5DC] bg-white">
      <table className="w-full text-left text-sm">
        <thead className="bg-[#F5F3EB] text-xs uppercase tracking-wide text-[#737B70]"><tr>{cols.map((c) => <th key={c.key} className="px-4 py-3 font-semibold">{c.label}</th>)}</tr></thead>
        <tbody>{rows.map((r, i) => <tr key={i} className="border-t border-[#E3E5DC] transition hover:bg-[#FAFBF8]">{cols.map((c) => <td key={c.key} className="px-4 py-3 align-top">{c.render ? c.render(r) : String(r[c.key] ?? "—")}</td>)}</tr>)}</tbody>
      </table>
    </div>
  );
}
export const TableSkeleton = () => <Card>{[0, 1, 2, 3].map((i) => <Skeleton key={i} className="mb-3 h-6" />)}</Card>;
export const Bars = ({ data }: { data: Record<string, number> }) => {
  const max = Math.max(1, ...Object.values(data));
  return <div className="space-y-2">{Object.entries(data).map(([k, v]) => <div key={k} className="flex items-center gap-3"><span className="w-48 shrink-0 text-base">{k}</span><div className="h-5 rounded bg-lav" style={{ width: `${(v / max) * 100}%`, minWidth: 4 }} /><span>{v}</span></div>)}</div>;
};
export const fmt = (s?: string) => (s ? new Date(s).toLocaleString() : "—");
