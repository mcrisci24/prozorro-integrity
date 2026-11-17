"use client";

import { ArrowRight, ScanSearch } from "lucide-react";
import { motion } from "motion/react";
import dynamic from "next/dynamic";
import { useCallback } from "react";
import { axis, base, EChart, type Tokens } from "@/components/charts/echart";
import { CountUp, Reveal, Stagger } from "@/components/motion/reveal";
import { ScrollStory } from "@/components/motion/scroll-story";
import { ButtonLink, ErrorState, Kpi, Panel, Skeleton, Why } from "@/components/ui/primitives";
import { useApi } from "@/lib/api";
import { diverging, rgb } from "@/lib/color";
import { num, pct } from "@/lib/format";
import { usePrefs } from "@/lib/prefs";
import type { Arc, Region } from "@/components/map/region-map";

const RegionMap = dynamic(() => import("@/components/map/region-map").then((m) => m.RegionMap), {
  ssr: false,
  loading: () => <Skeleton className="h-[520px]" />,
});

type Overview = {
  kpis: { linked_lots: number };
  regions: Region[];
  arcs: Arc[];
  monthly: { m: string; lots: number }[];
  heatmap: { known: string[]; rows: { period: string; lowest: number; values: (number | null)[]; bids: number[] }[] };
  industries: { cat: string; cat_uk: string; prewar: number | null; war: number | null }[];
};

