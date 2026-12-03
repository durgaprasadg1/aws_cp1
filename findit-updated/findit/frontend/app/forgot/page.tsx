"use client";
import Link from "next/link";
import { useState } from "react";
import AuthLayout from "@/components/AuthLayout";
import { Button, ErrorNote, Field, Input } from "@/components/ui";
import { forgot, resetPassword } from "@/lib/auth";

export default function Forgot() {
  const [email, setE] = useState(""); const [code, setC] = useState(""); const [pw, setP] = useState(""); const [step, setS] = useState(1); const [err, setErr] = useState(""); const [ok, setOk] = useState(false);
  async function go(e: React.FormEvent) {
    e.preventDefault(); setErr("");
    try { if (step === 1) { await forgot(email); setS(2); } else { await resetPassword(email, code, pw); setOk(true); } } catch (x: any) { setErr(x.message); }
  }
  return <AuthLayout title="Reset your password"><form onSubmit={go}><ErrorNote msg={err} />
    {ok && <p className="mb-3 rounded-lg bg-olive/40 p-3">Password updated. <Link className="underline" href="/login">Log in</Link></p>}
    <Field label="Email"><Input type="email" required value={email} onChange={(e) => setE(e.target.value)} disabled={step === 2} /></Field>
    {step === 2 && <><Field label="Code from email"><Input required value={code} onChange={(e) => setC(e.target.value)} /></Field>
      <Field label="New password"><Input type="password" minLength={10} required value={pw} onChange={(e) => setP(e.target.value)} /></Field></>}
    <Button className="w-full">{step === 1 ? "Send code" : "Set new password"}</Button></form></AuthLayout>;
}
