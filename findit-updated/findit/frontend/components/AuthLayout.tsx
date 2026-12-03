"use client";
import React, { useEffect, useState } from "react";
import { Card } from "./ui";
export default function AuthLayout({ title, children }: { title: string; children: React.ReactNode }) {
  const [theme, setTheme] = useState("light");
  useEffect(() => { const saved = localStorage.getItem("findit-theme") || "light"; setTheme(saved); document.documentElement.dataset.theme = saved; }, []);
  function toggle() { const next = theme === "light" ? "dark" : "light"; setTheme(next); localStorage.setItem("findit-theme", next); document.documentElement.dataset.theme = next; }
  return <div className="flex min-h-screen items-center justify-center p-4" style={{background:"var(--page)"}}><button onClick={toggle} className="absolute right-5 top-5 rounded-xl border px-3 py-2 text-sm" style={{borderColor:"var(--line)",background:"var(--surface)",color:"var(--text)"}}>{theme === "light" ? "☾ Dark mode" : "☀ Light mode"}</button><Card className="w-full max-w-md"><div className="mb-5 flex items-center gap-3"><span className="brand-mark">F</span><div><h1 className="text-2xl font-bold">FindIt</h1><p className="muted text-xs">Campus lost & found</p></div></div><p className="mb-5 text-lg font-semibold">{title}</p>{children}</Card></div>;
}
