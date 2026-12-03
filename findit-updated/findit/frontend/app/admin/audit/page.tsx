"use client";
import Shell from "@/components/Shell";
import { DataTable, TableSkeleton, fmt } from "@/components/ui";
import { useFetch } from "@/lib/useFetch";

export default function Audit() {
  const { data, loading } = useFetch<any[]>("/admin/audit");
  return <Shell title="Audit logs (immutable)" admin>{loading ? <TableSkeleton /> : <DataTable rows={data || []} cols={[{ key: "timestamp", label: "Time", render: (r) => fmt(r.timestamp) }, { key: "adminId", label: "Admin ID" }, { key: "targetUserId", label: "Target" }, { key: "action", label: "Action" }, { key: "reason", label: "Reason" }]} />}</Shell>;
}
