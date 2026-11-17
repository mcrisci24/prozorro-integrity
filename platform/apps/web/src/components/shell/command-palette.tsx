"use client";

import { Building2, CornerDownLeft, Landmark, Loader2, ScanSearch, Search, User } from "lucide-react";
import { Dialog } from "radix-ui";
import { useRouter } from "next/navigation";
import { useEffect, useMemo, useState } from "react";
import { useApi } from "@/lib/api";
import { cn } from "@/lib/cn";
import { usePrefs } from "@/lib/prefs";
import { ALL_ITEMS } from "./nav";

type Hit = { kind: "tender" | "company" | "buyer" | "person"; ref: string; label: string; detail: string; found: boolean };

export function hrefFor(h: { kind: string; ref: string }): string {
  if (h.kind === "tender") return `/xray/${h.ref}`;
  if (h.kind === "company") return `/company/${h.ref}`;
  if (h.kind === "buyer") return `/buyer/${h.ref}`;
  return `/registers?q=${encodeURIComponent(h.ref)}`;
}

const ICON = { tender: ScanSearch, company: Building2, buyer: Landmark, person: User };

export function CommandPalette({ open, onOpenChange }: { open: boolean; onOpenChange: (v: boolean) => void }) {
  const { t, locale } = usePrefs();
  const router = useRouter();
  const [q, setQ] = useState("");
  const [dq, setDq] = useState("");
  const [sel, setSel] = useState(0);

  useEffect(() => {
    const h = setTimeout(() => setDq(q.trim()), 250);
    return () => clearTimeout(h);
  }, [q]);

  const search = useApi<{ results: Hit[] }>(dq.length >= 3 || /^\d{8}/.test(dq) ? "/search" : null, { q: dq });
  const pages = useMemo(
    () =>
      ALL_ITEMS.filter((i) => !q || (locale === "uk" ? i.uk : i.en).toLowerCase().includes(q.toLowerCase())).map((i) => ({
        kind: "page" as const,
        href: i.href,
        label: locale === "uk" ? i.uk : i.en,
        icon: i.icon,
      })),
    [q, locale],
  );
  const hits = (search.data?.results ?? []).filter((h) => h.found);
  const items = [
    ...hits.map((h) => ({ key: `${h.kind}:${h.ref}`, href: hrefFor(h), label: h.label, detail: h.detail, Icon: ICON[h.kind] })),
    ...pages.map((p) => ({ key: p.href, href: p.href, label: p.label, detail: t("розділ", "section"), Icon: p.icon })),
  ];

  const go = (href: string) => {
    onOpenChange(false);
    setQ("");
    router.push(href);
  };

  return (
    <Dialog.Root open={open} onOpenChange={onOpenChange}>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-50 bg-black/40 backdrop-blur-[2px] data-[state=open]:animate-in" />
        <Dialog.Content
          className="fixed left-1/2 top-[12vh] z-50 w-[min(640px,calc(100vw-32px))] -translate-x-1/2 overflow-hidden rounded-2xl bg-surface shadow-2 hairline"
          onKeyDown={(e) => {
            if (e.key === "ArrowDown") {
              e.preventDefault();
              setSel((s) => Math.min(s + 1, items.length - 1));
            } else if (e.key === "ArrowUp") {
              e.preventDefault();
              setSel((s) => Math.max(s - 1, 0));
            } else if (e.key === "Enter" && items[sel]) {
              e.preventDefault();
              go(items[sel].href);
            }
          }}
        >
          <Dialog.Title className="sr-only">{t("Пошук", "Search")}</Dialog.Title>
          <Dialog.Description className="sr-only">
            {t("ID тендера, ЄДРПОУ, назва компанії, замовника або ПІБ", "Tender id, EDRPOU, company or buyer name, or a person's name")}
          </Dialog.Description>
          <div className="flex items-center gap-3 border-b border-line px-4">
            <Search className="h-4 w-4 text-muted" aria-hidden />
            <input
              autoFocus
              value={q}
              onChange={(e) => {
                setQ(e.target.value);
                setSel(0);
              }}
              placeholder={t("ID тендера, ЄДРПОУ, назва або ПІБ…", "Tender id, EDRPOU, name or person…")}
              className="h-14 w-full bg-transparent text-[15px] text-ink outline-none placeholder:text-muted"
              aria-label={t("Пошук", "Search")}
            />
            {search.isFetching && <Loader2 className="h-4 w-4 animate-spin text-muted" aria-hidden />}
          </div>
          <ul className="max-h-[56vh] overflow-y-auto p-2" role="listbox">
            {items.map((it, i) => (
              <li key={it.key} role="option" aria-selected={i === sel}>
                <button
                  onMouseEnter={() => setSel(i)}
                  onClick={() => go(it.href)}
                  className={cn("flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-left", i === sel ? "bg-surface-2" : "")}
                >
                  <it.Icon className="h-4 w-4 shrink-0 text-ink-2" aria-hidden />
                  <span className="min-w-0 flex-1">
                    <span className="block truncate text-[14px] text-ink">{it.label}</span>
                    <span className="block truncate text-[12px] text-muted">{it.detail}</span>
                  </span>
                  {i === sel && <CornerDownLeft className="h-3.5 w-3.5 text-muted" aria-hidden />}
                </button>
              </li>
            ))}
            {dq && !search.isFetching && !hits.length && dq.length >= 3 && (
              <li className="px-3 py-3 text-[13px] text-muted">{t("Нічого не знайдено в даних.", "Nothing found in the data.")}</li>
            )}
          </ul>
          <div className="flex items-center justify-between border-t border-line px-4 py-2 text-[11px] text-muted">
            <span>{t("↑↓ вибір · Enter відкрити · Esc закрити", "↑↓ select · Enter open · Esc close")}</span>
            <span>{t("32-символьний ID відкриває рентген", "a 32-character id opens the X-ray")}</span>
          </div>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
