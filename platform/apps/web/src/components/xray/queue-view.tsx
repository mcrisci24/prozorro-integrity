"use client";

import { ScanSearch } from "lucide-react";
import { useRouter } from "next/navigation";
import { useCallback, useMemo, useState } from "react";
import { axis, base, EChart, type Tokens } from "@/components/charts/echart";
import { DataTable } from "@/components/data/data-table";
import { Reveal, Stagger, Swap } from "@/components/motion/reveal";
import { Button, ErrorState, Field, Input, Kpi, Loading, PageHeader, Panel, Range, Segmented, Select, Toolbar, Why } from "@/components/ui/primitives";
import { useApi } from "@/lib/api";
import { date, num, pct, uahShort } from "@/lib/format";
import { INDUSTRIES } from "@/lib/industries";
import { usePrefs } from "@/lib/prefs";

type Row = { tid: string; lot_id: string; d: string; buyer: string; region: string; cpv: string; nb: number; winner: string; winner_name: string; w: number; m: number; cheapest_name: string; gap: number; prem: number; buyer_short: string; winner_short: string; cheapest_short: string };
type Queue = { anchor: string; totals: { lots: number; lost: number; gap: number }; rows: Row[] };

function quantile(xs: number[], q: number) {
  if (!xs.length) return 0;
  const s = [...xs].sort((a, b) => a - b);
  const i = (s.length - 1) * q;
  const lo = Math.floor(i);
  return s[lo] + (s[Math.min(lo + 1, s.length - 1)] - s[lo]) * (i - lo);
}

