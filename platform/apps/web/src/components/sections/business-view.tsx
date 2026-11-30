"use client";

import { useCallback, useState } from "react";
import { axis, base, EChart, type Tokens } from "@/components/charts/echart";
import { DataTable } from "@/components/data/data-table";
import { Reveal } from "@/components/motion/reveal";
import { Badge, Button, Empty, ErrorState, Field, Input, Kpi, Loading, PageHeader, Panel, Select, Switch, Why } from "@/components/ui/primitives";
import { ApiError, api, useApi } from "@/lib/api";
import { num, pct, uah, uahShort, type Loc } from "@/lib/format";
import { usePrefs } from "@/lib/prefs";

const CODE = /^\d{8}$/;
const METHODS: { v: string; uk: string; en: string }[] = [
  { v: "priceQuotation", uk: "Запит ціни пропозицій", en: "Price quotation" },
  { v: "belowThreshold", uk: "Спрощена закупівля", en: "Simplified procurement" },
  { v: "aboveThreshold", uk: "Відкриті торги з особливостями", en: "Open tender (wartime rules)" },
  { v: "aboveThresholdUA", uk: "Відкриті торги", en: "Open tender" },
  { v: "aboveThresholdEU", uk: "Відкриті торги з публікацією англійською", en: "Open tender, EU publication" },
];

/* ================================================================== Bid pricing */
type BidStatus = {
  stages: Record<string, { available: boolean; run?: string; model?: string; calibration?: string; gates?: Record<string, unknown>; evaluation?: Record<string, number>; trained_window?: string[]; reason?: string }>;
  auction_methods: string[];
};
type Price = {
  state: string;
  stage: string;
  method: string;
  budget: number;
  price_to_budget: number[];
  p_win?: number[];
  scenarios?: Record<string, number[]>;
  expected_profit_simulated?: number[];
  support: { cell: string; comparable_bids: number; minimum: number; quantiles: number[] | null; quantiles_pct: number[] };
  benchmarks: { expected_rivals: number; b0b: number; b0c?: number[] };
  percentile_among_comparable?: number[] | null;
  optimum?: { best_ratio: number; best_bid: number; best_p: number; best_expected_profit: number; best_margin: number; near_ratio: [number, number] };
  range?: { lo: number; hi: number; why: string };
  stability?: { spread_pp: number | null; min?: number; max?: number };
  sensitivity?: { cost: Record<string, number | null>; competition: Record<string, number | null> };
  note?: string;
  reason?: string;
  warnings: string[];
  freshness: { data_through: string | null; age_days: number | null; stale: boolean };
  model: { run: string; name: string; calibration: string };
  context: Record<string, number | string | null>;
  revenue_factor: number;
  deadline: string;
};

const STATE_TEXT: Record<string, [string, string, "good" | "warn" | "crit" | "info" | "neutral"]> = {
  recommend: ["Рекомендована ціна", "Recommended price", "good"],
  range: ["Діапазон цін, без однієї ціни", "A price range, not a single price", "warn"],
  unstable: ["Утримуємось: моделі розходяться", "Abstaining: the models disagree", "crit"],
  no_bid: ["Не подавати пропозицію", "No bid", "crit"],
  explore: ["Шанс за кожної ціни (без собівартості рекомендації немає)", "Chance at each price (enter a cost for a recommendation)", "info"],
  extrapolation: ["Замало схожих пропозицій: утримуємось", "Too few comparable bids: abstaining", "warn"],
  conditional_auction: ["Остаточна ціна аукціону: лише умовна крива", "Final auction price: conditional curve only", "warn"],
  relative_only: ["Ймовірності приховано (калібрування не пройдено)", "Probabilities withheld (calibration not validated)", "warn"],
  benchmarks_only: ["Лише історичні орієнтири", "Historical benchmarks only", "warn"],
};

