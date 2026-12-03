"use client";
import Link from "next/link";
import Shell from "@/components/Shell";
import { Badge, Card, Empty, SkeletonCards, fmt } from "@/components/ui";
import { useFetch } from "@/lib/useFetch";

export default function Contacts() {
  const { data, loading } = useFetch<any[]>("/contacts");
  return <Shell title="Contact requests">{loading ? <SkeletonCards n={2} /> : !data?.length ? <Empty text="No contact requests yet." /> :
    <div className="grid gap-4 md:grid-cols-2">{data.map((c) => <Card key={c.contactId}><Badge>{c.status}</Badge>
      <p className="mt-2 text-lg font-bold">With {c.otherParty}</p><p>Lost: {c.lostReport.itemName} · Found: {c.foundReport.itemName}</p><p className="text-sm">{fmt(c.createdAt)}</p>
      <Link className="mt-2 inline-block underline" href={`/messages?c=${c.contactId}`}>Open private messages →</Link></Card>)}</div>}</Shell>;
}
