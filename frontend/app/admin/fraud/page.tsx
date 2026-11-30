"use client";
import { useState } from "react";
import Shell from "@/components/Shell";
import { Badge, Button, Calm, DataTable, ErrorNote, TableSkeleton, fmt } from "@/components/ui";
import { api } from "@/lib/api";
import { useFetch } from "@/lib/useFetch";

export default function Fraud() {
  const { data, loading, reload } = useFetch<any[]>("/admin/fraud"); const [busy, setB] = useState(false); const [err, setErr] = useState("");
  async function run() { setB(true); setErr(""); try { await api("/admin/fraud/run", { method: "POST" }); reload(); } catch (e: any) { setErr(e.message); } setB(false); }
  async function review(f: any, status: string) {
    const reason = prompt(`Review note for ${status} (required, audited):`); if (!reason) return;
    try { await api(`/admin/fraud/${f.flagId}/review`, { method: "POST", body: { status, reason } }); reload(); } catch (e: any) { setErr(e.message); }
  }
  return <Shell title="Fraud monitoring" admin>
    <p className="mb-4 max-w-2xl text-lg">Flags are signals for human review only. Nothing here accuses or restricts a user automatically.</p>
    <ErrorNote msg={err} /><Button className="mb-4" disabled={busy} onClick={run}>{busy ? <Calm text="Scanning…" /> : "Run scan now"}</Button>
    {loading ? <TableSkeleton /> : <DataTable rows={data || []} cols={[{ key: "rule", label: "Rule" }, { key: "detail", label: "Detail" }, { key: "subject", label: "Subject" }, { key: "status", label: "Status", render: (f) => <Badge>{f.status}</Badge> }, { key: "createdAt", label: "Raised", render: (f) => fmt(f.createdAt) },
      { key: "a", label: "Review", render: (f) => f.status === "OPEN" ? <div className="flex gap-1"><Button variant="ghost" className="px-2 py-0.5 text-sm" onClick={() => review(f, "REVIEWED")}>Reviewed</Button><Button variant="ghost" className="px-2 py-0.5 text-sm" onClick={() => review(f, "DISMISSED")}>Dismiss</Button></div> : f.reviewNote }]} />}</Shell>;
}