export function BidPricingView() {
  const { t, locale } = usePrefs();
  const st = useApi<BidStatus>("/bid/status");
  const [f, setF] = useState({ firm: "", buyer: "", cpv: "", method: "priceQuotation", budget: "", deadline: "", cost: "", prep: "", minMargin: "", minP: "" });
  const [vat, setVat] = useState({ budget: true, payer: true });
  const [res, setRes] = useState<Price | null>(null);
  const [err, setErr] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value });
  const ok = CODE.test(f.firm) && CODE.test(f.buyer) && /^\d{2}/.test(f.cpv) && Number(f.budget) > 0;
  const stages = Object.entries(st.data?.stages ?? {}).filter(([, v]) => v.available);

  const run = async () => {
    setBusy(true);
    setErr(null);
    try {
      const n = (x: string) => (x.trim() === "" ? undefined : Number(x));
      const r = await api<Price>("/bid/price", {
        method: "POST",
        json: {
          firm: f.firm, buyer: f.buyer, cpv: f.cpv.replace(/\D/g, "").slice(0, 8), method: f.method, budget: Number(f.budget),
          deadline: f.deadline || undefined, cost: n(f.cost), prep_cost: n(f.prep) ?? 0,
          min_margin: n(f.minMargin) !== undefined ? Number(f.minMargin) / 100 : undefined,
          min_p: n(f.minP) !== undefined ? Number(f.minP) / 100 : undefined,
          budget_includes_vat: vat.budget, vat_payer: vat.payer,
        },
      });
      setRes(r);
    } catch (e) {
      setErr(e as ApiError);
      setRes(null);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow={t("Для бізнесу · ціна пропозиції", "For business · bid pricing")}
        title={t("Шанс виграти лот за кожної ціни", "Your chance of winning a lot at each price")}
        lede={t(
          "Як вигравали пропозиції, схожі на вашу, за кожної ціни, з публічної історії Prozorro, і ціна з найкращим очікуваним прибутком для вашої собівартості. Це оцінка, а не гарантія і не ефект зміни ціни: фірми обирають ціни стратегічно.",
          "How bids like yours have fared at each price, from public Prozorro history, and the price with the best expected profit for your cost. An estimate, not a guarantee, and not the effect of changing your price: firms choose prices strategically.",
        )}
      />
      {st.error && <ErrorState error={st.error} />}
      {st.data && !stages.length && (
        <Panel title={t("Модель ще не перевірена", "No validated model yet")}>
          <Why>{t("Запуск валідації ще не завершено, тож ціни не оцінюються.", "The validation run has not finished, so no prices are scored yet.")}</Why>
        </Panel>
      )}
      <Panel title={t("Лот", "The lot")} subtitle={t("Аукціони оцінюються за початковою пропозицією; запит ціни пропозицій за остаточною ціною.", "Auctions are priced on the initial submission; price quotations on the final price.")}>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <Field label={t("ЄДРПОУ вашої компанії", "Your company EDRPOU")}><Input value={f.firm} onChange={set("firm")} inputMode="numeric" placeholder="12345678" /></Field>
          <Field label={t("ЄДРПОУ замовника", "Buyer EDRPOU")}><Input value={f.buyer} onChange={set("buyer")} inputMode="numeric" placeholder="02142359" /></Field>
          <Field label={t("Код CPV або розділ", "CPV code or division")}><Input value={f.cpv} onChange={set("cpv")} placeholder="45000000" /></Field>
          <Field label={t("Процедура", "Procedure")}>
            <Select value={f.method} onChange={set("method")}>
              {METHODS.map((m) => <option key={m.v} value={m.v}>{locale === "uk" ? m.uk : m.en}</option>)}
            </Select>
          </Field>
          <Field label={t("Очікувана вартість лоту, ₴", "Lot budget, UAH")}><Input value={f.budget} onChange={set("budget")} inputMode="decimal" /></Field>
          <Field label={t("Кінцевий строк подання", "Bid deadline")}><Input type="date" value={f.deadline} onChange={set("deadline")} /></Field>
          <Field label={t("Ваша собівартість, ₴ (без ПДВ)", "Your cost, UAH (excl. VAT)")} hint={t("без неї рекомендації немає", "without it there is no recommendation")}><Input value={f.cost} onChange={set("cost")} inputMode="decimal" /></Field>
          <Field label={t("Витрати на підготовку пропозиції, ₴", "Bid preparation cost, UAH")}><Input value={f.prep} onChange={set("prep")} inputMode="decimal" /></Field>
          <div className="grid grid-cols-2 gap-3">
            <Field label={t("Мін. маржа, %", "Min. margin, %")}><Input value={f.minMargin} onChange={set("minMargin")} inputMode="decimal" /></Field>
            <Field label={t("Мін. шанс, %", "Min. chance, %")}><Input value={f.minP} onChange={set("minP")} inputMode="decimal" /></Field>
          </div>
        </div>
        <div className="mt-4 flex flex-wrap items-center gap-5">
          <Switch checked={vat.budget} onChange={(v) => setVat({ ...vat, budget: v })} label={t("Бюджет включає ПДВ", "Budget includes VAT")} />
          <Switch checked={vat.payer} onChange={(v) => setVat({ ...vat, payer: v })} label={t("Ми платник ПДВ", "We pay VAT")} />
          <Button variant="primary" onClick={run} disabled={!ok || busy || !stages.length} loading={busy}>{t("Оцінити ціну", "Price this lot")}</Button>
        </div>
      </Panel>
      {err && <ErrorState error={err} />}
      {busy && !res && <Loading label={t("Рахуємо історію фірми, замовника і ринку…", "Counting the firm's, buyer's and market's history…")} />}
      {res && <PriceResult r={res} />}
    </div>
  );
}

