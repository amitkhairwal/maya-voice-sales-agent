import { useCallback, useEffect, useState } from "react";

export type FlatResult = {
  id: number;
  project: string;
  kind: string;
  locality: string;
  city: string;
  possession: string;
  amenities: string[];
  tower: string;
  flat_no: string;
  bhk: number;
  floor: number;
  facing: string;
  sqft: number;
  price_cr: number;
  parking: number;
  score: number;
};

export type SearchEvent = {
  type: "search";
  query: string;
  count: number;
  results: FlatResult[];
  tags: string[];
  ms: number;
};

export type Turn = { role: "maya" | "caller"; text: string; done?: boolean };

export type Call = {
  id: number;
  channel: string;
  started_at: string;
  ended_at: string | null;
  caller_name: string | null;
  caller_phone: string | null;
  outcome: string;
  summary: string | null;
  turns: number;
  avg_latency_ms: number | null;
  duration_s: number | null;
};

export type Lead = {
  id: number;
  call_id: number | null;
  name: string;
  phone: string | null;
  budget_cr: number | null;
  bhk: number | null;
  locality: string | null;
  notes: string | null;
  status: string;
  created_at: string;
};

export type Handoff = {
  id: number;
  call_id: number | null;
  reason: string;
  caller_name: string | null;
  caller_phone: string | null;
  status: string;
  created_at: string;
  call_summary: string | null;
};

export type Gap = {
  id: number;
  call_id: number | null;
  question: string;
  answer: string | null;
  status: string;
  created_at: string;
};

export async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, {
    ...init,
    headers: { "Content-Type": "application/json", ...(init?.headers || {}) },
  });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      detail = (await res.json()).detail ?? detail;
    } catch {
      /* not JSON */
    }
    throw new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
  }
  return res.json();
}

/** Fetch JSON, optionally re-fetching every `pollMs`. */
export function useApi<T>(path: string | null, pollMs?: number) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    if (!path) return;
    try {
      setData(await api<T>(path));
      setError(null);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  }, [path]);

  useEffect(() => {
    load();
    if (!pollMs) return;
    const t = setInterval(load, pollMs);
    return () => clearInterval(t);
  }, [load, pollMs]);

  return { data, error, loading, reload: load };
}

export const crore = (v: number | null | undefined) => (v == null ? "—" : `₹${Number(v).toFixed(2).replace(/\.?0+$/, "")} Cr`);

export function timeAgo(iso: string) {
  const s = Math.max(0, (Date.now() - new Date(iso).getTime()) / 1000);
  if (s < 60) return "just now";
  if (s < 3600) return `${Math.floor(s / 60)} min ago`;
  if (s < 86400) return `${Math.floor(s / 3600)} h ago`;
  return `${Math.floor(s / 86400)} d ago`;
}

export const dateTime = (iso: string) =>
  new Date(iso).toLocaleString("en-IN", { day: "numeric", month: "short", hour: "numeric", minute: "2-digit" });
