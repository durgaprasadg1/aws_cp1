"use client";
import { useState } from "react";
import Shell from "@/components/Shell";
import { useToast } from "@/components/ToastProvider";
import { Badge, Button, DataTable, ErrorNote, Select, TableSkeleton, Textarea, fmt } from "@/components/ui";
import { api } from "@/lib/api";
import { useFetch } from "@/lib/useFetch";

type UserAction = { user: any; action: string };
const roles = ["STUDENT", "FACULTY", "ADMIN"];

export default function Users() {
  const { data, loading, reload } = useFetch<any[]>("/admin/users");
  const toast = useToast();
  const [err, setErr] = useState("");
  const [selected, setSelected] = useState<UserAction | null>(null);
  const [reason, setReason] = useState("");
  const [hours, setHours] = useState("24");
  const [role, setRole] = useState("STUDENT");
  const [busy, setBusy] = useState(false);

  function beginAction(user: any, action: string) {
    setSelected({ user, action });
    setReason("");
    setHours("24");
    setRole(user.role);
    setErr("");
  }

  async function submitAction() {
    if (!selected || !reason.trim()) {
      toast("A reason is required and will be included in the audit log.", "warning");
      return;
    }
    const body: { reason: string; hours?: number; role?: string } = { reason: reason.trim() };
    if (selected.action === "restrict") body.hours = Number(hours);
    if (selected.action === "role") body.role = role;
    setBusy(true);
    setErr("");
    try {
      await api(`/admin/users/${selected.user.userId}/${selected.action}`, { method: "POST", body });
      toast(`User action "${selected.action}" completed.`, "success");
      setSelected(null);
      reload();
    } catch (e: any) {
      const message = e.message || "Unable to update this user.";
      setErr(message);
      toast(message, "error");
    } finally {
      setBusy(false);
    }
  }

  return <Shell title="User management" admin>
    <ErrorNote msg={err} />
    {loading ? <TableSkeleton /> : <DataTable rows={data || []} cols={[
      { key: "displayName", label: "Name" }, { key: "email", label: "Email" }, { key: "role", label: "Role" },
      { key: "status", label: "Status", render: (u) => <><Badge tone={u.status === "BLOCKED" ? "ink" : "olive"}>{u.status}</Badge>{u.restrictedUntil > new Date().toISOString() && <Badge tone="lav">restricted</Badge>}</> },
      { key: "reports", label: "Reports" }, { key: "verifiedReturns", label: "Returns" }, { key: "createdAt", label: "Joined", render: (u) => fmt(u.createdAt) },
      { key: "a", label: "Actions", render: (u) => <div className="flex flex-wrap gap-1">{["warn", "restrict", "unrestrict", u.status === "BLOCKED" ? "unblock" : "block", "role"].map((action) => <Button key={action} variant={action === "block" ? "danger" : "ghost"} className="px-2 py-0.5 text-sm" disabled={busy} onClick={() => beginAction(u, action)}>{action}</Button>)}</div> },
    ]} />}
    {selected && <div role="dialog" aria-modal="true" aria-labelledby="admin-user-action-title" className="fixed inset-0 z-[120] flex items-center justify-center bg-slate-950/45 p-4" onClick={() => !busy && setSelected(null)}>
      <form className="w-full max-w-lg rounded-2xl bg-white p-6 shadow-2xl" onSubmit={event => { event.preventDefault(); void submitAction(); }} onClick={event => event.stopPropagation()}>
        <h2 id="admin-user-action-title" className="text-2xl font-semibold capitalize">{selected.action} user</h2>
        <p className="mt-1 text-sm text-[#737B70]">{selected.user.email} · This action is recorded in the audit log.</p>
        {selected.action === "restrict" && <label className="mt-4 block text-sm font-medium">Duration in hours
          <input required type="number" min={1} max={720} value={hours} onChange={event => setHours(event.target.value)} className="mt-1 w-full rounded-xl border border-[#DADDD3] px-3 py-2.5" />
        </label>}
        {selected.action === "role" && <label className="mt-4 block text-sm font-medium">New role
          <Select value={role} onChange={event => setRole(event.target.value)}>{roles.map(value => <option key={value}>{value}</option>)}</Select>
        </label>}
        <label className="mt-4 block text-sm font-medium">Reason *
          <Textarea required maxLength={1000} value={reason} onChange={event => setReason(event.target.value)} placeholder="Enter a clear reason for this action…" />
        </label>
        <ErrorNote msg={err} />
        <div className="mt-5 flex justify-end gap-2">
          <Button type="button" variant="ghost" disabled={busy} onClick={() => setSelected(null)}>Cancel</Button>
          <Button type="submit" variant={selected.action === "block" ? "danger" : "primary"} disabled={busy || !reason.trim()}>{busy ? "Saving…" : `Confirm ${selected.action}`}</Button>
        </div>
      </form>
    </div>}
  </Shell>;
}