function PriceResult({ r }: { r: Price }) {
  const { t, locale } = usePrefs();
  const [label, en, tone] = STATE_TEXT[r.state] ?? [r.state, r.state, "neutral"];
  const x = r.price_to_budget;
  const q = r.support.quantiles;
  const chart = useCallback(
    (tk: Tokens) => {
      const series: Record<string, unknown>[] = [];
      const line = (name: string, ys: number[] | undefined | null, color: string, extra: Record<string, unknown> = {}) =>
        ys && series.push({ name, type: "line", showSymbol: false, data: x.map((v, i) => [v * 100, ys[i]]), lineStyle: { width: 2, color }, itemStyle: { color }, ...extra });
      if (r.p_win) {
        line(t("шанс виграти", "chance of winning"), r.p_win, tk.s1, { lineStyle: { width: 3, color: tk.s1 } });
        line(t("удвічі менше конкуренції", "half the competition"), r.scenarios?.x0_5 ?? r.scenarios?.["x0.5"], tk.muted, { lineStyle: { width: 1, type: "dashed", color: tk.muted } });
        line(t("удвічі більше конкуренції", "twice the competition"), r.scenarios?.x2, tk.muted, { lineStyle: { width: 1, type: "dotted", color: tk.muted } });
      } else if (r.percentile_among_comparable) {
        line(t("частка схожих пропозицій, дешевших за цю ціну", "share of comparable bids cheaper than this price"), r.percentile_among_comparable.map((v) => v / 100), tk.s1);
      }
      if (!r.p_win && r.benchmarks.b0c) line(t("історичний відсоток перемог", "historical win rate"), r.benchmarks.b0c, tk.s3);
      const marks: Record<string, unknown> = {};
      if (q) marks.markArea = { silent: true, itemStyle: { color: tk.grid, opacity: 0.6 }, data: [[{ xAxis: q[1] * 100 }, { xAxis: q[5] * 100 }]] };
      if (r.optimum) marks.markLine = { symbol: "none", lineStyle: { color: tk.crit, type: "dashed" }, data: [{ xAxis: r.optimum.best_ratio * 100 }], label: { formatter: t("рекомендовано", "recommended"), color: tk.ink2 } };
      if (series.length) Object.assign(series[0], marks);
      return {
        ...base(tk),
        grid: { left: 8, right: 16, top: 40, bottom: 8, containLabel: true },
        legend: { top: 0, left: 0, textStyle: { color: tk.ink2 } },
        xAxis: { type: "value", min: Math.floor(x[0] * 100), max: Math.ceil(x[x.length - 1] * 100), name: t("ціна, % бюджету", "price, % of budget"), nameLocation: "middle", nameGap: 26, ...axis(tk) },
        yAxis: { type: "value", min: 0, max: 1, ...axis(tk), axisLabel: { formatter: (v: number) => pct(v, locale), color: tk.muted } },
        tooltip: { ...(base(tk).tooltip as object), trigger: "axis", valueFormatter: (v: number) => pct(v, locale, 1) },
        series,
      };
    },
    [r, t, locale, x, q],
  );
  const ep = useCallback(
    (tk: Tokens) => ({
      ...base(tk),
      grid: { left: 8, right: 16, top: 16, bottom: 8, containLabel: true },
      xAxis: { type: "value", min: Math.floor(x[0] * 100), max: Math.ceil(x[x.length - 1] * 100), name: t("ціна, % бюджету", "price, % of budget"), nameLocation: "middle", nameGap: 26, ...axis(tk) },
      yAxis: { type: "value", ...axis(tk), axisLabel: { formatter: (v: number) => uahShort(v, locale), color: tk.muted } },
      tooltip: { ...(base(tk).tooltip as object), trigger: "axis", valueFormatter: (v: number) => uah(v, locale) },
      series: [{ name: t("очікуваний прибуток (симуляція)", "expected profit (simulated)"), type: "line", showSymbol: false, data: x.map((v, i) => [v * 100, r.expected_profit_simulated?.[i] ?? null]), lineStyle: { width: 2, color: tk.s2 }, itemStyle: { color: tk.s2 } }],
    }),
    [r, t, locale, x],
  );
  const c = r.context;
  return (
    <Reveal className="space-y-4">
      <div className="flex flex-wrap items-center gap-2">
        <Badge tone={tone}>{locale === "uk" ? label : en}</Badge>
        <Badge>{r.stage === "initial" ? t("початкова пропозиція", "initial submission") : t("остаточна ціна", "final price")}</Badge>
        <Badge>{t("модель", "model")} {r.model.name} · {r.model.calibration}</Badge>
        {r.freshness.stale && <Badge tone="warn">{t("дані застарілі", "data stale")}: {num(r.freshness.age_days, locale)} {t("дн.", "days")}</Badge>}
      </div>
      {(r.note || r.reason || r.range?.why) && <Why>{r.note ?? r.reason ?? r.range?.why}</Why>}
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {r.optimum && (
          <>
            <Kpi value={pct(r.optimum.best_ratio, locale, 1)} label={t("рекомендована ціна, частка бюджету", "recommended price, share of budget")} sub={uah(r.optimum.best_bid, locale)} />
            <Kpi value={pct(r.optimum.best_p, locale)} label={t("шанс виграти за цієї ціни", "chance of winning at that price")} sub={t("оцінка з історії", "estimate from history")} />
            <Kpi value={uahShort(r.optimum.best_expected_profit, locale)} label={t("очікуваний прибуток (симуляція)", "expected profit (simulated)")} sub={t("якщо ваша собівартість правильна", "if your cost is right")} />
            <Kpi value={r.stability?.spread_pp != null ? `±${num(r.stability.spread_pp / 2, locale, 1)}` : "–"} label={t("стабільність між моделями, пункти", "stability across models, points")} />
          </>
        )}
        {r.range && <Kpi value={`${pct(r.range.lo, locale, 1)}–${pct(r.range.hi, locale, 1)}`} label={t("діапазон цін", "price range")} sub={r.range.why} />}
        <Kpi value={num(Number(c.f_bids ?? 0), locale)} label={t("ваших попередніх пропозицій", "your earlier bids")} sub={`${t("виграно", "won")} ${num(Number(c.f_wins ?? 0), locale)}`} />
        <Kpi value={num(Number(c.fb_bids ?? 0), locale)} label={t("з цим замовником", "with this buyer")} sub={Number(c.fb_bids ?? 0) === 0 ? t("замовник вас ще не бачив", "this buyer has never seen you") : `${t("виграно", "won")} ${num(Number(c.fb_wins ?? 0), locale)}`} />
        <Kpi value={num(r.benchmarks.expected_rivals, locale, 1)} label={t("очікувано суперників", "rivals expected")} sub={`${num(Number(c.b_lots ?? 0), locale)} ${t("лотів замовника в історії", "of the buyer's lots in history")}`} />
        <Kpi value={num(r.support.comparable_bids, locale)} label={t("схожих пропозицій", "comparable bids")} sub={t(`мінімум ${r.support.minimum}`, `minimum ${r.support.minimum}`)} />
      </div>
      <Panel title={r.p_win ? t("Шанс виграти за ціною", "Chance of winning by price") : t("Де ціна серед схожих пропозицій", "Where a price sits among comparable bids")} subtitle={t("Сіра смуга: типові ціни (5-95 перцентиль схожих пропозицій).", "Grey band: typical prices (5th-95th percentile of comparable bids).")}>
        <EChart option={chart} height={320} label={t("Шанс виграти за ціною", "Chance of winning by price")} />
      </Panel>
      {r.expected_profit_simulated && (
        <Panel title={t("Очікуваний прибуток за ціною (симуляція)", "Expected profit by price (simulated)")} subtitle={r.revenue_factor < 1 ? t("Чистий дохід без 20% ПДВ.", "Net revenue excludes 20% VAT.") : undefined}>
          <EChart option={ep} height={240} label={t("Очікуваний прибуток", "Expected profit")} />
        </Panel>
      )}
      {r.sensitivity && (
        <Panel title={t("Чутливість найкращої ціни", "Sensitivity of the best price")}>
          <DataTable
            searchable={false}
            rows={[...Object.entries(r.sensitivity.cost).map(([k, v]) => ({ s: `${t("собівартість", "cost")} ${k}`, v })), ...Object.entries(r.sensitivity.competition).map(([k, v]) => ({ s: `${t("конкуренція", "competition")} ${k}`, v }))]}
            cols={[{ key: "s", label: t("сценарій", "scenario") }, { key: "v", label: t("найкраща ціна", "best price"), align: "right", render: (x) => (x.v == null ? t("не подавати", "no bid") : pct(x.v, locale, 1)) }]}
          />
        </Panel>
      )}
      <Why>
        {r.p_win
          ? t("Ймовірності з публічної історії Prozorro, а не ефект зміни ціни.", "Probabilities come from public Prozorro history, not from the effect of changing a price.")
          : t("Ймовірності не показано: модель не пройшла перевірку калібрування, тож видно лише, де ціна стоїть серед схожих пропозицій, і історичний відсоток перемог. Рекомендованої ціни немає.", "No probabilities are shown: the model did not pass its calibration check, so you see only where a price sits among comparable bids and the historical win rate. There is no recommended price.")}{" "}
        {r.expected_profit_simulated && t("Очікуваний прибуток змодельовано з вашої собівартості; це не фактичний результат.", "Expected profit is simulated from your cost; it is not a realized result.")}{" "}
        {r.freshness.data_through && `${t("Дані до", "Data through")} ${r.freshness.data_through.slice(0, 10)}.`}
      </Why>
    </Reveal>
  );
}

