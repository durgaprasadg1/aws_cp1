"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import AuthLayout from "@/components/AuthLayout";
import { Button, ErrorNote, Field, Input } from "@/components/ui";
import { confirm, resend } from "@/lib/auth";

export default function Verify() {
  const [email, setE] = useState(""); const [code, setC] = useState(""); const [msg, setM] = useState(""); const [err, setErr] = useState("");
  useEffect(() => setE(new URLSearchParams(window.location.search).get("email") || ""), []);
  return <AuthLayout title="Verify your email"><form onSubmit={async (e) => { e.preventDefault(); setErr("");
      try { await confirm(email, code); setM("Email verified. You can log in now."); } catch (x: any) { setErr(x.message); } }}>
    <ErrorNote msg={err} />{msg && <p className="mb-3 rounded-lg bg-olive/40 p-3">{msg} <Link className="underline" href="/login">Log in</Link></p>}
    <Field label="Email"><Input type="email" required value={email} onChange={(e) => setE(e.target.value)} /></Field>
    <Field label="6-digit code from your email"><Input required value={code} onChange={(e) => setC(e.target.value)} /></Field>
    <Button className="w-full">Verify</Button>
    <button type="button" className="mt-3 text-base underline" onClick={() => resend(email).then(() => setM("Code resent.")).catch((x) => setErr(x.message))}>Resend code</button></form></AuthLayout>;
}
