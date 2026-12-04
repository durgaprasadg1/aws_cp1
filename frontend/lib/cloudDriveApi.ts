import { getToken } from "./auth";

/** Cloud Drive scoped API client: normalize the API base and back off on gateway throttling. */
export async function driveApi<T = any>(path: string, opts: { method?: string; body?: unknown } = {}): Promise<T> {
  const token = await getToken();
  if (!token) {
    if (typeof window !== "undefined") window.location.href = "/login";
    throw new Error("Not signed in");
  }
  const base = (process.env.NEXT_PUBLIC_API_URL || "").replace(/\/+$/, "");
  if (!base) throw new Error("Cloud Drive API is not configured");
  const url = base + "/" + path.replace(/^\/+/, "");
  for (let attempt = 0; attempt < 3; attempt++) {
    const response = await fetch(url, {
      method: opts.method || "GET",
      headers: { Authorization: token, "Content-Type": "application/json" },
      body: opts.body === undefined ? undefined : JSON.stringify(opts.body),
    });
    const payload = await response.json().catch(() => ({}));
    if (response.ok) return payload as T;
    if (response.status === 429 && attempt < 2) {
      const retryAfter = Number(response.headers.get("Retry-After"));
      const delay = retryAfter > 0 ? retryAfter * 1000 : Math.min(500 * (2 ** attempt), 4000);
      const jitter = Math.floor(Math.random() * Math.min(500, Math.max(100, delay / 4)));
      await new Promise(resolve => setTimeout(resolve, delay + jitter));
      continue;
    }
    const error = new Error(payload.error || payload.message || `Cloud Drive request failed (${response.status})`);
    (error as Error & { status?: number }).status = response.status;
    throw error;
  }
  throw new Error("Cloud Drive is busy. Please retry in a moment.");
}