/* ================================================================== Counterparty check */
type Counterparty = {
  edrpou: string; name: string | null; scored: boolean; reason?: string; band?: string; percentile?: number; band_collapse_rate?: number;
  revenue_2025?: number; revenue_2024?: number; top_buyer_share?: number; contracts_2025?: number;
  signals?: { key: string; label: string; meaning: string }[]; history: { year: number; revenue: number }[];
  backtest: { roc_auc: number; base_rate: number; test_rows: number; top10: { precision: number; lift: number; recall_tpr: number; f1: number; fpr: number } } | null;
};

function useCode(initial = "") {
  const [q, setQ] = useState(initial);
  const [code, setCode] = useState("");
  return { q, setQ, code, go: () => CODE.test(q.trim()) && setCode(q.trim()) };
}

function CodeBox({ label, s, cta }: { label: string; s: ReturnType<typeof useCode>; cta: string }) {
  return (
    <Panel>
      <Field label={label}>
        <div className="flex flex-col gap-2 sm:flex-row">
          <Input value={s.q} onChange={(e) => s.setQ(e.target.value)} onKeyDown={(e) => e.key === "Enter" && s.go()} inputMode="numeric" placeholder="12345678" className="h-10" />
          <Button variant="primary" onClick={s.go} disabled={!CODE.test(s.q.trim())}>{cta}</Button>
        </div>
      </Field>
    </Panel>
  );
}

