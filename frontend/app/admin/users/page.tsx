"use client";
import { useState } from "react";
import Shell from "@/components/Shell";
import { Badge, Button, DataTable, ErrorNote, Input, Select, TableSkeleton, fmt } from "@/components/ui";
import { api } from "@/lib/api";
import { useFetch } from "@/lib/useFetch";

export default function Users() {
  const { data, loading, reload } = useFetch<any[]>("/admin/users"); const [err, setErr] = useState("");
  async function act(u: any, action: string) {
    const reason = prompt(`Reason for "${action}" (required, saved in the immutable audit log):`); if (!reason) return;
    const body: any = { reason }; if (action === "restrict") body.hours = Number(prompt("Restrict for how many hours?", "24") || 24);
    if (action === "role") { body.role = prompt("New role: STUDENT, FACULTY or ADMIN", u.role); if (!body.role) return; }
    setErr(""); try { await api(`/admin/users/${u.userId}/${action}`, { method: "POST", body }); reload(); } catch (e: any) { setErr(e.message); }
  }
  return <Shell title="User management" admin><ErrorNote msg={err} />{loading ? <TableSkeleton /> : <DataTable rows={data || []} cols={[
    { key: "displayName", label: "Name" }, { key: "email", label: "Email" }, { key: "role", label: "Role" },
    { key: "status", label: "Status", render: (u) => <><Badge tone={u.status === "BLOCKED" ? "ink" : "olive"}>{u.status}</Badge>{u.restrictedUntil > new Date().toISOString() && <Badge tone="lav">restricted</Badge>}</> },
    { key: "reports", label: "Reports" }, { key: "verifiedReturns", label: "Returns" }, { key: "createdAt", label: "Joined", render: (u) => fmt(u.createdAt) },
    { key: "a", label: "Actions", render: (u) => <div className="flex flex-wrap gap-1">{["warn", "restrict", "unrestrict", u.status === "BLOCKED" ? "unblock" : "block", "role"].map((a) => <Button key={a} variant={a === "block" ? "danger" : "ghost"} className="px-2 py-0.5 text-sm" onClick={() => act(u, a)}>{a}</Button>)}</div> }]} />}</Shell>;
}
