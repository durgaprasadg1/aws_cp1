"use client";
import { useState } from "react";
import { CATEGORIES } from "@/components/ReportForm";
import Shell from "@/components/Shell";
import { Badge, DataTable, Field, Select, TableSkeleton, fmt } from "@/components/ui";
import { useFetch } from "@/lib/useFetch";

export default function AdminReports() {
  const [t, setT] = useState(""); const [s, setS] = useState(""); const [c, setC] = useState("");
  const { data, loading } = useFetch<any[]>(`/admin/reports?type=${t}&status=${s}&category=${encodeURIComponent(c)}`);
  return <Shell title="Report management" admin><div className="mb-4 grid gap-3 sm:grid-cols-3">
    <Field label="Report type"><Select value={t} onChange={(e) => setT(e.target.value)}><option value="">All types</option><option>LOST</option><option>FOUND</option></Select></Field>
    <Field label="Status"><Select value={s} onChange={(e) => setS(e.target.value)}><option value="">All statuses</option><option>ACTIVE</option><option>RETURNED</option><option>EXPIRED</option></Select></Field>
    <Field label="Category"><Select value={c} onChange={(e) => setC(e.target.value)}><option value="">All categories</option>{CATEGORIES.map((x) => <option key={x}>{x}</option>)}</Select></Field></div>
    {loading ? <TableSkeleton /> : <DataTable rows={data || []} cols={[{ key: "itemName", label: "Item" }, { key: "type", label: "Type", render: (r) => <Badge>{r.type}</Badge> }, { key: "category", label: "Category" }, { key: "status", label: "Status" }, { key: "userId", label: "Reporter ID" }, { key: "createdAt", label: "Created", render: (r) => fmt(r.createdAt) }]} />}</Shell>;
}
