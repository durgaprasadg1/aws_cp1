"use client";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";

type SharedFile = { fileId: string; name: string; mimeType: string; size: number; modifiedAt: string };
const sizeText = (size: number) => size < 1024 ? `${size} B` : size < 1048576 ? `${(size / 1024).toFixed(1)} KB` : size < 1073741824 ? `${(size / 1048576).toFixed(1)} MB` : `${(size / 1073741824).toFixed(2)} GB`;

export default function SharedDriveFilePage() {
  const { token } = useParams<{ token: string }>();
  const [file, setFile] = useState<SharedFile | null>(null);
  const [previewUrl, setPreviewUrl] = useState("");
  const [textContent, setTextContent] = useState("");
  const [loading, setLoading] = useState(true);
  const [downloading, setDownloading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;
    async function load() {
      setLoading(true);
      setError("");
      setFile(null);
      setPreviewUrl("");
      setTextContent("");
      try {
        const base = (process.env.NEXT_PUBLIC_API_URL || "").replace(/\/+$/, "");
        if (!base) throw new Error("Cloud Drive is not configured.");
        const path = `/drive/shared/${encodeURIComponent(token)}`;
        const response = await fetch(base + path, { cache: "no-store" });
        const payload = await response.json().catch(() => ({}));
        if (!response.ok) throw new Error(payload.error || "This share link is invalid, revoked, or expired.");
        const shared: SharedFile = payload.file;
        if (cancelled) return;
        setFile(shared);

        const canPreview = ["application/pdf", "image/jpeg", "image/png", "image/gif", "image/webp", "image/bmp", "text/plain", "text/markdown"].includes(shared.mimeType);
        if (canPreview) {
          const previewResponse = await fetch(base + path + "/preview", { cache: "no-store" });
          const previewPayload = await previewResponse.json().catch(() => ({}));
          if (!previewResponse.ok) throw new Error(previewPayload.error || "Preview is unavailable.");
          if (shared.mimeType === "text/plain" || shared.mimeType === "text/markdown") {
            const contentResponse = await fetch(previewPayload.url, { cache: "no-store" });
            if (!contentResponse.ok) throw new Error(`Could not load preview (${contentResponse.status}).`);
            const content = await contentResponse.text();
            if (!cancelled) setTextContent(content);
          } else if (!cancelled) {
            setPreviewUrl(previewPayload.url);
          }
        }
      } catch (reason) {
        if (!cancelled) setError(reason instanceof Error ? reason.message : "Could not open this share link.");
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    if (token) void load();
    return () => { cancelled = true; };
  }, [token]);

  async function download() {
    setDownloading(true);
    setError("");
    try {
      const base = (process.env.NEXT_PUBLIC_API_URL || "").replace(/\/+$/, "");
      if (!base) throw new Error("Cloud Drive is not configured.");
      const response = await fetch(`${base}/drive/shared/${encodeURIComponent(token)}/download`, { cache: "no-store" });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(payload.error || "The share link is invalid, revoked, or expired.");
      const link = document.createElement("a");
      link.href = payload.url;
      link.rel = "noopener";
      document.body.appendChild(link);
      link.click();
      link.remove();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not download this file.");
    } finally {
      setDownloading(false);
    }
  }

  return <main className="min-h-screen bg-slate-50 px-4 py-10 text-slate-900">
    <div className="mx-auto max-w-3xl">
      <header className="mb-6 flex items-center gap-3">
        <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-blue-700 text-xl text-white">F</div>
        <div><p className="font-semibold">FindIt Cloud Drive</p><p className="text-sm text-slate-500">Shared file</p></div>
      </header>
      {loading ? <div className="rounded-2xl border bg-white p-10 text-center text-slate-500">Checking secure share link…</div>
        : error && !file ? <div role="alert" className="rounded-2xl border border-red-200 bg-white p-8 text-center"><h1 className="text-xl font-semibold">This link is unavailable</h1><p className="mt-2 text-red-700">{error}</p></div>
          : file && <article className="overflow-hidden rounded-2xl border bg-white shadow-sm">
            <div className="flex flex-wrap items-center justify-between gap-4 border-b p-6">
              <div className="min-w-0"><h1 className="break-all text-xl font-semibold">{file.name}</h1><p className="mt-1 text-sm text-slate-500">{file.mimeType || "Unknown type"} · {sizeText(file.size)} · Viewer access</p></div>
              <button type="button" disabled={downloading} onClick={()=>void download()} className="rounded-lg bg-blue-700 px-5 py-2.5 font-medium text-white hover:bg-blue-800 disabled:opacity-50">{downloading?"Preparing…":"Download"}</button>
            </div>
            {error && <p role="alert" className="m-5 rounded-lg bg-red-50 p-3 text-sm text-red-800">{error}</p>}
            <div className="min-h-72 bg-slate-50 p-5">
              {previewUrl && file.mimeType.startsWith("image/") && <img src={previewUrl} alt={file.name} className="mx-auto max-h-[70vh] max-w-full object-contain"/>}
              {previewUrl && file.mimeType === "application/pdf" && <iframe src={previewUrl} title={file.name} className="h-[70vh] w-full rounded-lg bg-white"/>}
              {(file.mimeType === "text/plain" || file.mimeType === "text/markdown") && <pre className="max-h-[70vh] overflow-auto whitespace-pre-wrap break-words rounded-lg bg-white p-5 font-mono text-sm">{textContent}</pre>}
              {!previewUrl && !["text/plain", "text/markdown"].includes(file.mimeType) && <div className="flex min-h-64 flex-col items-center justify-center text-center"><div className="text-4xl">📄</div><p className="mt-3 font-medium">Preview is not available for this file type.</p><p className="mt-1 text-sm text-slate-500">Download the file to open it.</p></div>}
            </div>
          </article>}
      <p className="mt-5 text-center text-xs text-slate-500">Only people with this link can view the shared file. The owner can revoke access at any time.</p>
    </div>
  </main>;
}
