"use client";
import { useState } from "react";
import ReportCard from "@/components/ReportCard";
import Shell from "@/components/Shell";
import { Badge, Button, Card, Empty, ErrorNote, SkeletonCards } from "@/components/ui";
import { api } from "@/lib/api";
import { useFetch } from "@/lib/useFetch";

export default function Matches() {
  const { data, loading, reload } = useFetch<any[]>("/matches");
  const [err, setErr] = useState(""); const [note, setNote] = useState("");
  const act = async (fn: () => Promise<any>, ok: string) => { setErr(""); try { await fn(); setNote(ok); reload(); } catch (e: any) { setErr(e.message); } };
  return <Shell title="Possible matches">
    <p className="mb-4 max-w-2xl text-lg">These are automated <b>possible</b> matches. Nothing is confirmed until you verify the item in person. Only you can confirm recovery of your lost item.</p>
    <ErrorNote msg={err} />{note && <p className="mb-3 rounded-lg bg-olive/40 p-3">{note}</p>}
    {loading ? <SkeletonCards n={2} /> : !data?.length ? <Empty text="No possible matches right now." /> : <div className="space-y-6">{data.map((m) => (
      <Card key={m.lostReport.reportId + m.foundReport.reportId}>
        <div className="mb-3 flex flex-wrap items-center gap-2"><Badge tone="lav">{m.label}</Badge><b>Score {Math.round(m.score * 100)}%</b>
          <span className="text-sm">image {m.components?.image == null ? "n/a" : Math.round(m.components.image * 100) + "%"} · description {Math.round((m.components?.description ?? 0) * 100)}% · attributes {m.components?.structured == null ? "n/a" : Math.round(m.components.structured * 100) + "%"}</span></div>
        <div className="grid gap-4 md:grid-cols-2"><ReportCard r={m.lostReport} /><ReportCard r={m.foundReport} /></div>
        {m.evaluation && <div className="mt-3 text-base"><p><b>AI review:</b> {m.evaluation.summary}</p>
          {!!m.evaluation.matching_attributes?.length && <p>✔ Matching: {m.evaluation.matching_attributes.join(", ")}</p>}
          {!!m.evaluation.contradictory_attributes?.length && <p>⚠ Contradictions: {m.evaluation.contradictory_attributes.join(", ")}</p>}
          {!!m.evaluation.missing_information?.length && <p>ℹ Missing info: {m.evaluation.missing_information.join(", ")}</p>}</div>}
        <div className="mt-4 flex flex-wrap gap-2">
          <Button variant="ghost" onClick={() => act(() => api(`/matches/${m.lostReport.reportId}/${m.foundReport.reportId}/dismiss`, { method: "POST" }), "Match dismissed.")}>Not my item</Button>
          <Button onClick={() => { if (confirm("Confirm you have recovered this item? This closes both reports and cannot be undone.")) act(() => api("/returns", { method: "POST", body: { lostReportId: m.lostReport.reportId, foundReportId: m.foundReport.reportId } }), "Recovery confirmed. The finder earned a verified-return point."); }}>I recovered this item</Button></div>
      </Card>))}</div>}
  </Shell>;
}
