"use client";

import { Upload } from "lucide-react";
import { useQuery } from "@tanstack/react-query";
import { useCallback, useEffect, useState } from "react";
import { axis, base, EChart, type Tokens } from "@/components/charts/echart";
import { DataTable } from "@/components/data/data-table";
import { Reveal } from "@/components/motion/reveal";
import { Button, ErrorState, Field, Kpi, Loading, PageHeader, Panel, Select, Why } from "@/components/ui/primitives";
import { api, ApiError, useApi } from "@/lib/api";
import { cn } from "@/lib/cn";
import { num, pct } from "@/lib/format";
import { usePrefs } from "@/lib/prefs";

type Series = { series: { q: string; share: number; n: number }[]; sample: string };
type Suggest = { codes: { code: string; score: number }[]; top: string; terms: string[]; segments: { t: string; k: number }[] };
type Job = { id: string; status: string; rows: number; n?: number; n_any?: number; counts?: { code: string; n: number }[]; preview?: Record<string, string | number>[]; error?: string };

export function DasuView() {
  const { t, locale } = usePrefs();
  const s = useApi<Series>("/dasu/coding-series");
  const backlog = useApi<{ rows: number }>("/dasu/backlog");
  const [text, setText] = useState<string | null>(null);
  const [submitted, setSubmitted] = useState<string | null>(null);
  const [err, setErr] = useState<ApiError | null>(null);
  const [file, setFile] = useState<File | null>(null);
  const [cols, setCols] = useState<string[]>([]);
  const [col, setCol] = useState("");
  const [job, setJob] = useState<Job | null>(null);

  const value = text ?? s.data?.sample ?? "";
  // the suggestion is a query keyed on the submitted text; the sample is suggested on arrival
  const query = (submitted ?? s.data?.sample ?? "").trim();
  const sq = useQuery<Suggest, ApiError>({
    queryKey: ["/dasu/suggest", query],
    queryFn: () => api<Suggest>("/dasu/suggest", { method: "POST", json: { text: query } }),
    enabled: query.length > 0,
    staleTime: Infinity,
    retry: false,
  });
  const sug = sq.data ?? null;
  const busy = sq.isFetching;
  const run = (txt: string) => setSubmitted(txt);

  useEffect(() => {
    if (!job || job.status === "done" || job.status === "failed") return;
    const h = setInterval(async () => setJob(await api<Job>(`/dasu/batch/${job.id}`)), 1500);
    return () => clearInterval(h);
  }, [job]);

  const startBatch = async () => {
    const fd = new FormData();
    if (file) {
      fd.append("file", file);
      fd.append("text_col", col);
    }
    const res = await fetch("/api/v1/dasu/batch", { method: "POST", body: fd, credentials: "same-origin" });
    const j = await res.json();
    if (!res.ok) setErr(new ApiError(res.status, j.detail));
    else setJob(j);
  };

  const onFile = async (f: File | null) => {
    setFile(f);
    if (!f) return setCols([]);
    const head = (await f.slice(0, 64 * 1024).text()).split(/\r?\n/)[0].replace(/^﻿/, "");
    const cs = head.split(",").map((c) => c.replace(/^"|"$/g, ""));
    setCols(cs);
    setCol(cs[0] ?? "");
  };

  const seriesOpt = useCallback(
    (tk: Tokens) => {
      const d = s.data?.series ?? [];
      const last = d[d.length - 1];
      return {
        ...base(tk),
        grid: { left: 8, right: 16, top: 16, bottom: 8, containLabel: true },
        tooltip: { ...(base(tk).tooltip as object), trigger: "axis", formatter: (p: { dataIndex: number }[]) => { const r = d[p[0].dataIndex]; return `${r.q.slice(0, 7)}: ${pct(r.share, locale)} ${t("закодовано", "coded")} (${num(r.n, locale)})`; } },
        xAxis: { type: "time", ...axis(tk, { splitLine: { show: false } }) },
        yAxis: { type: "value", max: 1.05, ...axis(tk), axisLabel: { color: tk.muted, formatter: (v: number) => pct(v, locale) } },
        series: [
          {
            type: "line",
            data: d.map((r) => [r.q, r.share]),
            lineStyle: { color: tk.s1, width: 2 },
            itemStyle: { color: tk.s1, borderColor: tk.surface, borderWidth: 2 },
            symbolSize: 8,
            markPoint: last ? { symbol: "pin", symbolSize: 0, label: { show: true, formatter: t("коди зникли", "codes vanish"), color: tk.crit, offset: [-40, -24] }, data: [{ coord: [last.q, last.share] }] } : undefined,
          },
        ],
      };
    },
    [s.data, t, locale],
  );

  const sugOpt = useCallback(
    (tk: Tokens) => {
      const c = sug?.codes ?? [];
      return {
        ...base(tk),
        grid: { left: 8, right: 40, top: 8, bottom: 28, containLabel: true },
        tooltip: { ...(base(tk).tooltip as object), trigger: "item", formatter: (p: { name: string; value: number }) => `${p.name}: ${num(p.value, locale, 2)}` },
        xAxis: { type: "value", max: 1.12, ...axis(tk), name: t("відповідність тексту коду (не ймовірність корупції)", "text-to-code match (not a corruption probability)"), nameLocation: "middle", nameGap: 24 },
        yAxis: { type: "category", inverse: true, data: c.map((x) => x.code), ...axis(tk, { splitLine: { show: false } }), axisLabel: { color: tk.ink2, fontSize: 11 } },
        series: [{ type: "bar", barMaxWidth: 16, data: c.map((x, i) => ({ value: x.score, itemStyle: { color: i === 0 ? tk.s1 : "#256abf", borderRadius: [0, 4, 4, 0] } })), label: { show: true, position: "right", color: tk.ink2, formatter: (p: { value: number }) => num(p.value, locale, 2) } }],
      };
    },
    [sug, t, locale],
  );

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow={t("Нагляд · 4", "Enforcement · 4")}
        title={t("Помічник кодування висновків ДАСУ", "A coding assistant for DASU conclusions")}
        lede={t(
          "Наприкінці 2024 частка закодованих висновків впала з 81% до 3%, потім до нуля. Модель повертає код 87% із 10 736 незакодованих висновків (micro F1 0,836 на новіших документах).",
          "At the end of 2024 the share of coded conclusions fell from 81% to 3%, then to zero. The model restores a code to 87% of the 10,736 uncoded conclusions (micro F1 0.836 on later documents).",
        )}
      />
      <div className="grid grid-cols-1 gap-5 xl:grid-cols-[1fr_1.35fr]">
        <Reveal>
          <Panel title={t("Висновки з кодом порушення, за кварталами", "Conclusions with a violation code, by quarter")}>
            {s.data ? <EChart option={seriesOpt} height={360} label={t("Частка закодованих висновків", "Share of coded conclusions")} /> : s.error ? <ErrorState error={s.error} /> : <Loading label={t("Читаємо висновки ДАСУ…", "Reading DASU conclusions…")} />}
          </Panel>
        </Reveal>
        <Reveal delay={0.05}>
          <Panel title={t("Текст висновку", "Conclusion text")} subtitle={t("Аудитор підтверджує код. Словник 2018 року не має кодів для 6 з 14 типів порушень.", "The auditor confirms the code. The 2018 dictionary has no code for 6 of 14 violation types.")}>
            <textarea
              value={value}
              onChange={(e) => setText(e.target.value)}
              rows={5}
              className="w-full rounded-xl bg-surface-2 p-3 text-[14px] leading-relaxed text-ink hairline"
              aria-label={t("Текст висновку", "Conclusion text")}
            />
            <div className="mt-2 flex items-center gap-2">
              <Button variant="primary" onClick={() => run(value)} loading={busy}>{t("Запропонувати коди", "Suggest codes")}</Button>
              {busy && <span className="text-[12.5px] text-muted">{t("Перше використання: модель навчається (≈40 с)…", "First use: training the model (≈40 s)…")}</span>}
            </div>
            {(err ?? sq.error) && <ErrorState error={err ?? sq.error} className="mt-3" />}
            {sug && (
              <div className="mt-4 space-y-3">
                <EChart option={sugOpt} height={250} label={t("Запропоновані коди", "Suggested codes")} />
                <div className="text-[13px] font-medium text-ink">
                  {t("Слова, що підказують", "Words behind the suggestion")} <code className="rounded bg-surface-2 px-1.5 py-0.5 font-mono text-[12px]">{sug.top}</code>
                </div>
                <p className="rounded-xl bg-surface-2 p-3 text-[14px] leading-7 text-ink-2 hairline">
                  {sug.segments.map((g, i) =>
                    g.k ? (
                      <mark key={i} className={cn("rounded px-0.5 text-ink", g.k === 1 ? "bg-[color-mix(in_oklab,var(--s1)_45%,transparent)]" : "bg-[color-mix(in_oklab,var(--s1)_22%,transparent)]")}>
                        {g.t}
                      </mark>
                    ) : (
                      <span key={i}>{g.t}</span>
                    ),
                  )}
                </p>
              </div>
            )}
          </Panel>
        </Reveal>
      </div>

      <Reveal>
        <Panel
          title={t("Закодувати пакет висновків", "Code a batch of conclusions")}
          subtitle={t(
            "Без завантаження інструмент кодує всі висновки ДАСУ без коду порушення. Поріг 0,5, як у перевірці: точність 77,7%, повнота 86,5% на новіших висновках.",
            "With no upload, the tool codes every DASU conclusion that has no violation code. Threshold 0.5, as tested: precision 77.7%, recall 86.5% on later conclusions.",
          )}
        >
          <div className="flex flex-wrap items-end gap-3">
            <Field label={t("CSV з текстами висновків (необов'язково)", "CSV of conclusion texts (optional)")}>
              <label className="inline-flex h-9 cursor-pointer items-center gap-2 rounded-lg bg-surface px-3 text-sm hairline hover:bg-surface-2">
                <Upload className="h-4 w-4" /> {file ? file.name : t("Обрати файл", "Choose a file")}
                <input type="file" accept=".csv" className="sr-only" onChange={(e) => onFile(e.target.files?.[0] ?? null)} />
              </label>
            </Field>
            {cols.length > 0 && (
              <Field label={t("Стовпець з текстом", "Text column")} className="min-w-48">
                <Select value={col} onChange={(e) => setCol(e.target.value)}>
                  {cols.map((c) => <option key={c}>{c}</option>)}
                </Select>
              </Field>
            )}
            <Button variant="primary" onClick={startBatch} loading={!!job && job.status !== "done" && job.status !== "failed"}>
              {t("Закодувати", "Code them")} {!file && backlog.data ? `(${num(backlog.data.rows, locale)})` : ""}
            </Button>
          </div>
          {job && (
            <div className="mt-4 space-y-3">
              <p className="text-[13px] text-ink-2">
                {t("Стан", "Status")}: <b>{job.status}</b> · {num(job.rows, locale)} {t("висновків", "conclusions")}
                {job.error && <span className="text-crit-ink"> · {job.error}</span>}
              </p>
              {job.status === "done" && (
                <>
                  <div className="grid grid-cols-1 gap-3 md:grid-cols-[1fr_2fr]">
                    <Kpi value={num(job.n_any ?? 0, locale)} compare={`/ ${num(job.n ?? 0, locale)}`} label={t("отримали хоча б один код", "got at least one code")} sub={t("решта: жоден код не досяг 0,5", "the rest: no code reached 0.5")} source="live" />
                    <DataTable rows={job.counts ?? []} searchable={false} pageSize={12} cols={[{ key: "code", label: t("Код", "Code") }, { key: "n", label: t("Висновків", "Conclusions"), align: "right" }]} />
                  </div>
                  <a href={`/api/v1/dasu/batch/${job.id}/download`} className="inline-flex items-center gap-1 text-[13px] text-s1 hover:underline">
                    {t("Завантажити всі коди (CSV)", "Download every code (CSV)")}
                  </a>
                  <DataTable rows={job.preview ?? []} cols={Object.keys(job.preview?.[0] ?? {}).slice(0, 7).map((k) => ({ key: k, label: k }))} />
                </>
              )}
            </div>
          )}
          <Why className="mt-4">{t("Пропозиції для аудитора, не висновок. Оцінка = відповідність тексту коду, не ймовірність корупції.", "Suggestions for an auditor, not findings. The score is a text-to-code match, not a corruption probability.")}</Why>
        </Panel>
      </Reveal>
    </div>
  );
}