const BAND: Record<string, [string, string, "crit" | "warn" | "good"]> = {
  high: ["високий (верхні 10%)", "high (top 10%)", "crit"],
  elevated: ["підвищений (наступні 15%)", "elevated (next 15%)", "warn"],
  normal: ["звичайний", "normal", "good"],
};

function RevenueBars({ history, loc, label }: { history: { year: number; revenue: number }[]; loc: Loc; label: string }) {
  const opt = useCallback(
    (tk: Tokens) => ({
      ...base(tk),
      grid: { left: 8, right: 16, top: 16, bottom: 8, containLabel: true },
      xAxis: { type: "category", data: history.map((h) => String(h.year)), ...axis(tk) },
      yAxis: { type: "value", ...axis(tk), axisLabel: { formatter: (v: number) => uahShort(v, loc), color: tk.muted } },
      tooltip: { ...(base(tk).tooltip as object), trigger: "axis", valueFormatter: (v: number) => uahShort(v, loc) },
      series: [{ type: "bar", data: history.map((h) => h.revenue), itemStyle: { color: tk.s1, borderRadius: [4, 4, 0, 0] } }],
    }),
    [history, loc],
  );
  return <EChart option={opt} height={220} label={label} />;
}

export function CounterpartyView() {
  const { t, locale } = usePrefs();
  const s = useCode();
  const r = useApi<Counterparty>(s.code ? `/business/counterparty/${s.code}` : null);
  const d = r.data;
  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow={t("Для бізнесу · перевірка контрагента", "For business · counterparty check")}
        title={t("Чи може дохід компанії від публічних договорів обвалитися?", "Could this company's public-contract revenue collapse?")}
        lede={t("Для кредиторів, гарантів і страховиків: ризик, що наступного року дохід від публічних договорів впаде на 80% і більше. Привід придивитися, а не кредитний рейтинг чи доказ порушення.", "For lenders, guarantors and insurers: the risk that next year's public-contract revenue falls by 80% or more. A reason to look, not a credit rating or proof of wrongdoing.")}
      />
      <CodeBox label={t("ЄДРПОУ компанії", "Company EDRPOU")} s={s} cta={t("Перевірити", "Check")} />
      {r.error && <ErrorState error={r.error} />}
      {r.isFetching && !d && <Loading label={t("Перевіряємо…", "Checking…")} />}
      {d && (
        <Reveal className="space-y-4">
          <h2 className="text-xl font-semibold text-ink">{d.name ?? d.edrpou}</h2>
          {!d.scored ? (
            <Empty>{t("Менше 1 млн ₴ публічних договорів у 2025 році, або коду немає в даних.", "Under 1M UAH of public contracts in 2025, or the code is not in the data.")}</Empty>
          ) : (
            <>
              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                <Kpi value={<Badge tone={BAND[d.band!]?.[2]}>{locale === "uk" ? BAND[d.band!]?.[0] : BAND[d.band!]?.[1]}</Badge>} label={t("рівень ризику", "risk band")} sub={t(`у цьому рівні дохід падав на 80%+ у ${pct(d.band_collapse_rate, locale)} випадків`, `firms in this band lost 80%+ of public revenue ${pct(d.band_collapse_rate, locale)} of the time`)} />
                <Kpi value={uahShort(d.revenue_2025, locale)} label={t("дохід від публічних договорів, 2025", "public-contract revenue, 2025")} sub={d.revenue_2024 ? `${pct((d.revenue_2025 ?? 0) / d.revenue_2024 - 1, locale)} ${t("до 2024", "vs 2024")}` : t("нова у 2025", "new in 2025")} />
                <Kpi value={pct(d.top_buyer_share, locale)} label={t("частка найбільшого замовника", "largest buyer's share")} sub={t("залежність від одного замовника підвищує ризик", "dependence on one buyer raises the risk")} />
                <Kpi value={num(d.contracts_2025, locale)} label={t("договорів у 2025", "contracts in 2025")} />
              </div>
              {!!d.history.length && <Panel title={t("Дохід за роками", "Revenue by year")}><RevenueBars history={d.history} loc={locale} label={t("Дохід за роками", "Revenue by year")} /></Panel>}
              <Panel title={t("Сигнали цілісності", "Integrity signals")}>
                {d.signals?.length ? (
                  <ul className="space-y-2 text-[14px] text-ink-2">{d.signals.map((x) => <li key={x.key}><b className="text-ink">{x.label}</b>: {x.meaning}</li>)}</ul>
                ) : <Why>{t("Сигналів цілісності немає.", "No integrity signals.")}</Why>}
              </Panel>
            </>
          )}
          {d.backtest && (
            <Why>{t(
              `Перевірено на ${num(d.backtest.test_rows, locale)} компанія-роках: ROC AUC ${num(d.backtest.roc_auc, locale, 3)}; верхні 10% влучність ${pct(d.backtest.top10.precision, locale)} проти ${pct(d.backtest.base_rate, locale)} загалом (${num(d.backtest.top10.lift, locale, 1)}x).`,
              `Tested once on ${num(d.backtest.test_rows, locale)} company-years: ROC AUC ${num(d.backtest.roc_auc, locale, 3)}; top 10% precision ${pct(d.backtest.top10.precision, locale)} against ${pct(d.backtest.base_rate, locale)} overall (${num(d.backtest.top10.lift, locale, 1)}x), recall ${pct(d.backtest.top10.recall_tpr, locale)}, false positive rate ${pct(d.backtest.top10.fpr, locale, 1)}.`,
            )}</Why>
          )}
        </Reveal>
      )}
    </div>
  );
}

