"use client";
import { useEffect, useState } from "react";
import Shell from "@/components/Shell";
import { Button, Card, Empty, Field, Input, Skeleton, fmt } from "@/components/ui";
import { api } from "@/lib/api";
import { useFetch } from "@/lib/useFetch";

export default function Messages() {
  const [cid, setCid] = useState("");
  useEffect(() => setCid(new URLSearchParams(window.location.search).get("c") || ""), []);
  const list = useFetch<any[]>("/contacts"); const thread = useFetch<any>(cid ? `/contacts/${cid}/messages` : null);
  const [text, setText] = useState(""); const [err, setErr] = useState("");
  async function send() { setErr(""); try { await api(`/contacts/${cid}/messages`, { method: "POST", body: { message: text } }); setText(""); thread.reload(); } catch (e: any) { setErr(e.message); } }
  return <Shell title="Messages"><div className="grid gap-4 md:grid-cols-3">
    <div className="space-y-2">{list.loading ? <Skeleton className="h-24" /> : !list.data?.length ? <Empty text="No conversations." /> : list.data.map((c) =>
      <button key={c.contactId} onClick={() => { setCid(c.contactId); history.replaceState(null, "", `?c=${c.contactId}`); }} className={`w-full rounded-xl border border-olive bg-white p-3 text-left ${cid === c.contactId ? "ring-2 ring-lav" : ""}`}><b>{c.otherParty}</b><br /><span className="text-sm">{c.lostReport.itemName} ↔ {c.foundReport.itemName}</span></button>)}</div>
    <div className="md:col-span-2">{!cid ? <Empty text="Select a conversation." /> : thread.loading ? <Skeleton className="h-60" /> : <Card>
      <div className="mb-4 max-h-[50vh] space-y-2 overflow-y-auto">{thread.data?.messages.map((m: any, i: number) => <div key={i} className={`max-w-[80%] rounded-xl p-3 ${m.mine ? "ml-auto bg-lav/50" : "bg-mist"}`}>{m.text}<div className="text-xs">{fmt(m.createdAt)}</div></div>)}</div>
      {err && <p>{err}</p>}<div className="flex items-end gap-2"><Field label="Message" className="mb-0 flex-1"><Input value={text} maxLength={1000} onChange={(e) => setText(e.target.value)} placeholder="Write a message (no phone/email sharing needed)" /></Field><Button disabled={!text} onClick={send}>Send</Button></div></Card>}</div></div></Shell>;
}
