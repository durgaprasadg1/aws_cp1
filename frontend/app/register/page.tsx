"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import AuthLayout from "@/components/AuthLayout";
import { Button, Calm, ErrorNote, Field, Input, PasswordInput, Select } from "@/components/ui";
import { signUp } from "@/lib/auth";
import { useToast } from "@/components/ToastProvider";

export default function Register() {
  const toast = useToast();
  const r = useRouter(); const [email, setE] = useState(""); const [pw, setP] = useState(""); const [role, setR] = useState<"STUDENT" | "FACULTY">("STUDENT");
  const [confirmPw, setConfirmPw] = useState(""); const [err, setErr] = useState(""); const [busy, setB] = useState(false);
  async function go(e: React.FormEvent) {
    e.preventDefault(); setErr("");
    if (pw !== confirmPw) { setErr("Passwords do not match."); toast("Passwords do not match.", "warning"); return; }
    setB(true);
    try { await signUp(email.trim().toLowerCase(), pw, role); toast("Account created. Check your email for the verification code.", "success"); r.push(`/verify?email=${encodeURIComponent(email)}`); }
    catch (x: any) { setErr(x.message); toast(x.message || "Unable to create your account.", "error"); setB(false); }
  }
  return <AuthLayout title="Create your account"><form onSubmit={go}><ErrorNote msg={err} />
    <Field label="Email"><Input type="email" required value={email} onChange={(e) => setE(e.target.value)} /></Field>
    <Field label="I am a"><Select value={role} onChange={(e) => setR(e.target.value as any)}><option value="STUDENT">Student</option><option value="FACULTY">Faculty</option></Select></Field>
    <Field label="Password (10+ characters, upper, lower and digit)"><PasswordInput autoComplete="new-password" minLength={10} required value={pw} onChange={(e) => setP(e.target.value)} /></Field>
    <Field label="Confirm password"><PasswordInput autoComplete="new-password" minLength={10} required value={confirmPw} onChange={(e) => setConfirmPw(e.target.value)} /></Field>
    <Button disabled={busy} className="w-full">{busy ? <Calm text="Creating…" /> : "Register"}</Button>
    <p className="mt-4 text-base"><Link className="underline" href="/login">Already registered? Log in</Link></p></form></AuthLayout>;
}
