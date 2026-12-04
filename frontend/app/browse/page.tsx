"use client";
import { useState } from "react";
import ReportCard from "@/components/ReportCard";
import { CATEGORIES } from "@/components/ReportForm";
import Shell from "@/components/Shell";
import { Empty, Field, Input, Select, SkeletonCards } from "@/components/ui";
import { useFetch } from "@/lib/useFetch";

export default function Browse() {
  const [type, setT] = useState(""); const [cat, setC] = useState(""); const [q, setQ] = useState("");
  const { data, loading, error } = useFetch<any[]>(`/reports?type=${type}&category=${encodeURIComponent(cat)}&q=${encodeURIComponent(q)}`);
  return <Shell title="Browse items">
    <div className="mb-5 grid gap-3 sm:grid-cols-3">
      <Field label="Report type"><Select value={type} onChange={(e) => setT(e.target.value)}><option value="">Lost & Found</option><option>LOST</option><option>FOUND</option></Select></Field>
      <Field label="Category"><Select value={cat} onChange={(e) => setC(e.target.value)}><option value="">All categories</option>{CATEGORIES.map((c) => <option key={c}>{c}</option>)}</Select></Field>
      <Field label="Search"><Input placeholder="Search…" value={q} onChange={(e) => setQ(e.target.value)} /></Field>
    </div>
    {error && <p>{error}</p>}{loading ? <SkeletonCards n={6} /> : !data?.length ? <Empty text="No active items found." /> : <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">{data.map((r) => <ReportCard key={r.reportId} r={r} />)}</div>}
  </Shell>;
}
