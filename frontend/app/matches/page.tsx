"use client";
import { useState } from "react";
import ReportCard from "@/components/ReportCard";
import Shell from "@/components/Shell";
import { useToast } from "@/components/ToastProvider";
import { Badge, Button, Card, Empty, ErrorNote, SkeletonCards } from "@/components/ui";
import { api } from "@/lib/api";
import { useFetch } from "@/lib/useFetch";

export default function Matches() {
  const { data, loading, reload } = useFetch<any[]>("/matches");
  const toast = useToast();
  const [err, setErr] = useState(""); const [confirmMatch, setConfirmMatch] = useState<any>(null); const [busy, setBusy] = useState(false);
  const act = async (fn: () => Promise<any>, ok: string) => { setErr(""); setBusy(true); try { await fn(); toast(ok, "success"); reload(); } catch (e: any) { const message = e.message || "Unable to update this match."; setErr(message); toast(message, "error"); } finally { setBusy(false); } };
  return <Shell title="Possible matches">
    <p className="mb-4 max-w-2xl text-lg">These are automated <b>possible</b> matches. Nothing is confirmed until you verify the item in person. Only you can confirm recovery of your lost item.</p>
    <ErrorNote msg={err} />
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
          <Button variant="ghost" disabled={busy} onClick={() => act(() => api(`/matches/${m.lostReport.reportId}/${m.foundReport.reportId}/dismiss`, { method: "POST" }), "Match dismissed.")}>Not my item</Button>
          <Button disabled={busy} onClick={() => setConfirmMatch(m)}>I recovered this item</Button></div>
      </Card>))}</div>}
    {confirmMatch && <div role="dialog" aria-modal="true" aria-labelledby="confirm-recovery-title" className="fixed inset-0 z-[120] flex items-center justify-center bg-slate-950/45 p-4" onClick={() => !busy && setConfirmMatch(null)}>
      <div className="w-full max-w-md rounded-2xl bg-white p-6 shadow-2xl" onClick={event => event.stopPropagation()}>
        <h2 id="confirm-recovery-title" className="text-2xl font-semibold">Confirm item recovery?</h2>
        <p className="mt-2 text-sm leading-6 text-[#737B70]">This closes both reports and cannot be undone. Confirm only after you have recovered your lost item.</p>
        <div className="mt-5 flex justify-end gap-2">
          <Button variant="ghost" disabled={busy} onClick={() => setConfirmMatch(null)}>Cancel</Button>
          <Button disabled={busy} onClick={() => act(() => api("/returns", { method: "POST", body: { lostReportId: confirmMatch.lostReport.reportId, foundReportId: confirmMatch.foundReport.reportId } }), "Recovery confirmed. The finder earned a verified-return point.")}>{busy ? "Confirming…" : "Confirm recovery"}</Button>
        </div>
      </div>
    </div>}
  </Shell>;
}
