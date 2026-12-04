import React from "react";
import Link from "next/link";
export default function AuthLayout({ title, children }: { title: string; children: React.ReactNode }) {
  return <main className="relative flex min-h-screen items-center justify-center overflow-hidden bg-[#F5F3EB] p-4 sm:p-8">
    <div aria-hidden="true" className="pointer-events-none absolute -left-28 -top-32 h-80 w-80 rounded-full bg-[#A3B18A]/20 blur-3xl" />
    <div aria-hidden="true" className="pointer-events-none absolute -bottom-40 -right-20 h-96 w-96 rounded-full bg-[#176B52]/10 blur-3xl" />
    <section className="relative w-full max-w-md rounded-3xl border border-[#E3E5DC] bg-white p-6 shadow-[0_24px_70px_rgba(32,40,32,0.10)] sm:p-9">
      <Link href="/login" className="mb-8 inline-flex items-center gap-3 text-[#176B52]">
        <span className="flex h-11 w-11 items-center justify-center rounded-2xl bg-[#176B52] font-serif text-xl text-white">F</span>
        <span className="font-serif text-2xl font-semibold">FindIt</span>
      </Link>
      <h1 className="text-3xl font-semibold sm:text-4xl">{title}</h1>
      <p className="mb-7 mt-2 text-sm leading-6 text-[#737B70]">A thoughtful, secure way to bring your campus community together.</p>
      {children}
    </section>
  </main>;
}
