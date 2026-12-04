"use client";
import { useState } from "react";
import Shell from "@/components/Shell";
import { useToast } from "@/components/ToastProvider";
import { Badge, Button, Calm, DataTable, ErrorNote, TableSkeleton, Textarea, fmt } from "@/components/ui";
import { api } from "@/lib/api";
import { useFetch } from "@/lib/useFetch";

export default function Fraud() {
  const { data, loading, reload } = useFetch<any[]>("/admin/fraud");
  const toast = useToast();
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [reviewTarget, setReviewTarget] = useState<{ flag: any; status: string } | null>(null);
  const [reason, setReason] = useState("");

  async function run() {
    setBusy(true);
    setErr("");
    try {
      await api("/admin/fraud/run", { method: "POST" });
      toast("Fraud review scan completed.", "success");
      reload();
    } catch (e: any) {
      const message = e.message || "Unable to run the fraud scan.";
      setErr(message);
      toast(message, "error");
    } finally {
      setBusy(false);
    }
  }

  async function review() {
    if (!reviewTarget || !reason.trim()) {
      toast("A review note is required.", "warning");
      return;
    }
    setBusy(true);
    setErr("");
    try {
      await api(`/admin/fraud/${reviewTarget.flag.flagId}/review`, { method: "POST", body: { status: reviewTarget.status, reason: reason.trim() } });
      toast(`Flag marked ${reviewTarget.status.toLowerCase()}.`, "success");
      setReviewTarget(null);
      reload();
    } catch (e: any) {
      const message = e.message || "Unable to update this fraud flag.";
      setErr(message);
      toast(message, "error");
    } finally {
      setBusy(false);
    }
  }

  return <Shell title="Fraud monitoring" admin>
    <p className="mb-4 max-w-2xl text-lg">Flags are signals for human review only. Nothing here accuses or restricts a user automatically.</p>
    <ErrorNote msg={err} />
    <Button className="mb-4" disabled={busy} onClick={() => void run()}>{busy ? <Calm text="Scanning…" /> : "Run scan now"}</Button>
    {loading ? <TableSkeleton /> : <DataTable rows={data || []} cols={[
      { key: "rule", label: "Rule" }, { key: "detail", label: "Detail" }, { key: "subject", label: "Subject" },
      { key: "status", label: "Status", render: (flag) => <Badge>{flag.status}</Badge> },
      { key: "createdAt", label: "Raised", render: (flag) => fmt(flag.createdAt) },
      { key: "a", label: "Review", render: (flag) => flag.status === "OPEN" ? <div className="flex gap-1">
        <Button variant="ghost" className="px-2 py-0.5 text-sm" disabled={busy} onClick={() => { setReviewTarget({ flag, status: "REVIEWED" }); setReason(""); }}>Reviewed</Button>
        <Button variant="ghost" className="px-2 py-0.5 text-sm" disabled={busy} onClick={() => { setReviewTarget({ flag, status: "DISMISSED" }); setReason(""); }}>Dismiss</Button>
      </div> : flag.reviewNote },
    ]} />}
    {reviewTarget && <div role="dialog" aria-modal="true" aria-labelledby="review-fraud-title" className="fixed inset-0 z-[120] flex items-center justify-center bg-slate-950/45 p-4" onClick={() => !busy && setReviewTarget(null)}>
      <form className="w-full max-w-lg rounded-2xl bg-white p-6 shadow-2xl" onSubmit={event => { event.preventDefault(); void review(); }} onClick={event => event.stopPropagation()}>
        <h2 id="review-fraud-title" className="text-2xl font-semibold">Review flag</h2>
        <p className="mt-1 text-sm text-[#737B70]">Your note is retained in the audit history.</p>
        <Textarea required maxLength={1000} value={reason} onChange={event => setReason(event.target.value)} placeholder="Enter your review note…" className="mt-4" />
        <ErrorNote msg={err} />
        <div className="mt-5 flex justify-end gap-2">
          <Button type="button" variant="ghost" disabled={busy} onClick={() => setReviewTarget(null)}>Cancel</Button>
          <Button type="submit" disabled={busy || !reason.trim()}>{busy ? "Saving…" : `Mark ${reviewTarget.status.toLowerCase()}`}</Button>
        </div>
      </form>
    </div>}
  </Shell>;
}
