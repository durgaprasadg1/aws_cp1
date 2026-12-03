"use client";
import Link from "next/link";
import Shell from "@/components/Shell";
import ReportCard from "@/components/ReportCard";
import { Badge, Card, Empty, SkeletonCards } from "@/components/ui";
import { useFetch } from "@/lib/useFetch";

export default function Dashboard() {
  const m = useFetch<any[]>("/matches"); const n = useFetch<any[]>("/notifications"); const mine = useFetch<any[]>("/me/reports?status=ACTIVE");
  return <Shell title="Dashboard">
    <div className="mb-6 flex flex-wrap gap-3"><Link href="/report/lost" className="rounded-lg bg-lav px-4 py-2 font-semibold">Report a lost item</Link><Link href="/report/found" className="rounded-lg bg-olive px-4 py-2 font-semibold">Report a found item</Link></div>
    <h2 className="mb-3 text-xl font-bold">Possible matches for your lost items</h2>
    {m.loading ? <SkeletonCards n={2} /> : !m.data?.length ? <Empty text="No possible matches yet. We check automatically after each report." /> :
      <div className="grid gap-4 lg:grid-cols-2">{m.data.slice(0, 4).map((x) => <ReportCard key={x.foundReport.reportId} r={x.foundReport}><p className="mt-2"><Badge tone="lav">Possible Match · {Math.round(x.score * 100)}%</Badge> for “{x.lostReport.itemName}”</p></ReportCard>)}</div>}
    <h2 className="mb-3 mt-8 text-xl font-bold">Your active reports</h2>
    {mine.loading ? <SkeletonCards n={3} /> : !mine.data?.length ? <Empty text="You have no active reports." /> : <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">{mine.data.map((r) => <ReportCard key={r.reportId} r={r} />)}</div>}
    <h2 className="mb-3 mt-8 text-xl font-bold">Notifications</h2>
    {n.loading ? <Card><div className="skeleton h-6" /></Card> : !n.data?.length ? <Empty text="No notifications." /> : <div className="space-y-2">{n.data.slice(0, 8).map((x, i) => <Card key={i}><b>{x.title}</b> — {x.body}</Card>)}</div>}
  </Shell>;
}
