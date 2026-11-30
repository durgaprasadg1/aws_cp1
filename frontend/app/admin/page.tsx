"use client";
import Shell from "@/components/Shell";
import { Bars, Card, DataTable, Skeleton } from "@/components/ui";
import { useFetch } from "@/lib/useFetch";

export default function Admin() {
  const { data: d, loading } = useFetch<any>("/admin/overview");
  return <Shell title="Admin overview" admin>{loading || !d ? <Skeleton className="h-60" /> : <div className="space-y-6">
    <div className="grid gap-4 sm:grid-cols-4">{Object.entries(d.totals).map(([k, v]) => <Card key={k}><div className="text-sm uppercase">{k}</div><div className="text-2xl font-bold">{String(v)}</div></Card>)}</div>
    <div className="grid gap-4 lg:grid-cols-2"><Card><h2 className="mb-3 text-xl font-bold">By category</h2><Bars data={d.byCategory} /></Card><Card><h2 className="mb-3 text-xl font-bold">Reports per month</h2><Bars data={d.byMonth} /></Card>
      <Card><h2 className="mb-3 text-xl font-bold">By status</h2><Bars data={d.byStatus} /></Card><Card><h2 className="mb-3 text-xl font-bold">Returns per month</h2><Bars data={d.returnsByMonth} /></Card></div>
    <h2 className="text-xl font-bold">Top contributors</h2><DataTable rows={d.topContributors} cols={[{ key: "name", label: "User" }, { key: "reports", label: "Reports" }]} /></div>}</Shell>;
}
