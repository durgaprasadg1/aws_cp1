"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import clsx from "clsx";
import { api } from "@/lib/api";
import { getToken, signOut } from "@/lib/auth";
import { Skeleton } from "./ui";

type NavItem = [href: string, label: string, icon: string];
const NAV: NavItem[] = [
  ["/dashboard", "Dashboard", "grid"],
  ["/report/lost", "Report Lost", "lost"],
  ["/report/found", "Report Found", "found"],
  ["/browse", "Browse", "search"],
  ["/matches", "Matches", "spark"],
  ["/contacts", "Contacts", "people"],
  ["/messages", "Messages", "message"],
  ["/history", "My History", "clock"],
  ["/leaderboard", "Leaderboard", "chart"],
  ["/drive", "Cloud Drive", "folder"],
  ["/profile", "Profile", "user"],
];
const ADMIN: NavItem[] = [
  ["/admin", "Overview", "grid"],
  ["/admin/users", "Users", "people"],
  ["/admin/reports", "Reports", "file"],
  ["/admin/returns", "Returns", "check"],
  ["/admin/fraud", "Fraud", "shield"],
  ["/admin/audit", "Audit", "clock"],
];

function NavIcon({ name }: { name: string }) {
  const paths: Record<string, React.ReactNode> = {
    grid: <><rect x="3" y="3" width="7" height="7" rx="1" /><rect x="14" y="3" width="7" height="7" rx="1" /><rect x="3" y="14" width="7" height="7" rx="1" /><rect x="14" y="14" width="7" height="7" rx="1" /></>,
    lost: <><circle cx="10.5" cy="10.5" r="6.5" /><path d="m16 16 5 5M10.5 7v4m0 3h.01" /></>,
    found: <><circle cx="12" cy="12" r="9" /><path d="m8 12 2.5 2.5L16 9" /></>,
    search: <><circle cx="10.5" cy="10.5" r="6.5" /><path d="m16 16 5 5" /></>,
    spark: <><path d="m12 3 1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8L12 3Z" /><path d="m19 15 .8 2.2L22 18l-2.2.8L19 21l-.8-2.2L16 18l2.2-.8L19 15Z" /></>,
    people: <><circle cx="9" cy="8" r="3" /><path d="M3 20v-1a6 6 0 0 1 12 0v1H3Zm13-9a3 3 0 1 0-1-5.8M18 14a5 5 0 0 1 3 4.5V20h-3" /></>,
    message: <><path d="M20 11.5a7.5 7.5 0 0 1-7.5 7.5H6l-3 2v-9.5A7.5 7.5 0 0 1 10.5 4H12a8 8 0 0 1 8 7.5Z" /><path d="M8 11h7m-7 3h4" /></>,
    clock: <><circle cx="12" cy="12" r="9" /><path d="M12 7v5l3 2" /></>,
    chart: <><path d="M4 20V10m5 10V4m5 16v-7m5 7V7" /></>,
    folder: <><path d="M3 7a2 2 0 0 1 2-2h5l2 2h7a2 2 0 0 1 2 2v10H3V7Z" /></>,
    user: <><circle cx="12" cy="8" r="4" /><path d="M4 21a8 8 0 0 1 16 0" /></>,
    file: <><path d="M6 3h8l5 5v13H6V3Z" /><path d="M14 3v6h5m-9 4h5m-5 4h5" /></>,
    check: <><path d="M4 12.5 9 17l11-11" /></>,
    shield: <><path d="M12 3 20 6v5c0 5-3.5 8-8 10-4.5-2-8-5-8-10V6l8-3Z" /><path d="m9 12 2 2 4-4" /></>,
  };
  return <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" className="h-[18px] w-[18px] shrink-0">{paths[name] || paths.file}</svg>;
}

export default function Shell({ title, children, admin = false }: { title: string; children: React.ReactNode; admin?: boolean }) {
  const path = usePathname();
  const router = useRouter();
  const [me, setMe] = useState<any>(null);
  useEffect(() => {
    let active = true;
    getToken().then(token => {
      if (!token) { router.replace("/login"); return; }
      api("/me").then(profile => { if (active) setMe(profile); }).catch(() => router.replace("/login"));
    });
    return () => { active = false; };
  }, [router]);
  const denied = admin && me && me.role !== "ADMIN";
  const links = me?.role === "ADMIN" ? ADMIN : NAV;
  const logout = () => { signOut(); router.replace("/login"); };

  return <div className="min-h-screen md:flex">
    <aside className="z-40 w-full border-b border-[#D8D8CB] bg-[#E8E5D8] px-3 pt-3 md:sticky md:top-0 md:flex md:h-screen md:w-64 md:shrink-0 md:flex-col md:border-b-0 md:border-r md:px-4 md:pt-5">
      <div className="flex items-center justify-between px-2">
        <Link href="/dashboard" className="flex items-center gap-2.5 rounded-lg text-xl font-bold text-[#176B52]">
          <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-[#176B52] font-serif text-lg text-white">F</span>
          <span className="font-serif text-2xl">FindIt</span>
        </Link>
        <button type="button" onClick={logout} className="rounded-lg px-3 py-2 text-sm font-semibold text-[#526056] transition hover:bg-white md:hidden">Log out</button>
      </div>
      <nav aria-label="Main navigation" className="mt-3 flex gap-1 overflow-x-auto pb-3 md:mt-8 md:flex-1 md:flex-col md:overflow-y-auto md:overflow-x-visible md:pb-2">
        {links.map(([href, label, icon]) => <Link key={href} href={href} aria-current={path === href ? "page" : undefined}
          className={clsx("flex shrink-0 items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium text-[#526056] transition hover:bg-[#E1E9DC] hover:text-[#176B52] md:w-full",
            path === href && "bg-white text-[#176B52] shadow-sm")}>
          <NavIcon name={icon} /><span>{label}</span>
        </Link>)}
      </nav>
      <div className="hidden border-t border-[#D5D4C8] pt-4 md:block">
        {me && <p className="mb-3 truncate px-2 text-sm text-[#737B70]">{me.displayName || me.email}</p>}
        <button type="button" onClick={logout} className="w-full rounded-xl border border-[#D1D4C9] bg-white/70 px-3 py-2.5 text-left text-sm font-semibold text-[#526056] transition hover:bg-white">Log out</button>
      </div>
    </aside>
    <main className="min-w-0 flex-1 px-4 py-6 sm:px-7 sm:py-8 lg:px-10 lg:py-10">
      <div className="mx-auto w-full max-w-[1500px]">
        <h1 className="mb-6 text-3xl font-semibold sm:text-4xl">{title}</h1>
        {!me ? <Skeleton className="h-40" /> : denied ? <p className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-amber-900">Admin access required.</p> : children}
      </div>
    </main>
  </div>;
}
