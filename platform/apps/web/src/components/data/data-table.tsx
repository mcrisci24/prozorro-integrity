"use client";

import { ArrowDown, ArrowUp, ChevronLeft, ChevronRight, Download, Search } from "lucide-react";
import Link from "next/link";
import { useMemo, useState, type ReactNode } from "react";
import { cn } from "@/lib/cn";
import { usePrefs } from "@/lib/prefs";

export type Col<R> = {
  key: keyof R & string;
  label: string;
  align?: "left" | "right";
  width?: string;
  render?: (r: R) => ReactNode;
  /** plain value for sorting, filtering and CSV; defaults to r[key] */
  value?: (r: R) => string | number | boolean | null | undefined;
  href?: (r: R) => string | null;
  external?: boolean;
};

function toCsv<R>(rows: R[], cols: Col<R>[]): string {
  const esc = (v: unknown) => {
    const s = v === null || v === undefined ? "" : String(v);
    return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
  };
  const head = cols.map((c) => esc(c.label)).join(",");
  const body = rows.map((r) => cols.map((c) => esc(c.value ? c.value(r) : (r as Record<string, unknown>)[c.key])).join(",")).join("\n");
  return "﻿" + head + "\n" + body;
}

export function DataTable<R extends object>({
  rows,
  cols,
  pageSize = 15,
  filename,
  searchable = true,
  dense,
  initialSort,
  className,
  empty,
}: {
  rows: R[];
  cols: Col<R>[];
  pageSize?: number;
  filename?: string;
  searchable?: boolean;
  dense?: boolean;
  initialSort?: { key: string; dir: "asc" | "desc" };
  className?: string;
  empty?: ReactNode;
}) {
  const { t } = usePrefs();
  const [q, setQ] = useState("");
  const [sort, setSort] = useState(initialSort ?? null);
  const [page, setPage] = useState(0);

  const val = (r: R, c: Col<R>) => (c.value ? c.value(r) : (r as Record<string, unknown>)[c.key]);
  const filtered = useMemo(() => {
    const ql = q.trim().toLowerCase();
    let out = ql ? rows.filter((r) => cols.some((c) => String(val(r, c) ?? "").toLowerCase().includes(ql))) : rows;
    if (sort) {
      const c = cols.find((x) => x.key === sort.key);
      if (c) {
        out = [...out].sort((a, b) => {
          const va = val(a, c);
          const vb = val(b, c);
          if (va === vb) return 0;
          if (va === null || va === undefined) return 1;
          if (vb === null || vb === undefined) return -1;
          const r = typeof va === "number" && typeof vb === "number" ? va - vb : String(va).localeCompare(String(vb));
          return sort.dir === "asc" ? r : -r;
        });
      }
    }
    return out;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [rows, q, sort, cols]);

  const pages = Math.max(1, Math.ceil(filtered.length / pageSize));
  const p = Math.min(page, pages - 1);
  const view = filtered.slice(p * pageSize, (p + 1) * pageSize);

  const download = () => {
    const blob = new Blob([toCsv(filtered, cols)], { type: "text/csv;charset=utf-8" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = filename ?? "table.csv";
    a.click();
    URL.revokeObjectURL(a.href);
  };

  return (
    <div className={cn("min-w-0", className)}>
      {(searchable || filename) && (
        <div className="mb-2.5 flex flex-wrap items-center justify-between gap-2">
          {searchable ? (
            <label className="relative flex min-w-0 flex-1 items-center sm:max-w-xs">
              <Search className="pointer-events-none absolute left-2.5 h-3.5 w-3.5 text-muted" aria-hidden />
              <input
                value={q}
                onChange={(e) => {
                  setQ(e.target.value);
                  setPage(0);
                }}
                placeholder={t("Фільтр рядків", "Filter rows")}
                aria-label={t("Фільтр рядків", "Filter rows")}
                className="h-8 w-full rounded-lg bg-surface-2 pl-8 pr-2 text-[13px] text-ink hairline placeholder:text-muted"
              />
            </label>
          ) : (
            <span />
          )}
          <div className="flex items-center gap-3 text-[12px] text-muted">
            <span className="num">
              {filtered.length.toLocaleString()} {t("рядків", "rows")}
            </span>
            {filename && (
              <button onClick={download} className="inline-flex items-center gap-1 rounded-md px-2 py-1 hover:bg-surface-2 hover:text-ink">
                <Download className="h-3.5 w-3.5" aria-hidden /> CSV
              </button>
            )}
          </div>
        </div>
      )}
      <div className="overflow-x-auto rounded-xl hairline">
        <table className="w-full min-w-max border-collapse text-left text-[13px]">
          <thead className="bg-surface-2">
            <tr>
              {cols.map((c) => {
                const on = sort?.key === c.key;
                return (
                  <th key={c.key} scope="col" aria-sort={on ? (sort?.dir === "asc" ? "ascending" : "descending") : "none"} style={{ width: c.width }} className={cn("px-3 py-2 font-medium text-ink-2", c.align === "right" && "text-right")}>
                    <button
                      onClick={() => setSort({ key: c.key, dir: on && sort?.dir === "desc" ? "asc" : "desc" })}
                      className={cn("inline-flex items-center gap-1 hover:text-ink", c.align === "right" && "flex-row-reverse")}
                    >
                      {c.label}
                      {on && (sort?.dir === "asc" ? <ArrowUp className="h-3 w-3" /> : <ArrowDown className="h-3 w-3" />)}
                    </button>
                  </th>
                );
              })}
            </tr>
          </thead>
          <tbody>
            {view.map((r, i) => (
              <tr key={i} className="border-t border-line transition-colors hover:bg-surface-2/70">
                {cols.map((c) => {
                  const content = c.render ? c.render(r) : String(val(r, c) ?? "–");
                  const href = c.href?.(r);
                  return (
                    <td key={c.key} className={cn("max-w-[22rem] truncate px-3 text-ink", dense ? "py-1.5" : "py-2", c.align === "right" && "num text-right")}>
                      {href ? (
                        c.external ? (
                          <a href={href} target="_blank" rel="noreferrer noopener" className="text-s1 hover:underline">
                            {content}
                          </a>
                        ) : (
                          <Link href={href} className="text-s1 hover:underline">
                            {content}
                          </Link>
                        )
                      ) : (
                        content
                      )}
                    </td>
                  );
                })}
              </tr>
            ))}
            {!view.length && (
              <tr>
                <td colSpan={cols.length} className="px-3 py-6 text-center text-muted">
                  {empty ?? t("Немає рядків", "No rows")}
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
      {pages > 1 && (
        <div className="mt-2 flex items-center justify-end gap-2 text-[12px] text-muted">
          <button aria-label="previous page" disabled={p === 0} onClick={() => setPage(p - 1)} className="rounded-md p-1 hover:bg-surface-2 disabled:opacity-30">
            <ChevronLeft className="h-4 w-4" />
          </button>
          <span className="num">
            {p + 1} / {pages}
          </span>
          <button aria-label="next page" disabled={p >= pages - 1} onClick={() => setPage(p + 1)} className="rounded-md p-1 hover:bg-surface-2 disabled:opacity-30">
            <ChevronRight className="h-4 w-4" />
          </button>
        </div>
      )}
    </div>
  );
}
