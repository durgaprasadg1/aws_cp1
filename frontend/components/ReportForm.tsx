"use client";

import { useState } from "react";
import { api } from "@/lib/api";
import { useToast } from "@/components/ToastProvider";
import { Button, Calm, ErrorNote, Field, Input, Select, Textarea } from "./ui";

export const CATEGORIES = ["Electronics", "Study materials", "Personal accessories", "Clothing", "Kitchen/household items", "Other"];
const MAX_IMAGE_BYTES = 5 * 1024 * 1024;
const today = new Date().toISOString().slice(0, 10);
type ReportData = { reportId: string; type: "LOST" | "FOUND"; itemName: string; category: string; description: string; lostFoundDate: string; location: string; colour?: string; brand?: string; model?: string; distinctiveMarks?: string; imageUrl?: string; status?: string; isMine?: boolean };

export default function ReportForm({ type, report, onCancel, onSuccess }: {
  type: "LOST" | "FOUND";
  report?: ReportData;
  onCancel?: () => void;
  onSuccess?: (report?: ReportData) => void;
}) {
  const toast = useToast();
  const [f, setF] = useState({
    category: report?.category || CATEGORIES[0],
    lostFoundDate: report?.lostFoundDate || today,
    itemName: report?.itemName || "",
    description: report?.description || "",
    location: report?.location || "",
    colour: report?.colour || "",
    brand: report?.brand || "",
    model: report?.model || "",
    distinctiveMarks: report?.distinctiveMarks || "",
  });
  const [file, setFile] = useState<File | null>(null);
  const [removeImage, setRemoveImage] = useState(false);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const set = (key: keyof typeof f) => (event: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>) =>
    setF(current => ({ ...current, [key]: event.target.value }));
  const word = type === "LOST" ? "lost" : "found";

  function chooseFile(event: React.ChangeEvent<HTMLInputElement>) {
    const selected = event.target.files?.[0] || null;
    if (selected && (selected.size > MAX_IMAGE_BYTES || !["image/jpeg", "image/png", "image/webp"].includes(selected.type))) {
      setErr("Choose a JPEG, PNG or WebP image smaller than 5 MB.");
      toast("Choose a JPEG, PNG or WebP image smaller than 5 MB.", "warning");
      event.target.value = "";
      setFile(null);
      return;
    }
    setErr("");
    setFile(selected);
    if (selected) setRemoveImage(false);
  }

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    if (busy) return;
    setBusy(true);
    setErr("");
    try {
      let imageKey: string | undefined;
      if (file) {
        const upload = await api<{ imageKey: string; upload: { url: string; fields: Record<string, string> } }>("/uploads", {
          method: "POST",
          body: { contentType: file.type },
        });
        const formData = new FormData();
        Object.entries(upload.upload.fields).forEach(([key, value]) => formData.append(key, value));
        formData.append("file", file);
        let response: Response;
        try {
          response = await fetch(upload.upload.url, { method: "POST", mode: "cors", credentials: "omit", body: formData });
        } catch (uploadError) {
          if (uploadError instanceof TypeError) {
            throw new Error("The browser could not reach S3. Check your connection and the bucket CORS settings for this site.");
          }
          throw uploadError;
        }
        if (!response.ok) {
          const responseBody = await response.text().catch(() => "");
          const detail = responseBody.match(/<Message>([^<]+)<\/Message>/)?.[1];
          throw new Error(`S3 rejected the image upload (${response.status})${detail ? `: ${detail}` : ". Check the file type and 5 MB size limit."}`);
        }
        imageKey = upload.imageKey;
      }

      const body = { ...f, type, imageKey, removeImage: removeImage && !file };
      if (report) {
        const result = await api<{ report: ReportData; imageCleanupPending?: boolean }>(`/reports/${report.reportId}`, { method: "PUT", body });
        toast("Report updated successfully.", "success");
        if (result.imageCleanupPending) toast("The report was updated, but an old private image is awaiting cleanup.", "warning");
        onSuccess?.(result.report);
      } else {
        const result = await api<{ message: string }>("/reports", { method: "POST", body });
        toast(type === "LOST" ? "Lost report submitted successfully." : "Found report submitted successfully.", "success");
        setF(current => ({ ...current, itemName: "", description: "", location: "", colour: "", brand: "", model: "", distinctiveMarks: "" }));
        setFile(null);
        if (result.message) onSuccess?.();
      }
    } catch (error) {
      const message = error instanceof Error ? error.message : "Unable to save this report.";
      setErr(message);
      toast(message, "error");
    } finally {
      setBusy(false);
    }
  }

  return <form onSubmit={submit} className="w-full max-w-3xl rounded-2xl border border-[#E3E5DC] bg-white p-5 shadow-sm sm:p-7">
    <div className="mb-6">
      <h2 className="text-xl font-semibold">{report ? "Update report details" : `Tell us about the ${word} item`}</h2>
      <p className="mt-1 text-sm text-[#737B70]">Include clear identifying details so the campus community can help.</p>
    </div>
    <ErrorNote msg={err} />
    <div className="grid gap-x-5 sm:grid-cols-2">
      <Field label="Item name *"><Input autoComplete="off" placeholder="e.g. Black wireless headphones" required maxLength={80} value={f.itemName} onChange={set("itemName")} /></Field>
      <Field label="Category *"><Select value={f.category} onChange={set("category")}>{CATEGORIES.map(category => <option key={category}>{category}</option>)}</Select></Field>
      <Field label={`Date ${word} *`}><Input required type="date" max={today} value={f.lostFoundDate} onChange={set("lostFoundDate")} /></Field>
      <Field label={`Location ${word} *`}><Input placeholder="Building, floor or nearby landmark" required maxLength={120} value={f.location} onChange={set("location")} /></Field>
    </div>
    <Field label="Description *"><Textarea placeholder="Describe identifying features, condition and anything else that helps distinguish it." required maxLength={1000} value={f.description} onChange={set("description")} /></Field>
    <div className="grid gap-x-5 sm:grid-cols-2">
      <Field label="Colour"><Input placeholder="e.g. Matte black" maxLength={40} value={f.colour} onChange={set("colour")} /></Field>
      <Field label="Brand"><Input placeholder="e.g. Sony" maxLength={60} value={f.brand} onChange={set("brand")} /></Field>
      <Field label="Model"><Input placeholder="Model name or number" maxLength={60} value={f.model} onChange={set("model")} /></Field>
      <Field label="Distinctive marks"><Input placeholder="Stickers, scratches or initials" maxLength={300} value={f.distinctiveMarks} onChange={set("distinctiveMarks")} /></Field>
    </div>
    {report?.imageUrl && !removeImage && !file && <div className="mb-4 flex flex-wrap items-center gap-3 rounded-xl border border-[#E3E5DC] p-3">
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img src={report.imageUrl} alt="Current report" className="h-16 w-16 rounded-lg object-cover" />
      <span className="flex-1 text-sm text-[#526056]">Current image</span>
      <button type="button" onClick={() => setRemoveImage(true)} className="text-sm font-semibold text-red-700 hover:underline">Remove image</button>
    </div>}
    {removeImage && <p className="mb-3 text-sm text-amber-800">The current image will be removed when you save.</p>}
    <Field label="Photograph (optional, max 5 MB)"><Input type="file" accept="image/jpeg,image/png,image/webp" onChange={chooseFile} />{file && <span className="mt-1 block text-xs text-[#737B70]">{file.name} · {(file.size / 1024).toFixed(0)} KB</span>}</Field>
    <div className="mt-6 flex flex-wrap items-center gap-3">
      {onCancel && <Button type="button" variant="ghost" disabled={busy} onClick={onCancel}>Cancel</Button>}
      <Button disabled={busy} className="min-w-44">{busy ? <Calm text={file ? "Uploading and saving…" : "Saving…"} /> : report ? "Save changes" : `Submit ${word} report`}</Button>
      {!report && <p className="text-xs text-[#737B70]">Your contact information is never shown publicly.</p>}
    </div>
  </form>;
}
