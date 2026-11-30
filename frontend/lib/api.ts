import { getToken } from "./auth";

export async function api<T = any>(path: string, opts: { method?: string; body?: unknown } = {}): Promise<T> {
  const token = await getToken();
  if (!token) { if (typeof window !== "undefined") window.location.href = "/login"; throw new Error("Not signed in"); }
  const r = await fetch(process.env.NEXT_PUBLIC_API_URL + path, {
    method: opts.method || "GET", headers: { Authorization: token, "Content-Type": "application/json" },
    body: opts.body ? JSON.stringify(opts.body) : undefined });
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(j.error || j.message || "Request failed");
  return j;
}
