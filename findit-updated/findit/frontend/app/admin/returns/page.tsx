"use client";
import Shell from "@/components/Shell";
import { Card, DataTable, TableSkeleton } from "@/components/ui";
import { useFetch } from "@/lib/useFetch";

export default function Returns() {
  const { data: d, loading } = useFetch<any>("/admin/returns");
  return <Shell title="Return analytics" admin>{loading || !d ? <TableSkeleton /> : <div className="space-y-6">
    <Card>Total verified returns: <b>{d.total}</b> · Repeated returner→owner pairs: <b>{d.repeatedPairs}</b></Card>
    <h2 className="text-xl font-bold">Returns by returner</h2><DataTable rows={d.byReturner} cols={[{ key: "name", label: "Returner" }, { key: "returns", label: "Returns" }]} />
    <h2 className="text-xl font-bold">Who returned to whom</h2><DataTable rows={d.pairs} cols={[{ key: "returner", label: "Returned by" }, { key: "owner", label: "To owner" }, { key: "count", label: "Times" }]} /></div>}</Shell>;
}
