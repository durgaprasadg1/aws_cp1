"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { useToast } from "@/components/ToastProvider";
import ReportForm from "@/components/ReportForm";
import { Badge, Button, Card, ErrorNote } from "./ui";

export default function ReportCard({ r, children, showOwnerActions = true }: {
  r: any;
  children?: React.ReactNode;
  showOwnerActions?: boolean;
}) {
  const toast = useToast();
  const [report, setReport] = useState(r);
  const [editing, setEditing] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [deleted, setDeleted] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    setReport(r);
    setDeleted(false);
  }, [r]);

  async function deleteReport() {
    setBusy(true);
    setError("");
    try {
      const result = await api<{ imageCleanupPending?: boolean }>(`/reports/${report.reportId}`, { method: "DELETE" });
      setDeleted(true);
      setConfirmDelete(false);
      toast("Report removed from active listings.", "success");
      if (result.imageCleanupPending) toast("The report was removed, but its private image is awaiting cleanup.", "warning");
    } catch (reason) {
      const message = reason instanceof Error ? reason.message : "Unable to delete this report.";
      setError(message);
      toast(message, "error");
    } finally {
      setBusy(false);
    }
  }

  if (deleted) return null;
  if (editing) return <ReportForm
    type={report.type}
    report={report}
    onCancel={() => setEditing(false)}
    onSuccess={updated => { if (updated) setReport(updated); setEditing(false); }}
  />;

  return <>
    <Card>
      {report.imageUrl && /* eslint-disable-next-line @next/next/no-img-element */ <img src={report.imageUrl} alt={report.itemName} className="mb-3 h-40 w-full rounded-lg object-cover" />}
      <div className="mb-2 flex flex-wrap gap-2"><Badge tone={report.type === "LOST" ? "lav" : "olive"}>{report.type}</Badge><Badge>{report.category}</Badge><Badge tone={report.status === "ACTIVE" ? "olive" : "ink"}>{report.status}</Badge></div>
      <Link href={`/items/${report.reportId}`} className="text-xl font-bold underline">{report.itemName}</Link>
      <p className="mt-1 line-clamp-3">{report.description}</p>
      <p className="mt-1 text-sm">📍 {report.location} · {report.lostFoundDate}</p>
      {showOwnerActions && report.isMine && report.status !== "DELETED" && <div className="mt-4 flex gap-2 border-t border-[#E3E5DC] pt-3">
        {report.status === "ACTIVE" && <Button variant="ghost" disabled={busy} onClick={() => setEditing(true)}>Edit</Button>}
        <Button variant="danger" disabled={busy} onClick={() => { setError(""); setConfirmDelete(true); }}>Delete</Button>
      </div>}
      {children}
    </Card>
    {confirmDelete && <div role="dialog" aria-modal="true" aria-labelledby={`delete-${report.reportId}`} className="fixed inset-0 z-[120] flex items-center justify-center bg-slate-950/45 p-4" onClick={() => !busy && setConfirmDelete(false)}>
      <div className="w-full max-w-md rounded-2xl bg-white p-6 shadow-2xl" onClick={event => event.stopPropagation()}>
        <h2 id={`delete-${report.reportId}`} className="text-2xl font-semibold">Remove this report?</h2>
        <p className="mt-2 text-sm leading-6 text-[#737B70]">“{report.itemName}” will be removed from active listings and matching. Its history record is retained.</p>
        <ErrorNote msg={error} />
        <div className="mt-5 flex justify-end gap-2">
          <Button type="button" variant="ghost" disabled={busy} onClick={() => setConfirmDelete(false)}>Cancel</Button>
          <Button type="button" variant="danger" disabled={busy} onClick={() => void deleteReport()}>{busy ? "Deleting…" : "Delete report"}</Button>
        </div>
      </div>
    </div>}
  </>;
}