export function OverviewView() {
  const { t, locale } = usePrefs();
  const q = useApi<Overview>("/overview");
  const d = q.data;

  const spark = useCallback(
    (tk: Tokens) => ({
      ...base(tk),
      grid: { left: 0, right: 0, top: 10, bottom: 18 },
      tooltip: { ...(base(tk).tooltip as object), trigger: "axis", valueFormatter: (v: number) => `${num(v, locale)} ${t("лотів", "lots")}` },
      xAxis: { type: "time", ...axis(tk, { splitLine: { show: false } }), axisLine: { show: false }, axisLabel: { color: tk.muted, fontSize: 10 } },
      yAxis: { type: "value", show: false },
      series: [
        {
          type: "line",
          showSymbol: false,
          smooth: 0.25,
          data: (d?.monthly ?? []).map((m) => [m.m, m.lots]),
          lineStyle: { color: tk.s1, width: 2 },
          areaStyle: { color: { type: "linear", x: 0, y: 0, x2: 0, y2: 1, colorStops: [{ offset: 0, color: rgb([57, 135, 229], 0.28) }, { offset: 1, color: rgb([57, 135, 229], 0) }] } },
          markLine: {
            silent: true,
            symbol: "none",
            lineStyle: { color: tk.muted, type: "dotted" },
            label: { formatter: t("вторгнення", "invasion"), color: tk.muted, fontSize: 10 },
            data: [{ xAxis: "2022-02-24" }],
          },
        },
      ],
    }),
    [d, t, locale],
  );

  const regionsBar = useCallback(
    (tk: Tokens) => {
      const top = [...(d?.regions ?? [])].sort((a, b) => a.ratio - b.ratio).slice(-12);
      return {
        ...base(tk),
        grid: { left: 8, right: 44, top: 8, bottom: 8, containLabel: true },
        tooltip: { ...(base(tk).tooltip as object), trigger: "item", formatter: (p: { name: string; value: number }) => `${p.name}: ${num(p.value, locale, 2)}x` },
        xAxis: { type: "value", ...axis(tk) },
        yAxis: { type: "category", data: top.map((r) => (locale === "uk" ? r.region : r.region_en)), ...axis(tk, { splitLine: { show: false } }), axisLabel: { color: tk.ink2, fontSize: 11 } },
        series: [
          {
            type: "bar",
            barMaxWidth: 16,
            data: top.map((r) => ({ value: r.ratio, itemStyle: { color: rgb(diverging(r.ratio, tk.divLo, tk.divMid, tk.divHi)), borderRadius: [0, 4, 4, 0] } })),
            label: { show: true, position: "right", color: tk.ink2, fontSize: 11, formatter: (p: { value: number }) => `${num(p.value, locale, 1)}x` },
            markLine: { silent: true, symbol: "none", lineStyle: { color: tk.muted, type: "dotted" }, data: [{ xAxis: 1 }], label: { show: false } },
          },
        ],
      };
    },
    [d, locale],
  );

  const heat = useCallback(
    (tk: Tokens) => {
      const xl = [t("новачок", "newcomer"), "1-2", "3-9", "10+"];
      const yl = [t("до війни · найдешевший", "pre-war · cheapest"), t("до війни · не найдешевший", "pre-war · not cheapest"), t("війна · найдешевший", "war · cheapest"), t("війна · не найдешевший", "war · not cheapest")];
      // label ink follows the cell: dark text on the pale (low) steps, white on the deep (high) steps
      const data = (d?.heatmap.rows ?? []).flatMap((r, i) =>
        r.values.map((v, j) => ({ value: [j, i, v], label: { color: (v ?? 0) > 0.55 ? "#ffffff" : "#0b0b0b" } })),
      );
      return {
        ...base(tk),
        grid: { left: 8, right: 8, top: 8, bottom: 40, containLabel: true },
        tooltip: { ...(base(tk).tooltip as object), formatter: (p: { value: [number, number, number] }) => `${yl[p.value[1]]}, ${xl[p.value[0]]}: ${pct(p.value[2], locale, 1)}` },
        xAxis: { type: "category", data: xl, ...axis(tk, { splitLine: { show: false } }), name: t("попередні перемоги в цього замовника", "earlier wins from this buyer"), nameLocation: "middle", nameGap: 28 },
        yAxis: { type: "category", data: yl, inverse: true, ...axis(tk, { splitLine: { show: false } }), axisLabel: { color: tk.ink2, fontSize: 11 } },
        visualMap: { show: false, min: 0, max: 1, inRange: { color: ["#cde2fb", "#9ec5f4", "#6da7ec", "#3987e5", "#256abf", "#184f95", "#0d366b"] } },
        series: [
          {
            type: "heatmap",
            data,
            itemStyle: { borderColor: tk.surface, borderWidth: 2, borderRadius: 4 },
            label: { show: true, formatter: (p: { value: [number, number, number] }) => pct(p.value[2], locale), fontSize: 12, fontWeight: 600 },
          },
        ],
      };
    },
    [d, t, locale],
  );

  const inds = useCallback(
    (tk: Tokens) => {
      const rows = d?.industries ?? [];
      const lab = rows.map((r) => (locale === "uk" ? r.cat_uk : r.cat));
      return {
        ...base(tk),
        grid: { left: 8, right: 24, top: 30, bottom: 30, containLabel: true },
        tooltip: { ...(base(tk).tooltip as object), trigger: "axis", axisPointer: { type: "shadow" }, valueFormatter: (v: number) => `${num(v, locale, 1)} ${t("на 1000 лотів", "per 1,000 lots")}` },
        legend: { ...(base(tk).legend as object), data: [t("до війни", "pre-war"), t("війна", "wartime")] },
        xAxis: { type: "value", ...axis(tk), name: t("лоти з пов'язаними учасниками, на 1000 лотів", "lots contested by linked bidders, per 1,000 lots"), nameLocation: "middle", nameGap: 26 },
        yAxis: { type: "category", data: lab, ...axis(tk, { splitLine: { show: false } }), axisLabel: { color: tk.ink2, fontSize: 11 } },
        series: [
          { name: t("до війни", "pre-war"), type: "bar", barMaxWidth: 12, data: rows.map((r) => r.prewar), itemStyle: { color: tk.lineStrong, borderRadius: [0, 4, 4, 0] } },
          { name: t("війна", "wartime"), type: "bar", barMaxWidth: 12, barGap: "20%", data: rows.map((r) => r.war), itemStyle: { color: tk.s2, borderRadius: [0, 4, 4, 0] } },
        ],
      };
    },
    [d, t, locale],
  );

  return (
    <div className="space-y-10">
      {/* hero */}
      <section className="relative overflow-hidden rounded-[28px] bg-surface px-6 pb-6 pt-8 hairline shadow-1 sm:px-10 sm:pt-12">
        <span className="absolute inset-y-0 left-0 w-1.5" style={{ background: "linear-gradient(var(--ua-blue) 0 50%, var(--ua-yellow) 50% 100%)" }} aria-hidden />
        <div className="pointer-events-none absolute -right-24 -top-24 h-80 w-80 rounded-full opacity-30 blur-3xl" style={{ background: "radial-gradient(var(--s1), transparent 70%)" }} aria-hidden />
        <motion.div initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.7, ease: [0.22, 1, 0.36, 1] }} className="relative max-w-3xl">
          <div className="mb-4 inline-flex items-center gap-2 text-[11.5px] font-semibold uppercase tracking-[0.16em] text-ink-2">
            <span className="live-dot h-2 w-2 rounded-full bg-good" aria-hidden /> {t("Живі дані Prozorro", "Live Prozorro data")}
          </div>
          <h1 className="font-serif text-[40px] font-semibold leading-[1.02] tracking-[-0.025em] text-ink sm:text-[60px]">
            {t("Прозорість під лупою", "Transparency, under the lens")}
          </h1>
          <p className="mt-4 max-w-2xl text-[16px] leading-relaxed text-ink-2 sm:text-[17px]">
            {t(
              "Інструменти, які показують, де конкуренція може бути інсценованою, хто кого обирає і куди йдуть гроші. Кожен перевірено незалежно рішеннями АМКУ та висновками ДАСУ.",
              "Tools that show where competition may be staged, who keeps choosing whom, and where the money goes. Each one is validated independently against AMCU decisions and DASU findings.",
            )}
          </p>
          <div className="mt-6 flex flex-wrap gap-2">
            <ButtonLink href="/xray" variant="primary" size="lg">
              <ScanSearch className="h-4 w-4" /> {t("Рентген тендера", "Open the Tender X-ray")}
            </ButtonLink>
            <ButtonLink href="/linked-bidders" size="lg">
              {t("Пов'язані учасники", "Linked bidders")} <ArrowRight className="h-4 w-4" />
            </ButtonLink>
          </div>
        </motion.div>
        <Stagger className="relative mt-10 grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
          <Kpi
            value={d ? <CountUp value={d.kpis.linked_lots} format={(v) => num(Math.round(v), locale)} /> : <span className="skeleton inline-block h-8 w-24 rounded-md" />}
            label={t("лотів, де змагалися пов'язані учасники", "lots contested by linked bidders")}
            sub={t("спільний власник, телефон або e-mail", "shared owner, phone or email")}
            source="live"
          />
          <Kpi value="20.4%" compare="vs 1.1%" label={t("пари зі спільним телефоном: обидві покарані АМКУ", "shared-phone pairs: both sanctioned by AMCU")} sub={t("незалежна перевірка, p = 3e-28", "independent validation, p = 3e-28")} source="research" />
          <Kpi value="161" label={t("шаблонів «посадовець → постачальник»", "officer → supplier patterns")} sub={t("ДАСУ: 54,5% проти 41,7% порушень", "DASU: 54.5% vs 41.7% violations")} source="research" />
          <Kpi value="288" label={t("вироків із встановленими особами", "convictions with a named person")} sub={t("реєстр НАЗК за номером справи", "NAZK register by case number")} source="research" />
        </Stagger>
        <div className="relative mt-4">{d ? <EChart option={spark} height={120} label={t("Лоти з пов'язаними учасниками за місяцями", "Lots with linked bidders by month")} /> : <Skeleton className="h-[120px]" />}</div>
      </section>

      {q.error && <ErrorState error={q.error} />}

      {/* the method, told by scrolling */}
      <section aria-labelledby="story">
        <Reveal>
          <h2 id="story" className="mb-1 font-serif text-[26px] font-semibold text-ink">{t("Як виглядає інсценована конкуренція", "What staged competition looks like")}</h2>
          <p className="mb-4 text-[13px] text-muted">{t("Ілюстрація методу, а не реальний тендер. Цифри внизу взято з перевірки.", "An illustration of the method, not a real tender. The figure at the end is from the validation.")}</p>
        </Reveal>
        <ScrollStory />
      </section>

      {/* where */}
      <section className="grid grid-cols-1 gap-5 xl:grid-cols-[1.5fr_1fr]">
        <Reveal>
          <Panel
            title={t("Де змагаються пов'язані учасники", "Where linked bidders compete")}
            subtitle={t(
              "Висота: лоти з пов'язаними учасниками. Колір: частка регіону відносно звичайної (червоний = більше норми). Дуги: постачальники, що «пішли» за посадовцем.",
              "Height: lots contested by linked bidders. Colour: the region's share against its normal share (red = over). Arcs: suppliers that followed an officer to a new buyer.",
            )}
          >
            {d ? <RegionMap regions={d.regions} arcs={d.arcs} /> : <Skeleton className="h-[520px]" />}
          </Panel>
        </Reveal>
        <div className="space-y-5">
          <Reveal delay={0.05}>
            <Panel title={t("Регіони понад норму", "Regions above their weight")}>
              {d ? (
                <EChart
                  option={regionsBar}
                  height={330}
                  label={t("Регіони за відношенням до норми", "Regions by ratio to normal")}
                  table={{ columns: [t("Регіон", "Region"), t("лоти", "lots"), t("відношення", "ratio")], rows: d.regions.map((r) => [locale === "uk" ? r.region : r.region_en, r.linked_lots, num(r.ratio, locale, 2)]) }}
                />
              ) : (
                <Skeleton className="h-[330px]" />
              )}
            </Panel>
          </Reveal>
        </div>
      </section>

      <section className="grid grid-cols-1 gap-5 xl:grid-cols-2">
        <Reveal>
          <Panel title={t("Що виграє: ціна чи знайомство?", "What wins: price or familiarity?")} subtitle={t("Частка перемог за кількістю попередніх перемог у цього замовника.", "Win rate by the number of earlier wins from the same buyer.")}>
            {d ? <EChart option={heat} height={300} label={t("Теплова карта частки перемог", "Heatmap of win rates")} /> : <Skeleton className="h-[300px]" />}
            <Why className="mt-3">{t("Найдешевший новачок програє приблизно кожен третій раз; найдешевший знайомий: лише 5-7%.", "The cheapest newcomer loses about one time in three; the cheapest familiar firm only 5-7%.")}</Why>
          </Panel>
        </Reveal>
        <Reveal delay={0.05}>
          <Panel title={t("Воєнні галузі: де зосереджені сигнали", "War-critical industries: where the signals concentrate")}>
            {d ? (
              <EChart
                option={inds}
                height={340}
                label={t("Галузі до війни і у війну", "Industries pre-war and wartime")}
                table={{ columns: [t("Галузь", "Industry"), t("до війни", "pre-war"), t("війна", "wartime")], rows: d.industries.map((r) => [locale === "uk" ? r.cat_uk : r.cat, r.prewar === null ? null : num(r.prewar, locale, 1), r.war === null ? null : num(r.war, locale, 1)]) }}
              />
            ) : (
              <Skeleton className="h-[340px]" />
            )}
            <Why className="mt-3">
              {t(
                "У війну пов'язані учасники зосереджені в постачанні для армії: одяг і спорядження (3,4x норми) та продукти (2,2x). Результати стосуються лише оприлюдненого: секретні оборонні закупівлі воєнного часу в Prozorro не публікуються.",
                "In wartime, linked bidders concentrate in army supply: clothing and kit (3.4x normal) and food (2.2x). Results cover only what is published: secret wartime defence purchases do not appear in Prozorro.",
              )}
            </Why>
          </Panel>
        </Reveal>
      </section>
    </div>
  );
}
