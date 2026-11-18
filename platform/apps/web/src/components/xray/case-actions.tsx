"use client";

import { Bookmark, Check, Download, Eye, Link as LinkIcon } from "lucide-react";
import { useState } from "react";
import { Button } from "@/components/ui/primitives";
import { api, ApiError } from "@/lib/api";
import { usePrefs } from "@/lib/prefs";

type Kind = "tender" | "company" | "buyer" | "pair";

/** Save as an investigation, put on a watchlist, export the evidence, copy a link. Shared by every investigation page. */
export function CaseActions({
  kind,
  refId,
  title,
  snapshot,
  exportPath,
}: {
  kind: Kind;
  refId: string;
  title: string;
  snapshot?: Record<string, unknown>;
  exportPath?: string;
}) {
  const { t, locale, en } = usePrefs();
  const [msg, setMsg] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const done = (m: string) => {
    setMsg(m);
    setTimeout(() => setMsg(null), 3500);
  };
  const fail = (e: unknown) => done(e instanceof ApiError ? e.detail : String(e));

  const save = async () => {
    setBusy("save");
    try {
      await api("/workspace/investigations", { method: "POST", json: { kind, ref: refId, title, snapshot } });
      done(t("Збережено в робочому просторі", "Saved to the workspace"));
    } catch (e) {
      fail(e);
    } finally {
      setBusy(null);
    }
  };

  const watch = async () => {
    setBusy("watch");
    try {
      const lists = await api<{ id: number; name: string; items: { kind: string; ref: string }[] }[]>("/workspace/watchlists");
      const on = lists.find((w) => w.items.some((i) => i.kind === kind && i.ref === refId));
      if (on) {
        done(t(`Уже в списку «${on.name}»`, `Already on '${on.name}'`));
        return;
      }
      const wl = lists[0] ?? (await api<{ id: number }>("/workspace/watchlists", { method: "POST", json: { name: t("Мій список", "My watchlist") } }));
      await api(`/workspace/watchlists/${wl.id}/items`, { method: "POST", json: { kind, ref: refId, label: title.slice(0, 280) } });
      done(t("Додано до списку спостереження", "Added to the watchlist"));
    } catch (e) {
      fail(e);
    } finally {
      setBusy(null);
    }
  };

  const exportIt = async (fmt: "html" | "md") => {
    if (!exportPath) return;
    setBusy("export");
    try {
      const res = await fetch(`/api/v1${exportPath}?fmt=${fmt}&lang=${locale}${en ? "&en=true" : ""}`, { credentials: "same-origin" });
      if (!res.ok) {
        const j = await res.json().catch(() => ({ detail: res.statusText }));
        throw new ApiError(res.status, j.detail);
      }
      const blob = await res.blob();
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = `${kind}_${refId}.${fmt}`;
      a.click();
      URL.revokeObjectURL(a.href);
      done(t("Звіт завантажено", "Report downloaded"));
    } catch (e) {
      fail(e);
    } finally {
      setBusy(null);
    }
  };

  const copy = async () => {
    await navigator.clipboard?.writeText(window.location.href);
    done(t("Посилання скопійовано", "Link copied"));
  };

  return (
    <div className="flex flex-wrap items-center gap-2">
      <Button onClick={save} loading={busy === "save"} variant="primary">
        <Bookmark className="h-4 w-4" aria-hidden /> {t("Зберегти справу", "Save case")}
      </Button>
      <Button onClick={watch} loading={busy === "watch"}>
        <Eye className="h-4 w-4" aria-hidden /> {t("Стежити", "Watch")}
      </Button>
      {exportPath && (
        <Button onClick={() => exportIt("html")} loading={busy === "export"}>
          <Download className="h-4 w-4" aria-hidden /> {t("Звіт", "Report")}
        </Button>
      )}
      <Button onClick={copy} variant="ghost" size="icon" aria-label={t("Копіювати посилання", "Copy link")}>
        <LinkIcon className="h-4 w-4" />
      </Button>
      <span role="status" aria-live="polite" className="text-[12.5px] text-ink-2">
        {msg && (
          <span className="inline-flex items-center gap-1">
            <Check className="h-3.5 w-3.5 text-good-ink" aria-hidden /> {msg}
          </span>
        )}
      </span>
    </div>
  );
}
