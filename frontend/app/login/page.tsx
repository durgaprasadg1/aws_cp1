"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import AuthLayout from "@/components/AuthLayout";
import { Button, Calm, ErrorNote, Field, Input, PasswordInput } from "@/components/ui";
import { useToast } from "@/components/ToastProvider";
import { signIn } from "@/lib/auth";

export default function Login() {
  const toast = useToast();
  const r = useRouter(); const [email, setE] = useState(""); const [pw, setP] = useState(""); const [err, setErr] = useState(""); const [busy, setB] = useState(false);
  async function go(e: React.FormEvent) {
    e.preventDefault(); setB(true); setErr("");
    try { await signIn(email.trim().toLowerCase(), pw); r.push("/dashboard"); }
    catch (x: any) { if (x.code === "UserNotConfirmedException") r.push(`/verify?email=${encodeURIComponent(email)}`); else { setErr(x.message); toast(x.message || "Unable to sign in.", "error"); } setB(false); }
  }
  return <AuthLayout title="Log in with your college email"><form onSubmit={go}><ErrorNote msg={err} />
    <Field label="Email"><Input type="email" required value={email} onChange={(e) => setE(e.target.value)} /></Field>
    <Field label="Password"><PasswordInput autoComplete="current-password" required value={pw} onChange={(e) => setP(e.target.value)} /></Field>
    <Button disabled={busy} className="w-full">{busy ? <Calm text="Signing in…" /> : "Log in"}</Button>
    <p className="mt-4 text-base"><Link className="underline" href="/forgot">Forgot password?</Link> · <Link className="underline" href="/register">Create account</Link></p></form></AuthLayout>;
}