/* ================================================================== Bid or no bid */
type Rate = { lots: number; cheapest_lost: number };
type Newcomer = {
  buyer: string; name: string | null; buyer_rates: Record<string, Rate>; national_rates: Record<string, Rate>; verdict?: string; few_lots?: boolean;
  lens: { total: number; hhi: number; top1: number; direct: number; suppliers: number; national_hhi: number; national_top1: number } | null;
};

export function BidOrNoBidView() {
  const { t, locale } = usePrefs();
  const s = useCode();
  const r = useApi<Newcomer>(s.code ? "/business/newcomer" : null, { buyer: s.code });
  const d = r.data;
  const rate = (x?: Rate) => (x ? pct(x.cheapest_lost, locale) : "–");
  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow={t("Для бізнесу · брати участь чи ні", "For business · bid or no bid")}
        title={t("Чи варто готувати пропозицію цьому замовнику?", "Is it worth preparing a bid for this buyer?")}
        lede={t("Як часто найдешевша пропозиція програвала в цього замовника, залежно від того, чи вигравала ця фірма в нього раніше, порівняно з Україною загалом.", "How often the cheapest bid lost at this buyer, depending on whether that firm had won there before, compared with Ukraine overall.")}
      />
      <CodeBox label={t("ЄДРПОУ замовника", "Buyer EDRPOU")} s={s} cta={t("Показати", "Show")} />
      {r.error && <ErrorState error={r.error} />}
      {r.isFetching && !d && <Loading label={t("Рахуємо лоти замовника…", "Counting the buyer's lots…")} />}
      {d && (
        <Reveal className="space-y-4">
          <h2 className="text-xl font-semibold text-ink">{d.name ?? d.buyer}</h2>
          {!d.buyer_rates.new && !d.buyer_rates.familiar ? (
            <Empty>{t("Немає конкурентних лотів з цінами всіх учасників для цього замовника.", "No competitive lots with every bid priced for this buyer.")}</Empty>
          ) : (
            <div className="grid gap-3 sm:grid-cols-3">
              <Kpi value={rate(d.buyer_rates.new)} compare={`vs ${rate(d.buyer_rates.familiar)}`} label={t("найдешевша програла: нова фірма vs знайома", "cheapest bid lost: new firm vs familiar firm")} sub={`${num(d.buyer_rates.new?.lots, locale)} / ${num(d.buyer_rates.familiar?.lots, locale)} ${t("лотів", "lots")}`} />
              <Kpi value={rate(d.national_rates.new)} compare={`vs ${rate(d.national_rates.familiar)}`} label={t("те саме по Україні", "the same, nationally")} />
              <Kpi value={d.verdict ?? "–"} label={t("цей замовник", "this buyer")} sub={d.few_lots ? t("мало лотів: обережно з висновком", "few lots: treat with care") : undefined} />
            </div>
          )}
          {d.lens && (
            <div className="grid gap-3 sm:grid-cols-3">
              <Kpi value={num(d.lens.hhi, locale)} label={t("концентрація постачальників (HHI)", "supplier concentration (HHI)")} sub={`${t("по Україні", "national")} ${num(d.lens.national_hhi, locale)}`} />
              <Kpi value={pct(d.lens.top1, locale)} label={t("частка найбільшого постачальника", "largest supplier's share")} sub={`${t("по Україні", "national")} ${pct(d.lens.national_top1, locale)}`} />
              <Kpi value={pct(d.lens.direct, locale)} label={t("без торгів", "direct awards")} sub={`${num(d.lens.suppliers, locale)} ${t("постачальників", "suppliers")}`} />
            </div>
          )}
          <Why>{t("Якщо ви нова фірма для цього замовника, закладайте нижчий шанс, ніж обіцяє сама ціна. Шанс за кожної ціни дає «Ціна пропозиції».", "If this buyer has never used you, budget for a lower chance than your price alone suggests. For the chance at each price, use Bid pricing.")}</Why>
        </Reveal>
      )}
    </div>
  );
}

