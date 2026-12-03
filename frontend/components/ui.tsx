"use client";
import clsx from "clsx";
import React from "react";

// shadcn/ui-style primitives (hand-rolled, no extra deps; swap for `npx shadcn add` if preferred)
export const Button = ({ variant = "primary", className, ...p }: React.ButtonHTMLAttributes<HTMLButtonElement> & { variant?: "primary" | "ghost" | "danger" }) => (
  <button {...p} className={clsx("rounded-lg px-4 py-2 text-base font-semibold border transition-colors disabled:opacity-50",
    variant === "primary" && "bg-lav border-lav text-ink hover:bg-[#b98bb9]",
    variant === "ghost" && "bg-white border-olive text-ink hover:bg-olive/30",
    variant === "danger" && "bg-ink text-white border-ink hover:bg-black", className)} />
);
export const Card = ({ className, ...p }: React.HTMLAttributes<HTMLDivElement>) =>
  <div {...p} className={clsx("rounded-xl border border-olive/60 bg-white p-5 shadow-sm", className)} />;
const field = "w-full rounded-lg border border-olive bg-white px-3 py-2 text-base text-ink focus:outline-none focus:ring-2 focus:ring-lav";
export const Input = (p: React.InputHTMLAttributes<HTMLInputElement>) => <input {...p} className={clsx(field, p.className)} />;
export const Textarea = (p: React.TextareaHTMLAttributes<HTMLTextAreaElement>) => <textarea rows={4} {...p} className={clsx(field, p.className)} />;
export const Select = (p: React.SelectHTMLAttributes<HTMLSelectElement>) => <select {...p} className={clsx(field, p.className)} />;
export const Label = ({ children, ...p }: React.LabelHTMLAttributes<HTMLLabelElement>) => <label {...p} className="mb-1 block text-base font-semibold">{children}</label>;
export const Field = ({ label, children, className }: { label: string; children: React.ReactNode; className?: string }) => (
  <label className={clsx("mb-4 block", className)}>
    <span className="mb-1 block text-base font-semibold">{label}</span>
    {children}
  </label>
);
export const Badge = ({ children, tone = "olive" }: { children: React.ReactNode; tone?: "olive" | "lav" | "ink" }) =>
  <span className={clsx("rounded-full px-3 py-0.5 text-sm font-semibold", tone === "olive" && "bg-olive/50", tone === "lav" && "bg-lav/60", tone === "ink" && "bg-ink text-white")}>{children}</span>;
export const Skeleton = ({ className = "h-6 w-full" }: { className?: string }) => <div className={clsx("skeleton", className)} />;
export const SkeletonCards = ({ n = 3 }: { n?: number }) => <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">{Array.from({ length: n }).map((_, i) => <Card key={i}><Skeleton className="mb-3 h-6 w-2/3" /><Skeleton className="mb-2 h-4" /><Skeleton className="h-4 w-1/2" /></Card>)}</div>;
export const Calm = ({ text = "Working…" }: { text?: string }) => <span className="calm text-base">{text}</span>;
export const ErrorNote = ({ msg }: { msg: string }) => msg ? <p role="alert" className="mb-3 rounded-lg border border-ink/30 bg-white p-3 text-base">⚠ {msg}</p> : null;
export const Empty = ({ text }: { text: string }) => <Card className="text-center text-lg">{text}</Card>;

export function DataTable({ cols, rows }: { cols: { key: string; label: string; render?: (r: any) => React.ReactNode }[]; rows: any[] }) {
  if (!rows.length) return <Empty text="Nothing to show yet." />;
  return (
    <div className="overflow-x-auto rounded-xl border border-olive/60 bg-white">
      <table className="w-full text-left text-base">
        <thead className="bg-lav/40"><tr>{cols.map((c) => <th key={c.key} className="px-3 py-2">{c.label}</th>)}</tr></thead>
        <tbody>{rows.map((r, i) => <tr key={i} className="border-t border-olive/40">{cols.map((c) => <td key={c.key} className="px-3 py-2 align-top">{c.render ? c.render(r) : String(r[c.key] ?? "—")}</td>)}</tr>)}</tbody>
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
