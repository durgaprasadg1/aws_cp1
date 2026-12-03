"use client";
import { useEffect, useState } from "react";
import Shell from "@/components/Shell";
import { Badge, Button, Card, ErrorNote, Field, Input } from "@/components/ui";
import { api } from "@/lib/api";
import { useFetch } from "@/lib/useFetch";

export default function Profile() {
  const { data, reload } = useFetch<any>("/me"); const [name, setN] = useState(""); const [msg, setM] = useState(""); const [err, setErr] = useState("");
  useEffect(() => { if (data) setN(data.displayName); }, [data]);
  return <Shell title="My profile"><Card className="max-w-lg"><ErrorNote msg={err} />{msg && <p className="mb-3">{msg}</p>}
    <p className="mb-3">Email: <b>{data?.email}</b> · Role: <Badge tone="lav">{data?.role}</Badge></p>
    {data?.restrictedUntil && <p className="mb-3">⚠ Submissions restricted until {new Date(data.restrictedUntil).toLocaleString()}</p>}
    <Field label="Display name (shown on the leaderboard and to people you contact)"><Input value={name} onChange={(e) => setN(e.target.value)} maxLength={40} /></Field>
    <Button onClick={async () => { setErr(""); try { await api("/me", { method: "PUT", body: { displayName: name } }); setM("Saved."); reload(); } catch (e: any) { setErr(e.message); } }}>Save</Button></Card></Shell>;
}
