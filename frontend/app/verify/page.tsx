"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import AuthLayout from "@/components/AuthLayout";
import { Button, ErrorNote, Field, Input } from "@/components/ui";
import { confirm, resend } from "@/lib/auth";
import { useToast } from "@/components/ToastProvider";

export default function Verify() {
  const toast = useToast();
  const [email, setE] = useState(""); const [code, setC] = useState(""); const [msg, setM] = useState(""); const [err, setErr] = useState(""); const [busy, setBusy] = useState(false);
  useEffect(() => setE(new URLSearchParams(window.location.search).get("email") || ""), []);
  return <AuthLayout title="Verify your email"><form onSubmit={async (e) => { e.preventDefault(); setErr(""); setBusy(true);
      try { await confirm(email.trim().toLowerCase(), code.trim()); setM("Email verified. You can log in now."); toast("Email verified successfully.", "success"); } catch (x: any) { setErr(x.message); toast(x.message || "Unable to verify this code.", "error"); } finally { setBusy(false); } }}>
    <ErrorNote msg={err} />{msg && <p className="mb-3 rounded-lg bg-olive/40 p-3">{msg} <Link className="underline" href="/login">Log in</Link></p>}
    <Field label="Email"><Input autoComplete="email" type="email" required value={email} onChange={(e) => setE(e.target.value)} /></Field>
    <Field label="6-digit code from your email"><Input inputMode="numeric" autoComplete="one-time-code" maxLength={6} required value={code} onChange={(e) => setC(e.target.value.replace(/\D/g, ""))} /></Field>
    <Button disabled={busy} className="w-full">{busy ? "Verifying…" : "Verify email"}</Button>
    <button type="button" className="mt-4 text-sm font-semibold text-[#176B52] underline" onClick={async () => { setErr(""); try { await resend(email.trim().toLowerCase()); setM("Code resent."); toast("A new verification code was sent.", "success"); } catch (x: any) { setErr(x.message); toast(x.message || "Unable to resend the code.", "error"); } }}>Resend code</button></form></AuthLayout>;
}
