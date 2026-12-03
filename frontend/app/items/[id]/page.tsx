"use client";
import { useParams } from "next/navigation";
import { useState } from "react";
import Shell from "@/components/Shell";
import ReportCard from "@/components/ReportCard";
import { Badge, Button, Card, ErrorNote, Field, Select, Skeleton, Textarea } from "@/components/ui";
import { api } from "@/lib/api";
import { useFetch } from "@/lib/useFetch";

type OppReport = { reportId: string; itemName: string; type: "LOST" | "FOUND" };

export default function Item() {
  const { id } = useParams<{ id: string }>();
  const { data: r, loading, error } = useFetch<any>(`/reports/${id}`);
  const mine = useFetch<OppReport[]>("/me/reports?status=ACTIVE");
  const [pick, setPick] = useState(""); const [msg, setMsg] = useState(""); const [err, setErr] = useState(""); const [ok, setOk] = useState("");
  const opp: OppReport[] = r ? (mine.data || []).filter((m) => m.type !== r.type) : [];
  async function contact() {
    setErr(""); setOk("");
    try {
      const body = r.type === "FOUND" ? { lostReportId: pick, foundReportId: r.reportId, message: msg } : { lostReportId: r.reportId, foundReportId: pick, message: msg };
      await api("/contacts", { method: "POST", body }); setOk("Private contact request sent. No contact details were shared.");
    } catch (e: any) { setErr(e.message); }
  }
  return <Shell title="Item details">{loading ? <Skeleton className="h-60" /> : error ? <p>{error}</p> : <div className="max-w-2xl space-y-4">
    <ReportCard r={r} />
    <Card><p>Colour: {r.colour || "—"} · Brand: {r.brand || "—"} · Model: {r.model || "—"}</p><p>Distinctive marks: {r.distinctiveMarks || "—"}</p><p>Expires: {new Date(r.expiresAt).toLocaleDateString()}</p></Card>
    {!r.isMine && r.status === "ACTIVE" && <Card><h2 className="mb-2 text-xl font-bold">Send a private contact request</h2><ErrorNote msg={err} />{ok && <p className="mb-2"><Badge>{ok}</Badge></p>}
      {opp.length ? <><Field label={`Related ${r.type === "LOST" ? "found" : "lost"} report`}><Select value={pick} onChange={(e) => setPick(e.target.value)}><option value="">Select your related {r.type === "LOST" ? "FOUND" : "LOST"} report…</option>{opp.map((m) => <option key={m.reportId} value={m.reportId}>{m.itemName}</option>)}</Select></Field>
        <Field label="Message"><Textarea maxLength={1000} placeholder="Describe how you can prove it is yours / where you found it…" value={msg} onChange={(e) => setMsg(e.target.value)} /></Field><Button className="mt-3" disabled={!pick || !msg} onClick={contact}>Send request</Button></> :
        <p>You need an active {r.type === "LOST" ? "FOUND" : "LOST"} report of your own to contact the reporter. Emails and phone numbers are never shared.</p>}</Card>}
  </div>}</Shell>;
}
