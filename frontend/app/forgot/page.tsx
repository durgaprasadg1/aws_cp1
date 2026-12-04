"use client";
import Link from "next/link";
import { useState } from "react";
import AuthLayout from "@/components/AuthLayout";
import { Button, ErrorNote, Field, Input, PasswordInput } from "@/components/ui";
import { forgot, resetPassword } from "@/lib/auth";
import { useToast } from "@/components/ToastProvider";

export default function Forgot() {
  const toast = useToast();
  const [email, setE] = useState(""); const [code, setC] = useState(""); const [pw, setP] = useState(""); const [confirmPw, setConfirmPw] = useState(""); const [step, setS] = useState(1); const [err, setErr] = useState(""); const [ok, setOk] = useState(false); const [busy, setBusy] = useState(false);
  async function go(e: React.FormEvent) {
    e.preventDefault(); setErr("");
    if (step === 2 && pw !== confirmPw) { setErr("Passwords do not match."); toast("Passwords do not match.", "warning"); return; }
    setBusy(true);
    try { if (step === 1) { await forgot(email.trim().toLowerCase()); setS(2); toast("A password reset code was sent to your email.", "success"); } else { await resetPassword(email.trim().toLowerCase(), code.trim(), pw); setOk(true); toast("Password updated successfully.", "success"); } }
    catch (x: any) { setErr(x.message); toast(x.message || "Unable to reset your password.", "error"); }
    finally { setBusy(false); }
  }
  return <AuthLayout title="Reset your password"><form onSubmit={go}><ErrorNote msg={err} />
    {ok && <p className="mb-3 rounded-lg bg-olive/40 p-3">Password updated. <Link className="underline" href="/login">Log in</Link></p>}
    <Field label="Email"><Input type="email" required value={email} onChange={(e) => setE(e.target.value)} disabled={step === 2} /></Field>
    {step === 2 && <>    <Field label="6-digit code from email"><Input inputMode="numeric" autoComplete="one-time-code" maxLength={6} required value={code} onChange={(e) => setC(e.target.value.replace(/\D/g, ""))} /></Field>
    <Field label="New password"><PasswordInput autoComplete="new-password" minLength={10} required value={pw} onChange={(e) => setP(e.target.value)} /></Field>
    <Field label="Confirm new password"><PasswordInput autoComplete="new-password" minLength={10} required value={confirmPw} onChange={(e) => setConfirmPw(e.target.value)} /></Field></>}
    <Button disabled={busy || ok} className="w-full">{busy ? "Working…" : step === 1 ? "Send reset code" : "Set new password"}</Button></form></AuthLayout>;
}
