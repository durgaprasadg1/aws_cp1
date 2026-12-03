"use client";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import clsx from "clsx";
import { api } from "@/lib/api";
import { getToken, signOut } from "@/lib/auth";
import { Skeleton } from "./ui";

const NAV = [["/dashboard", "Dashboard"], ["/report/lost", "Report Lost"], ["/report/found", "Report Found"], ["/browse", "Browse"],
  ["/matches", "Matches"], ["/contacts", "Contacts"], ["/messages", "Messages"], ["/history", "My History"], ["/leaderboard", "Leaderboard"], ["/profile", "Profile"]];
const ADMIN = [["/admin", "Overview"], ["/admin/users", "Users"], ["/admin/reports", "Reports"], ["/admin/returns", "Returns"], ["/admin/fraud", "Fraud"], ["/admin/audit", "Audit"]];

export default function Shell({ title, children, admin = false }: { title: string; children: React.ReactNode; admin?: boolean }) {
  const path = usePathname(); const router = useRouter();
  const [me, setMe] = useState<any>(null);
  useEffect(() => {
    getToken().then((t) => { if (!t) router.replace("/login"); else api("/me").then(setMe).catch(() => router.replace("/login")); });
  }, [router]);
  const denied = admin && me && me.role !== "ADMIN";
  const links = me ? (me.role === "ADMIN" ? ADMIN.map(([h, l]) => [h, "Admin · " + l]) : NAV) : [];
  return (
    <div className="min-h-screen md:flex">
      <aside className="bg-lav/50 p-4 md:min-h-screen md:w-64 md:shrink-0">
        {me ? <Link href={me.role === "ADMIN" ? "/admin" : "/dashboard"} className="mb-4 block text-2xl font-bold">FindIt</Link> :
          <span className="mb-4 block text-2xl font-bold">FindIt</span>}
        {me && <nav className="flex flex-wrap gap-1 md:flex-col">
          {links.map(([h, l]) => <Link key={h} href={h} className={clsx("rounded-lg px-3 py-1.5 text-base hover:bg-white/70", path === h && "bg-white font-bold")}>{l}</Link>)}
        </nav>}
        <button className="mt-4 rounded-lg border border-olive bg-white px-3 py-1.5 text-base" onClick={() => { signOut(); router.replace("/login"); }}>Log out</button>
      </aside>
      <main className="flex-1 p-4 md:p-8">
        <h1 className="mb-6 text-2xl font-bold">{title}</h1>
        {!me ? <Skeleton className="h-40" /> : denied ? <p className="text-lg">Admin access required.</p> : children}
      </main>
    </div>
  );
}
