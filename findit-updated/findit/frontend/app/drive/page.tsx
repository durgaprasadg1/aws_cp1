"use client";
import { ChangeEvent, useCallback, useEffect, useMemo, useRef, useState } from "react";
import Shell from "@/components/Shell";
import { api } from "@/lib/api";
import { Button, Card, Empty, ErrorNote } from "@/components/ui";

type DriveItem = { itemId: string; itemType: "FILE" | "FOLDER"; name: string; parentId?: string | null; size?: number; contentType?: string; createdAt: string };
const bytes = (n = 0) => n < 1024 ? `${n} B` : n < 1024 * 1024 ? `${(n / 1024).toFixed(1)} KB` : `${(n / 1024 / 1024).toFixed(1)} MB`;

export default function DrivePage() {
  const [items, setItems] = useState<DriveItem[]>([]); const [all, setAll] = useState<DriveItem[]>([]);
  const [parentId, setParentId] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const [progress, setProgress] = useState(""); const [error, setError] = useState("");
  const fileRef = useRef<HTMLInputElement>(null); const folderRef = useRef<HTMLInputElement>(null);
  const currentFolder = all.find(x => x.itemId === parentId);
  const breadcrumbs = useMemo(() => { const path: DriveItem[] = []; let id = parentId; while (id) { const f = all.find(x => x.itemId === id); if (!f) break; path.unshift(f); id = f.parentId || null; } return path; }, [all, parentId]);
  const refresh = useCallback(async () => {
    const current = await api<{items:DriveItem[];allItems:DriveItem[]}>(`/drive/items${parentId ? `?parentId=${encodeURIComponent(parentId)}` : ""}`);
    setItems(current.items); setAll(current.allItems);
  }, [parentId]);
  useEffect(() => { refresh().catch(e => setError(e.message)); }, [refresh]);

  async function makeFolder(name: string, parent: string | null) {
    return api<DriveItem>("/drive/folders", { method: "POST", body: { name, parentId: parent } });
  }
  async function newFolder() {
    const name = window.prompt("Name your new folder:"); if (!name?.trim()) return;
    setError(""); try { await makeFolder(name.trim(), parentId); await refresh(); } catch (e:any) { setError(e.message); }
  }
  async function uploadOne(file: File, target: string | null) {
    const signed = await api<any>("/drive/uploads", { method: "POST", body: { name: file.name, size: file.size, contentType: file.type || "application/octet-stream", parentId: target } });
    const form = new FormData(); Object.entries(signed.upload.fields).forEach(([k,v]) => form.append(k, String(v))); form.append("file", file);
    const response = await fetch(signed.upload.url, { method: "POST", body: form });
    if (!response.ok) { await api(`/drive/items/${signed.itemId}`, { method: "DELETE" }).catch(() => undefined); throw new Error(`Could not upload ${file.name}`); }
  }
  async function uploadFiles(files: FileList | File[], isFolder = false) {
    const selected = Array.from(files); if (!selected.length) return;
    setBusy(true); setError(""); let count = 0; const folderCache = new Map<string,string>();
    try {
      for (const file of selected) {
        let target = parentId;
        if (isFolder) {
          const relative = (file as any).webkitRelativePath || file.name;
          const segments = relative.split("/").filter(Boolean).slice(0, -1); let path = "";
          for (const segment of segments) {
            path = path ? `${path}/${segment}` : segment;
            if (folderCache.has(path)) target = folderCache.get(path)!;
            else {
              const existing = all.find(x => x.itemType === "FOLDER" && x.parentId === target && x.name.toLowerCase() === segment.toLowerCase());
              if (existing) target = existing.itemId;
              else { const created = await makeFolder(segment, target); target = created.itemId; }
              folderCache.set(path, target);
            }
          }
        }
        setProgress(`Uploading ${count + 1} of ${selected.length}: ${file.name}`); await uploadOne(file, target); count++;
      }
      setProgress(`Uploaded ${count} ${count === 1 ? "file" : "files"}`); await refresh();
    } catch (e:any) { setError(e.message); } finally { setBusy(false); if (fileRef.current) fileRef.current.value = ""; if (folderRef.current) folderRef.current.value = ""; }
  }
  async function rename(item: DriveItem) {
    const name = window.prompt("Enter the new name:", item.name); if (!name?.trim() || name.trim() === item.name) return;
    try { await api(`/drive/items/${item.itemId}`, { method: "PUT", body: { name: name.trim() } }); await refresh(); } catch(e:any) { setError(e.message); }
  }
  async function remove(item: DriveItem) {
    if (!window.confirm(item.itemType === "FOLDER" ? "Delete this folder and everything inside it?" : `Delete ${item.name}?`)) return;
    try { await api(`/drive/items/${item.itemId}`, { method: "DELETE" }); await refresh(); } catch(e:any) { setError(e.message); }
  }
  async function download(item: DriveItem) {
    try { const result = await api<{url:string}>(`/drive/files/${item.itemId}/download`); window.location.assign(result.url); } catch(e:any) { setError(e.message); }
  }
  const totalFiles = all.filter(x => x.itemType === "FILE").length; const totalFolders = all.filter(x => x.itemType === "FOLDER").length;
  return <Shell title="My files">
    <div className="mb-6 grid gap-3 sm:grid-cols-3"><Card><div className="muted text-sm">Your files</div><div className="mt-1 text-2xl font-bold">{totalFiles}</div></Card><Card><div className="muted text-sm">Your folders</div><div className="mt-1 text-2xl font-bold">{totalFolders}</div></Card><Card><div className="muted text-sm">Storage</div><div className="mt-1 text-2xl font-bold">Private</div></Card></div>
    <Card className="mb-5"><div className="flex flex-wrap items-center justify-between gap-3"><div><h2 className="text-lg font-bold">Your personal drive</h2><p className="muted mt-1 text-sm">Keep your documents and project files organized in one place.</p></div><div className="flex flex-wrap gap-2"><Button variant="ghost" onClick={newFolder}>＋ New folder</Button><Button onClick={() => fileRef.current?.click()}>↑ Upload files</Button><Button variant="ghost" onClick={() => folderRef.current?.click()}>▤ Upload folder</Button></div></div>
      <input ref={fileRef} type="file" multiple className="hidden" onChange={(e:ChangeEvent<HTMLInputElement>) => e.target.files && uploadFiles(e.target.files)} />
      <input ref={folderRef} type="file" multiple className="hidden" {...({webkitdirectory:"", directory:""} as any)} onChange={(e:ChangeEvent<HTMLInputElement>) => e.target.files && uploadFiles(e.target.files, true)} />
      {busy && <div className="mt-4 rounded-xl p-3 text-sm" style={{background:"var(--teal-soft)",color:"var(--teal-strong)"}}>{progress}</div>}{!busy && progress && <p className="muted mt-3 text-sm">{progress}</p>}
    </Card>
    <ErrorNote msg={error} />
    <div className="mb-3 flex flex-wrap items-center gap-2 text-sm"><button className="font-semibold" style={{color:"var(--teal)"}} onClick={() => setParentId(null)}>My files</button>{breadcrumbs.map((b,i) => <span key={b.itemId} className="flex items-center gap-2"><span className="muted">/</span><button className={i === breadcrumbs.length-1 ? "font-semibold" : "muted"} onClick={() => setParentId(b.itemId)}>{b.name}</button></span>)}</div>
    <div className="mb-2 flex items-center justify-between"><h3 className="font-semibold">{currentFolder?.name || "All files"}</h3><span className="muted text-sm">{items.length} items</span></div>
    {items.length === 0 ? <Empty text="This folder is empty. Upload files or create a folder to get started." /> : <div className="space-y-2">{items.map(item => <div className="drive-row flex flex-wrap items-center gap-3 p-3" key={item.itemId}><div className="drive-icon">{item.itemType === "FOLDER" ? "📁" : "📄"}</div><div className="min-w-0 flex-1"><button className="block max-w-full truncate text-left font-semibold" onClick={() => item.itemType === "FOLDER" ? setParentId(item.itemId) : download(item)}>{item.name}</button><div className="muted mt-1 text-xs">{item.itemType === "FOLDER" ? "Folder" : `${bytes(item.size)} · ${item.contentType || "File"}`}</div></div>{item.itemType === "FILE" && <button className="rounded-lg px-3 py-2 text-sm font-semibold" style={{color:"var(--teal)"}} onClick={() => download(item)}>Download</button>}<button className="rounded-lg px-3 py-2 text-sm" style={{color:"var(--muted)"}} onClick={() => rename(item)}>Rename</button><button className="rounded-lg px-3 py-2 text-sm" style={{color:"#d45b5b"}} onClick={() => remove(item)}>Delete</button></div>)}</div>}
    <p className="muted mt-5 text-xs">Files are private to your signed-in account. Maximum file size: 25 MB per file. Folder upload is supported in browsers that provide folder selection.</p>
  </Shell>;
}
