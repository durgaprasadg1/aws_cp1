"use client";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import clsx from "clsx";
import { api } from "@/lib/api";
import { getToken, signOut } from "@/lib/auth";
import { Skeleton } from "./ui";

const NAV = [["/dashboard", "Overview", "⌂"], ["/report/lost", "Report lost", "＋"], ["/report/found", "Report found", "⌖"], ["/browse", "Browse items", "⌕"],
  ["/matches", "Smart matches", "✧"], ["/drive", "My files", "▤"], ["/contacts", "Contacts", "♧"], ["/messages", "Messages", "✉"], ["/history", "My history", "◷"], ["/leaderboard", "Leaderboard", "♛"], ["/profile", "Profile", "◉"]];
const ADMIN = [["/admin", "Overview"], ["/admin/users", "Users"], ["/admin/reports", "Reports"], ["/admin/returns", "Returns"], ["/admin/fraud", "Fraud"], ["/admin/audit", "Audit"]];

export default function Shell({ title, children, admin = false }: { title: string; children: React.ReactNode; admin?: boolean }) {
  const path = usePathname(); const router = useRouter();
  const [me, setMe] = useState<any>(null); const [theme, setTheme] = useState("light");
  useEffect(() => {
    const saved = localStorage.getItem("findit-theme") || "light"; setTheme(saved); document.documentElement.dataset.theme = saved;
    getToken().then((t) => { if (!t) router.replace("/login"); else api("/me").then(setMe).catch(() => router.replace("/login")); });
  }, [router]);
  function toggleTheme() { const next = theme === "light" ? "dark" : "light"; setTheme(next); localStorage.setItem("findit-theme", next); document.documentElement.dataset.theme = next; }
  const denied = admin && me && me.role !== "ADMIN";
  const links = [...NAV, ...(me?.role === "ADMIN" ? ADMIN.map(([h, l]) => [h, "Admin · " + l, "⚙"]) : [])];
  return (
    <div className="app-shell min-h-screen md:flex">
      <aside className="sidebar md:sticky md:top-0 md:flex md:h-screen md:w-[268px] md:shrink-0 md:flex-col">
        <Link href="/dashboard" className="brand flex items-center gap-3 px-5 py-6"><span className="brand-mark">F</span><span><b className="block text-xl tracking-tight">FindIt</b><small className="muted text-xs">Campus lost & found</small></span></Link>
        <div className="sidebar-label px-5 pb-2">WORKSPACE</div>
        <nav className="flex flex-wrap gap-1 px-3 md:flex-col">
          {links.map(([h, l, ico]) => <Link key={h} href={h} className={clsx("nav-link", (path === h || (h !== "/dashboard" && path.startsWith(h + "/"))) && "active")}><span className="nav-icon">{ico}</span>{l}</Link>)}
        </nav>
        <div className="mt-auto p-4"><div className="theme-card mb-3 flex items-center justify-between gap-2 rounded-xl p-3"><span className="text-sm font-medium">{theme === "light" ? "Light appearance" : "Dark appearance"}</span><button className="theme-toggle" onClick={toggleTheme} aria-label="Toggle dark mode">{theme === "light" ? "☾" : "☀"}</button></div>
          {me && <div className="user-chip mb-3 flex items-center gap-3 rounded-xl p-3"><div className="avatar">{(me.displayName || me.email || "U").slice(0,1).toUpperCase()}</div><div className="min-w-0"><b className="block truncate text-sm">{me.displayName || "FindIt user"}</b><small className="muted block truncate">{me.email}</small></div></div>}
          <button className="logout-btn w-full" onClick={() => { signOut(); router.replace("/login"); }}>↪ &nbsp; Sign out</button>
        </div>
      </aside>
      <main className="min-w-0 flex-1 px-4 py-6 md:px-9 md:py-8"><header className="page-header mb-7 flex items-center justify-between gap-4"><div><div className="eyebrow">FINDIT WORKSPACE</div><h1 className="mt-1 text-2xl font-bold tracking-tight md:text-3xl">{title}</h1></div><div className="hidden sm:block"><span className="status-dot"/> <span className="muted text-sm">Campus community</span></div></header>
        {!me ? <Skeleton className="h-40" /> : denied ? <p className="text-lg">Admin access required.</p> : children}
      </main>
    </div>
  );
}
