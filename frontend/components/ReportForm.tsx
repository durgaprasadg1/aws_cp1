"use client";
import { useState } from "react";
import { api } from "@/lib/api";
import { Button, Calm, ErrorNote, Field, Input, Select, Textarea } from "./ui";

export const CATEGORIES = ["Electronics", "Study materials", "Personal accessories", "Clothing", "Kitchen/household items", "Other"];

export default function ReportForm({ type }: { type: "LOST" | "FOUND" }) {
  const [f, setF] = useState<any>({ category: CATEGORIES[0], lostFoundDate: new Date().toISOString().slice(0, 10) });
  const [file, setFile] = useState<File | null>(null);
  const [busy, setBusy] = useState(false); const [err, setErr] = useState(""); const [done, setDone] = useState("");
  const set = (k: string) => (e: any) => setF({ ...f, [k]: e.target.value });

  async function submit(e: React.FormEvent) {
    e.preventDefault(); setBusy(true); setErr(""); setDone("");
    try {
      let imageKey: string | undefined;
      if (file) {
        const up = await api("/uploads", { method: "POST", body: { contentType: file.type } });
        const fd = new FormData();
        Object.entries(up.upload.fields).forEach(([k, v]) => fd.append(k, v as string));
        fd.append("file", file);
        const r = await fetch(up.upload.url, { method: "POST", body: fd });
        if (!r.ok) throw new Error("Image upload failed (max 5 MB, JPEG/PNG/WebP)");
        imageKey = up.imageKey;
      }
      const res = await api("/reports", { method: "POST", body: { ...f, type, imageKey } });
      setDone(res.message); setF({ category: CATEGORIES[0], lostFoundDate: f.lostFoundDate }); setFile(null);
    } catch (e: any) { setErr(e.message); } finally { setBusy(false); }
  }
  const word = type === "LOST" ? "lost" : "found";
  return (
    <form onSubmit={submit} className="max-w-2xl">
      <ErrorNote msg={err} />
      {done && <p className="mb-4 rounded-lg bg-olive/40 p-3 text-lg">✅ {done}. {type === "LOST" ? "We are checking for possible matches in the background." : "Owners of matching lost items will be notified."}</p>}
      <Field label="Item name *"><Input required maxLength={80} value={f.itemName || ""} onChange={set("itemName")} /></Field>
      <Field label="Category *"><Select value={f.category} onChange={set("category")}>{CATEGORIES.map((c) => <option key={c}>{c}</option>)}</Select></Field>
      <Field label="Description *"><Textarea required maxLength={1000} value={f.description || ""} onChange={set("description")} /></Field>
      <Field label={`Date ${word} *`}><Input required type="date" max={new Date().toISOString().slice(0, 10)} value={f.lostFoundDate} onChange={set("lostFoundDate")} /></Field>
      <Field label={`Location ${word} *`}><Input required maxLength={120} value={f.location || ""} onChange={set("location")} /></Field>
      <div className="grid gap-x-4 sm:grid-cols-2">
        <Field label="Colour"><Input maxLength={40} value={f.colour || ""} onChange={set("colour")} /></Field>
        <Field label="Brand"><Input maxLength={60} value={f.brand || ""} onChange={set("brand")} /></Field>
        <Field label="Model"><Input maxLength={60} value={f.model || ""} onChange={set("model")} /></Field>
        <Field label="Distinctive marks"><Input maxLength={300} value={f.distinctiveMarks || ""} onChange={set("distinctiveMarks")} /></Field>
      </div>
      <Field label="Photograph (optional)"><Input type="file" accept="image/jpeg,image/png,image/webp" onChange={(e) => setFile(e.target.files?.[0] || null)} /></Field>
      <Button disabled={busy}>{busy ? <Calm text="Submitting…" /> : `Submit ${word} report`}</Button>
    </form>
  );
}
