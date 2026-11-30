"use client";
import { useState } from "react";
import Shell from "@/components/Shell";
import { Button, Card, DataTable, TableSkeleton } from "@/components/ui";
import { useFetch } from "@/lib/useFetch";

export default function Leaderboard() {
  const [p, setP] = useState<"all" | "monthly">("all"); const { data, loading } = useFetch<any>(`/leaderboard?period=${p}`);
  return <Shell title="Leaderboard">
    <p className="mb-4 max-w-2xl text-lg">Points are awarded <b>only</b> for verified returns confirmed by the owner. Reports, matches and claims earn nothing.</p>
    <div className="mb-4 flex gap-2"><Button variant={p === "all" ? "primary" : "ghost"} onClick={() => setP("all")}>All-time</Button><Button variant={p === "monthly" ? "primary" : "ghost"} onClick={() => setP("monthly")}>This month</Button></div>
    {data?.me && <Card className="mb-4">Your rank: <b>#{data.me.rank}</b> · {data.me.verifiedReturns} verified returns</Card>}
    {loading ? <TableSkeleton /> : <DataTable rows={data?.entries || []} cols={[{ key: "rank", label: "Rank" }, { key: "displayName", label: "Name", render: (r) => <span className={r.isMe ? "font-bold" : ""}>{r.displayName}{r.isMe ? " (you)" : ""}</span> }, { key: "verifiedReturns", label: "Verified returns" }]} />}
  </Shell>;
}