/* ================================================================== Due diligence */
type DD = {
  edrpou: string; name: string | null; amcu_decisions: number; amcu_latest: string | null; markdown: string;
  buyers: { edrpou: string; name: string | null; value: number; share: number; direct_share: number; awards: number }[];
  counterparty: Counterparty;
};

export function DueDiligenceView() {
  const { t, locale } = usePrefs();
  const s = useCode();
  const r = useApi<DD>(s.code ? `/business/due-diligence/${s.code}` : null);
  const d = r.data;
  const download = () => {
    if (!d) return;
    const url = URL.createObjectURL(new Blob([d.markdown], { type: "text/markdown" }));
    const a = document.createElement("a");
    a.href = url;
    a.download = `due_diligence_${d.edrpou}.md`;
    a.click();
    URL.revokeObjectURL(url);
  };
  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow={t("Для бізнесу · due diligence", "For business · due diligence")}
        title={t("На чому тримається дохід компанії?", "What does this company's revenue rest on?")}
        lede={t("Для інвесторів: найбільші замовники, частка закупівель без торгів, дохід за роками, рішення АМКУ і сигнали цілісності. Привід придивитися, а не доказ порушення.", "For investors: the largest buyers, the share won without competition, revenue by year, AMCU decisions and integrity signals. A reason to look, not proof of wrongdoing.")}
      />
      <CodeBox label={t("ЄДРПОУ компанії", "Company EDRPOU")} s={s} cta={t("Скласти звіт", "Build the report")} />
      {r.error && <ErrorState error={r.error} />}
      {r.isFetching && !d && <Loading label={t("Збираємо дані…", "Collecting the data…")} />}
      {d && (
        <Reveal className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="text-xl font-semibold text-ink">{d.name ?? d.edrpou}</h2>
            <Button onClick={download}>{t("Завантажити звіт (Markdown)", "Download the report (Markdown)")}</Button>
          </div>
          <div className="grid gap-3 sm:grid-cols-3">
            <Kpi value={num(d.amcu_decisions, locale)} label={t("рішень АМКУ щодо компанії", "AMCU decisions naming the company")} sub={d.amcu_latest ? `${t("останнє", "latest")} ${d.amcu_latest}` : undefined} />
            <Kpi value={d.counterparty.scored ? (locale === "uk" ? BAND[d.counterparty.band!]?.[0] : BAND[d.counterparty.band!]?.[1]) : "–"} label={t("ризик обвалу доходу, 2026", "revenue-collapse risk, 2026")} />
            <Kpi value={num(d.counterparty.signals?.length ?? 0, locale)} label={t("сигналів цілісності", "integrity signals")} />
          </div>
          <Panel title={t("Найбільші замовники, 2023-2025", "Largest buyers, 2023-2025")}>
            <DataTable
              searchable={false}
              rows={d.buyers}
              cols={[
                { key: "name", label: t("Замовник", "Buyer"), render: (x) => x.name ?? x.edrpou, href: (x) => `/buyer/${x.edrpou}` },
                { key: "edrpou", label: "ЄДРПОУ" },
                { key: "value", label: t("сума", "value"), align: "right", render: (x) => uahShort(x.value, locale) },
                { key: "share", label: t("частка", "share"), align: "right", render: (x) => pct(x.share, locale, 1) },
                { key: "direct_share", label: t("без торгів", "direct"), align: "right", render: (x) => pct(x.direct_share, locale) },
              ]}
              empty={t("Немає виграних договорів у 2023-2025.", "No contracts won in 2023-2025.")}
            />
          </Panel>
          {!!d.counterparty.history.length && <Panel title={t("Дохід за роками", "Revenue by year")}><RevenueBars history={d.counterparty.history} loc={locale} label={t("Дохід за роками", "Revenue by year")} /></Panel>}
        </Reveal>
      )}
    </div>
  );
}
