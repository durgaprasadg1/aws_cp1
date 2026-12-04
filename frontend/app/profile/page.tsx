"use client";
import { useEffect, useState } from "react";
import Shell from "@/components/Shell";
import { useToast } from "@/components/ToastProvider";
import { Badge, Button, Card, ErrorNote, Field, Input } from "@/components/ui";
import { api } from "@/lib/api";
import { useFetch } from "@/lib/useFetch";

export default function Profile() {
  const { data, reload } = useFetch<any>("/me"); const toast = useToast(); const [name, setN] = useState(""); const [err, setErr] = useState(""); const [saving, setSaving] = useState(false);
  useEffect(() => { if (data) setN(data.displayName); }, [data]);
  return <Shell title="My profile"><Card className="max-w-lg"><ErrorNote msg={err} />
    <p className="mb-3">Email: <b>{data?.email}</b> · Role: <Badge tone="lav">{data?.role}</Badge></p>
    {data?.restrictedUntil && <p className="mb-3">⚠ Submissions restricted until {new Date(data.restrictedUntil).toLocaleString()}</p>}
    <Field label="Display name (shown on the leaderboard and to people you contact)"><Input value={name} onChange={(e) => setN(e.target.value)} maxLength={40} /></Field>
    <Button disabled={saving || !name.trim()} onClick={async () => { setErr(""); setSaving(true); try { await api("/me", { method: "PUT", body: { displayName: name.trim() } }); toast("Profile updated successfully.", "success"); reload(); } catch (e: any) { const message = e.message || "Unable to update your profile."; setErr(message); toast(message, "error"); } finally { setSaving(false); } }}>{saving ? "Saving…" : "Save changes"}</Button></Card></Shell>;
}
