"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import AuthLayout from "@/components/AuthLayout";
import { Button, Calm, ErrorNote, Field, Input, Select } from "@/components/ui";
import { signUp } from "@/lib/auth";

export default function Register() {
  const r = useRouter(); const [email, setE] = useState(""); const [pw, setP] = useState(""); const [role, setR] = useState<"STUDENT" | "FACULTY">("STUDENT");
  const [err, setErr] = useState(""); const [busy, setB] = useState(false);
  async function go(e: React.FormEvent) {
    e.preventDefault(); setB(true); setErr("");
    try { await signUp(email.trim().toLowerCase(), pw, role); r.push(`/verify?email=${encodeURIComponent(email)}`); }
    catch (x: any) { setErr(x.message); setB(false); }
  }
  return <AuthLayout title="Create your account"><form onSubmit={go}><ErrorNote msg={err} />
    <Field label="Email"><Input type="email" required value={email} onChange={(e) => setE(e.target.value)} /></Field>
    <Field label="I am a"><Select value={role} onChange={(e) => setR(e.target.value as any)}><option value="STUDENT">Student</option><option value="FACULTY">Faculty</option></Select></Field>
    <Field label="Password (10+ chars, upper, lower, digit)"><Input type="password" minLength={10} required value={pw} onChange={(e) => setP(e.target.value)} /></Field>
    <Button disabled={busy} className="w-full">{busy ? <Calm text="Creating…" /> : "Register"}</Button>
    <p className="mt-4 text-base"><Link className="underline" href="/login">Already registered? Log in</Link></p></form></AuthLayout>;
}
