"use client";

import { useParams, useRouter } from "next/navigation";
import { useState } from "react";
import Shell from "@/components/Shell";
import ReportCard from "@/components/ReportCard";
import ReportForm from "@/components/ReportForm";
import { useToast } from "@/components/ToastProvider";
import { Button, Card, ErrorNote, Skeleton, Textarea } from "@/components/ui";
import { api } from "@/lib/api";
import { useFetch } from "@/lib/useFetch";

type OppReport = { reportId: string; itemName: string; type: "LOST" | "FOUND" };

export default function Item() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const toast = useToast();
  const { data: report, loading, error, reload } = useFetch<any>(`/reports/${id}`);
  const mine = useFetch<OppReport[]>("/me/reports?status=ACTIVE");
  const [pick, setPick] = useState("");
  const [message, setMessage] = useState("");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const [editing, setEditing] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const oppositeReports = report ? (mine.data || []).filter(item => item.type !== report.type) : [];

  async function contact() {
    if (!report || !pick || !message.trim()) return;
    setErr("");
    setBusy(true);
    try {
      const body = report.type === "FOUND"
        ? { lostReportId: pick, foundReportId: report.reportId, message: message.trim() }
        : { lostReportId: report.reportId, foundReportId: pick, message: message.trim() };
      await api("/contacts", { method: "POST", body });
      toast("Private contact request sent.", "success");
      setMessage("");
    } catch (reason) {
      const text = reason instanceof Error ? reason.message : "Could not send the contact request.";
      setErr(text);
      toast(text, "error");
    } finally {
      setBusy(false);
    }
  }

  async function deleteReport() {
    if (!report) return;
    setBusy(true);
    setErr("");
    try {
      const result = await api<{ imageCleanupPending?: boolean }>(`/reports/${report.reportId}`, { method: "DELETE" });
      toast("Report deleted successfully.", "success");
      if (result.imageCleanupPending) toast("The report was deleted, but its private image is awaiting cleanup.", "warning");
      setConfirmDelete(false);
      router.push("/history");
    } catch (reason) {
      const text = reason instanceof Error ? reason.message : "Unable to delete this report.";
      setErr(text);
      toast(text, "error");
    } finally {
      setBusy(false);
    }
  }

  return <Shell title="Item details">
    {loading ? <Skeleton className="h-60" /> : error ? <Card><ErrorNote msg={error} /></Card> : report && <div className="max-w-3xl space-y-5">
      {editing && report.isMine && report.status === "ACTIVE"
        ? <ReportForm type={report.type} report={report} onCancel={() => setEditing(false)} onSuccess={() => { setEditing(false); reload(); }} />
        : <>
          {report.isMine && report.status !== "DELETED" && <div className="flex flex-wrap justify-end gap-2">
            {report.status === "ACTIVE" && <Button variant="ghost" onClick={() => setEditing(true)}>Edit report</Button>}
            <Button variant="danger" onClick={() => setConfirmDelete(true)}>Delete report</Button>
          </div>}
          <ReportCard r={report} showOwnerActions={false} />
          <Card className="space-y-2 text-sm text-[#526056]">
            <p><b>Colour:</b> {report.colour || "—"} · <b>Brand:</b> {report.brand || "—"} · <b>Model:</b> {report.model || "—"}</p>
            <p><b>Distinctive marks:</b> {report.distinctiveMarks || "—"}</p>
            <p><b>Expires:</b> {new Date(report.expiresAt).toLocaleDateString()}</p>
          </Card>
          {!report.isMine && report.status === "ACTIVE" && <Card>
            <h2 className="mb-2 text-xl font-semibold">Send a private contact request</h2>
            <ErrorNote msg={err} />
            {oppositeReports.length ? <>
              <label className="mb-3 block text-sm font-semibold">Your related {report.type === "LOST" ? "found" : "lost"} report
                <select className="mt-1 w-full rounded-xl border border-[#DADDD3] bg-white px-3 py-2.5 text-sm" value={pick} onChange={event => setPick(event.target.value)}>
                  <option value="">Select a report…</option>
                  {oppositeReports.map(item => <option key={item.reportId} value={item.reportId}>{item.itemName}</option>)}
                </select>
              </label>
              <Textarea maxLength={1000} placeholder="Describe how you can prove ownership or where you found the item…" value={message} onChange={event => setMessage(event.target.value)} />
              <Button className="mt-3" disabled={!pick || !message.trim() || busy} onClick={() => void contact()}>{busy ? "Sending…" : "Send request"}</Button>
            </> : <p className="text-sm text-[#737B70]">You need an active {report.type === "LOST" ? "found" : "lost"} report of your own to contact the reporter. Email addresses and phone numbers are never shared.</p>}
            {err && <p className="mt-3 text-xs text-[#737B70]">Your message is shared only with the report owner.</p>}
          </Card>}
          {report.isMine && <p className="text-xs text-[#737B70]">Your report is visible to the campus community while active. Your email and phone number are never displayed.</p>}
        </>}
    </div>}
    {confirmDelete && report && <div role="dialog" aria-modal="true" aria-labelledby="delete-report-title" className="fixed inset-0 z-[120] flex items-center justify-center bg-slate-950/45 p-4" onClick={() => !busy && setConfirmDelete(false)}>
      <div className="w-full max-w-md rounded-2xl bg-white p-6 shadow-2xl" onClick={event => event.stopPropagation()}>
        <h2 id="delete-report-title" className="text-2xl font-semibold">Delete this report?</h2>
        <p className="mt-2 text-sm leading-6 text-[#737B70]">“{report.itemName}” will be removed from Browse and matching. This cannot be undone.</p>
        <ErrorNote msg={err} />
        <div className="mt-5 flex justify-end gap-2">
          <Button type="button" variant="ghost" disabled={busy} onClick={() => setConfirmDelete(false)}>Cancel</Button>
          <Button type="button" variant="danger" disabled={busy} onClick={() => void deleteReport()}>{busy ? "Deleting…" : "Delete report"}</Button>
        </div>
      </div>
    </div>}
  </Shell>;
}
