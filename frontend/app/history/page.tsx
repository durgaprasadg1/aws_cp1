"use client";
import { useState } from "react";
import Shell from "@/components/Shell";
import ReportCard from "@/components/ReportCard";
import { CATEGORIES } from "@/components/ReportForm";
import { Badge, Card, DataTable, Empty, Field, Input, Select, SkeletonCards, TableSkeleton, fmt } from "@/components/ui";
import { useFetch } from "@/lib/useFetch";

export default function History() {
  const [type, setT] = useState(""); const [status, setS] = useState(""); const [from, setF] = useState(""); const [to, setTo] = useState("");
  const reps = useFetch<any[]>(`/me/reports?type=${type}&status=${status}&from=${from}&to=${to}`);
  const rets = useFetch<any[]>("/me/returns"); const m = useFetch<any[]>("/matches"); const c = useFetch<any[]>("/contacts");
  void CATEGORIES;
  return <Shell title="My history">
    <div className="mb-5 grid gap-3 sm:grid-cols-4">
      <Field label="Report type"><Select value={type} onChange={(e) => setT(e.target.value)}><option value="">All types</option><option>LOST</option><option>FOUND</option></Select></Field>
      <Field label="Status"><Select value={status} onChange={(e) => setS(e.target.value)}><option value="">All statuses</option><option>ACTIVE</option><option>RETURNED</option><option>EXPIRED</option></Select></Field>
      <Field label="From date"><Input type="date" value={from} onChange={(e) => setF(e.target.value)} /></Field>
      <Field label="To date"><Input type="date" value={to} onChange={(e) => setTo(e.target.value)} /></Field>
    </div>
    <h2 className="mb-3 text-xl font-bold">My reports</h2>
    {reps.loading ? <SkeletonCards /> : !reps.data?.length ? <Empty text="No reports match these filters." /> : <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">{reps.data.map((r) => <ReportCard key={r.reportId} r={r} />)}</div>}
    <h2 className="mb-3 mt-8 text-xl font-bold">Return history</h2>
    {rets.loading ? <TableSkeleton /> : <DataTable rows={rets.data || []} cols={[{ key: "itemName", label: "Item" }, { key: "role", label: "Role", render: (r) => <Badge>{r.role === "RETURNED" ? "I returned it" : "Returned to me"}</Badge> }, { key: "returnedAt", label: "Date", render: (r) => fmt(r.returnedAt) }]} />}
    <h2 className="mb-3 mt-8 text-xl font-bold">Possible matches</h2>
    {m.loading ? <TableSkeleton /> : <DataTable rows={m.data || []} cols={[{ key: "l", label: "My lost item", render: (r) => r.lostReport.itemName }, { key: "f", label: "Possible match", render: (r) => r.foundReport.itemName }, { key: "score", label: "Score", render: (r) => Math.round(r.score * 100) + "%" }]} />}
    <h2 className="mb-3 mt-8 text-xl font-bold">Contact requests</h2>
    {c.loading ? <TableSkeleton /> : <DataTable rows={c.data || []} cols={[{ key: "otherParty", label: "With" }, { key: "status", label: "Status" }, { key: "createdAt", label: "Date", render: (r) => fmt(r.createdAt) }]} />}
    <Card className="mt-8 text-sm">Reports older than 30 days are marked EXPIRED automatically; history is always kept.</Card>
  </Shell>;
}
