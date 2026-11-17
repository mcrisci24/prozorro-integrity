"use client";

import { keepPreviousData, useMutation, useQuery, useQueryClient, type UseQueryOptions } from "@tanstack/react-query";
import { usePrefs } from "./prefs";

export class ApiError extends Error {
  constructor(
    public status: number,
    public detail: string,
    public remedy?: string,
  ) {
    super(detail);
  }
}

type Params = Record<string, string | number | boolean | undefined | null>;

export function qs(params?: Params): string {
  if (!params) return "";
  const u = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) if (v !== undefined && v !== null && v !== "") u.set(k, String(v));
  const s = u.toString();
  return s ? `?${s}` : "";
}

export async function api<T>(path: string, init?: RequestInit & { params?: Params; json?: unknown }): Promise<T> {
  const { params, json, ...rest } = init ?? {};
  const res = await fetch(`/api/v1${path}${qs(params)}`, {
    credentials: "same-origin",
    ...rest,
    headers: { ...(json !== undefined ? { "content-type": "application/json" } : {}), ...(rest.headers ?? {}) },
    body: json !== undefined ? JSON.stringify(json) : rest.body,
  });
  if (!res.ok) {
    let detail = res.statusText;
    let remedy: string | undefined;
    try {
      const j = await res.json();
      detail = typeof j.detail === "string" ? j.detail : JSON.stringify(j.detail);
      remedy = j.remedy;
    } catch {
      /* not JSON */
    }
    if (res.status === 401 && typeof window !== "undefined" && !window.location.pathname.startsWith("/login")) {
      const next = encodeURIComponent(window.location.pathname + window.location.search);
      // outside React (any fetch can hit an expired session), so a full navigation is intended here
      // eslint-disable-next-line @next/next/no-location-assign-relative-destination
      window.location.assign(`/login?next=${next}`);
    }
    throw new ApiError(res.status, detail, remedy);
  }
  const ct = res.headers.get("content-type") ?? "";
  return (ct.includes("json") ? res.json() : res.text()) as Promise<T>;
}

/** GET with React Query; adds the English-data switch so every name the API returns follows the viewer. */
export function useApi<T>(
  path: string | null,
  params?: Params,
  opts?: Omit<UseQueryOptions<T, ApiError>, "queryKey" | "queryFn">,
) {
  const { en } = usePrefs();
  const p = { ...(params ?? {}), en: en ? "true" : undefined };
  return useQuery<T, ApiError>({
    queryKey: [path, p],
    queryFn: () => api<T>(path as string, { params: p }),
    enabled: path !== null && (opts?.enabled ?? true),
    placeholderData: keepPreviousData,
    staleTime: 5 * 60_000,
    retry: (n, e) => n < 1 && !(e instanceof ApiError && e.status < 500),
    ...opts,
  });
}

export function useApiMutation<TIn, TOut>(method: "POST" | "PATCH" | "DELETE", path: (v: TIn) => string, invalidate?: string[]) {
  const qc = useQueryClient();
  return useMutation<TOut, ApiError, TIn>({
    mutationFn: (v: TIn) => api<TOut>(path(v), { method, json: method === "DELETE" ? undefined : v }),
    onSuccess: () => invalidate?.forEach((k) => qc.invalidateQueries({ queryKey: [k] })),
  });
}

export type Me = {
  id: number;
  email: string;
  name: string;
  role: string;
  personal_data: boolean;
  org: { id: number; name: string; plan: string; role: string } | null;
  orgs: { id: number; name: string; plan: string; role: string }[];
  plan: { name: string; exports: boolean; api_access: boolean; personal_data: boolean } | null;
};

export function useMe() {
  return useQuery<Me, ApiError>({
    queryKey: ["/auth/me"],
    queryFn: () => api<Me>("/auth/me"),
    staleTime: 60_000,
    retry: false,
  });
}