export function QueueView() {
  const { t, locale } = usePrefs();
  const router = useRouter();
  const [days, setDays] = useState(60);
  const [ind, setInd] = useState("all");
  const [tid, setTid] = useState("");
  const [line, setLine] = useState<number | null>(null);
  const q = useApi<Queue>("/xray/queue", { days, industry: ind });
  const rows = useMemo(() => q.data?.rows ?? [], [q.data]);
  const maxK = Math.max(10, Math.round(quantile(rows.map((r) => r.gap), 0.95) / 1e3));
  const defK = Math.max(1, Math.round(quantile(rows.map((r) => r.gap), 0.5) / 1e3));
  const k = line ?? defK;
  const over = rows.filter((r) => r.gap >= k * 1e3);

  const option = useCallback(
    (tk: Tokens) => {
      const pts = (flag: boolean) =>
        rows.filter((r) => r.gap >= k * 1e3 === flag).map((r) => ({ value: [r.d, r.gap], r }));
      const tip = (p: { data: { r: Row } }) => {
        const r = p.data.r;
        return `${r.buyer_short}<br/>${t("переможець", "winner")}: ${r.winner_short}<br/>${t("найдешевша", "cheapest")}: ${r.cheapest_short}<br/>+${num(r.gap, locale)} ₴ (+${num(r.prem * 100, locale, 1)}%) · ${r.nb} ${t("учасників", "bidders")}`;
      };
      const size = (v: unknown, p: { data: { r: Row } }) => Math.min(26, Math.max(8, 6 + 3 * p.data.r.nb));
      return {
        ...base(tk),
        grid: { left: 8, right: 16, top: 34, bottom: 8, containLabel: true },
        tooltip: { ...(base(tk).tooltip as object), trigger: "item", formatter: tip },
        legend: { ...(base(tk).legend as object), data: [t("нижче порогу", "below the line"), t("варто перевірити", "look into")] },
        xAxis: { type: "time", ...axis(tk, { splitLine: { show: false } }) },
        yAxis: { type: "log", ...axis(tk), name: t("переможна ціна мінус найдешевша, ₴", "winning price minus cheapest, ₴"), nameTextStyle: { color: tk.muted, align: "left" } },
        series: [
          { name: t("нижче порогу", "below the line"), type: "scatter", data: pts(false), symbolSize: size, itemStyle: { color: tk.lineStrong, opacity: 0.85, borderColor: tk.surface, borderWidth: 1 } },
          {
            name: t("варто перевірити", "look into"),
            type: "scatter",
            data: pts(true),
            symbolSize: size,
            itemStyle: { color: tk.s2, opacity: 0.9, borderColor: tk.surface, borderWidth: 1 },
            markLine: { silent: true, symbol: "none", lineStyle: { color: tk.s2, type: "dashed", width: 1 }, data: [{ yAxis: Math.max(1, k * 1e3) }], label: { show: false } },
          },
        ],
      };
    },
    [rows, k, t, locale],
  );

  const open = () => {
    const m = tid.toLowerCase().match(/[0-9a-f]{32}/);
    if (m) router.push(`/xray/${m[0]}`);
  };
  const bad = tid.length > 0 && !/[0-9a-f]{32}/i.test(tid);

  return (
    <div>
      <PageHeader
        eyebrow={t("Розслідування · 10", "Investigate · 10")}
        title={t("Рентген тендера", "Tender X-ray")}
        lede={t(
          "Усі перевірки консолі разом на одному тендері: ціни, зв'язки між учасниками, історія АМКУ, наступники, фаворитизм, пріоритет перевірки та моніторинг ДАСУ.",
          "Every check in the console, run together on one tender: prices, links between the bidders, AMCU history, successor firms, favoritism, review priority and the DASU monitoring result.",
        )}
      />
      <Reveal>
        <div className="mb-6 rounded-3xl bg-surface p-5 hairline shadow-1 sm:p-6">
          <label htmlFor="tid" className="mb-2 block text-[13px] font-medium text-ink-2">
            {t("ID тендера (32 символи з адреси API Prozorro)", "Tender ID (the 32-character id in the Prozorro API address)")}
          </label>
          <div className="flex flex-col gap-2 sm:flex-row">
            <Input
              id="tid"
              value={tid}
              onChange={(e) => setTid(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && open()}
              placeholder="public-api.prozorro.gov.ua/api/2.5/tenders/…"
              className="h-11 font-mono text-[13px]"
              aria-invalid={bad}
            />
            <Button variant="primary" size="lg" onClick={open} disabled={!/[0-9a-f]{32}/i.test(tid)}>
              <ScanSearch className="h-4 w-4" /> {t("Рентген", "Run X-ray")}
            </Button>
          </div>
          {bad && <p className="mt-2 text-[12.5px] text-crit-ink">{t("Потрібен 32-символьний ID.", "Needs the 32-character id.")}</p>}
        </div>
      </Reveal>

      <h2 className="mb-3 font-serif text-[22px] font-semibold text-ink">{t("Черга: лоти, де найдешевша пропозиція програла", "Queue: lots where the cheapest bid lost")}</h2>
      <Toolbar>
        <Field label={t("За останні днів", "Last days")}>
          <Segmented label="days" value={days} onChange={setDays} options={[30, 60, 90, 180].map((d) => ({ value: d, label: String(d) }))} />
        </Field>
        <Field label={t("Галузь", "Industry")} className="min-w-56">
          <Select value={ind} onChange={(e) => setInd(e.target.value)}>
            {INDUSTRIES.map((i) => <option key={i.key} value={i.key}>{locale === "uk" ? i.uk : i.en}</option>)}
          </Select>
        </Field>
      </Toolbar>
      {q.error && <ErrorState error={q.error} />}
      {q.isLoading && <Loading label={t("Шукаємо лоти…", "Finding lots…")} />}
      {q.data && (
        <Swap k={`${days}-${ind}`}>
          <Stagger className="mb-5 grid grid-cols-1 gap-3 md:grid-cols-3">
            <Kpi value={num(q.data.totals.lost, locale)} compare={`/ ${num(q.data.totals.lots, locale)}`} label={t("лотів, де переміг не найдешевший", "lots won by a bid that was not the cheapest")} sub={t("лише лоти з цінами всіх учасників", "only lots with every bid priced")} source="live" />
            <Kpi value={uahShort(q.data.totals.gap, locale)} label={t("різниця з найдешевшою пропозицією", "difference to the cheapest bid")} sub={t("не збиток і не крадіжка: часто дешевшу відхилено законно", "not a loss or theft: the cheaper bid is often lawfully rejected")} source="live" />
            <Kpi value={locale === "uk" ? "6,4%" : "6.4%"} label={t("завершених перевірок з цією ознакою виявили незаконне відхилення", "of concluded audits with this sign found an unlawful rejection")} sub={t("проти 0,07% без неї · ДАСУ, перевірки 2020–24 рр.", "vs 0.07% without · DASU, 2020-24 audits")} source="research" />
          </Stagger>
          <Panel
            title={t("400 найбільших різниць", "The 400 largest gaps")}
            subtitle={t("Розмір точки = кількість учасників. Натисніть точку, щоб відкрити рентген.", "Dot size = number of bidders. Click a dot to open its X-ray.")}
          >
            <div className="mb-3 max-w-xl">
              <Field label={t("«Будь-яка точка, більша за цю, варта перевірки»: поріг, тис. ₴", "'Any dot bigger than this, look into': threshold, thousand ₴")}>
                <Range label="threshold" min={0} max={maxK} value={Math.min(k, maxK)} onChange={setLine} format={(v) => `${num(v, locale)}k`} />
              </Field>
            </div>
            <EChart
              option={option}
              height={400}
              label={t("Розсіювання лотів за різницею з найдешевшою", "Scatter of lots by gap to the cheapest bid")}
              onEvent={{ name: "click", handler: (p) => router.push(`/xray/${(p as { data: { r: Row } }).data.r.tid}`) }}
            />
            <Why className="mt-3">
              {t(
                `${over.length} з ${rows.length} найбільших лотів вище порогу. Ранжування за сумою показує, де більше грошей, а не де ймовірніше порушення: усередині черги ні сума, ні модель переможця не відрізняють знахідки ДАСУ (AUC 0,47 і 0,53).`,
                `${over.length} of the ${rows.length} largest lots are above the line. Ranking by amount shows where the money is, not where a violation is likelier: within the queue neither the amount nor the winner model separates DASU findings (AUC 0.47 and 0.53).`,
              )}
            </Why>
          </Panel>
          <Reveal className="mt-5">
            <Panel title={t("Відкрити тендер із черги", "Open a tender from the queue")}>
              <DataTable
                rows={over.slice(0, 200)}
                filename="xray_queue.csv"
                initialSort={{ key: "gap", dir: "desc" }}
                cols={[
                  { key: "d", label: t("Дата", "Date"), render: (r) => date(r.d, locale) },
                  { key: "buyer", label: t("Замовник", "Buyer"), href: (r) => `/xray/${r.tid}` },
                  { key: "winner_name", label: t("Переможець", "Winner") },
                  { key: "cheapest_name", label: t("Найдешевша", "Cheapest") },
                  { key: "nb", label: t("Учасн.", "Bidders"), align: "right" },
                  { key: "gap", label: t("Різниця, ₴", "Gap, ₴"), align: "right", render: (r) => num(r.gap, locale) },
                  { key: "prem", label: t("Надбавка", "Premium"), align: "right", render: (r) => pct(r.prem, locale, 1) },
                ]}
              />
            </Panel>
          </Reveal>
        </Swap>
      )}
    </div>
  );
}
