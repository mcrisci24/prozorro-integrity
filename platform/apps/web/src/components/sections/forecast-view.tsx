"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { useCallback, useState } from "react";
import { axis, base, EChart, type Tokens } from "@/components/charts/echart";
import { DataTable } from "@/components/data/data-table";
import { Reveal, Stagger } from "@/components/motion/reveal";
import { Badge, Button, ErrorState, Field, Input, Kpi, Loading, PageHeader, Panel, Why } from "@/components/ui/primitives";
import { useApi, useApiMutation, useMe } from "@/lib/api";
import { date, num, uahShort, type Loc } from "@/lib/format";
import { usePrefs } from "@/lib/prefs";

type Status = {
  available: boolean;
  validated: boolean;
  message?: string;
  version?: string;
  model?: string;
  prediction_date?: string;
  uncertainty?: string;
  meaning?: string;
  data?: Record<string, string>;
  validation?: {
    final_test_12m: { roc_auc: number; pr_auc: number; base_rate: number; calibration_in_the_large: number; top1pct: { precision: number; lift: number } };
    rolling_12m_auc: Record<string, number>;
    calibration_range_seen: [number, number];
  };
  revalidation?: {
    ranking_pass: boolean;
    calibration_pass: boolean;
    prospective_pass: boolean;
    h24_validated: boolean;
    per_horizon: Record<string, { cohorts: Record<string, { auc: number; auc_lo: number; size_auc: number; p_o: number }> }>;
  };
};
type Factor = { feature: string; label: string; value: number | string | null; effect: "raises" | "lowers"; log_odds: number };
type Gate = { state: string; detail?: string };
type Company = {
  validated: boolean;
  decision_grade: boolean;
  evidence: { level: string; reason?: string };
  gates: { ranking: Gate; calibration: Gate; horizons: Record<string, { window: [string, string]; state: string }>; freshness: { prediction_date: string; age_days: number; state: string } };
  outcome: string;
  edrpou: string;
  name: string;
  prediction_date: string;
  model_version: string;
  probabilities: Record<"3" | "6" | "12" | "24", number | null>;
  probabilities_withheld: { withheld: boolean; reason: string };
  curve: { months: number; p: number }[] | null;
  baseline: Record<string, number> | null;
  factors: Factor[];
  peers: { industry: string; industry_percentile: number; size_band: string; size_percentile: number; overall_percentile: number | null };
  history: Record<string, number | null>;
  completeness: Record<string, boolean>;
  uncertainty: string;
  meaning: string;
  data: Record<string, string>;
};
type Hit = { edrpou: string; name: string; p12: number | null; rank_pct: number };
type Scenario = { before: Record<string, number>; after: Record<string, number>; note: string };

const H = ["3", "6", "12", "24"] as const;
const pct = (p: number, loc: Loc) => `${num(p * 100, loc, p < 0.01 ? 2 : 1)}%`;

export function ForecastView() {
  const { t, locale } = usePrefs();
  const router = useRouter();
  const sp = useSearchParams();
  const code = sp.get("code") ?? "";
  const [q, setQ] = useState(code);
  const st = useApi<Status>("/forecast/status");
  const hits = useApi<{ rows: Hit[] }>(q.length >= 2 && !/^\d{8,10}$/.test(q) ? "/forecast/search" : null, { q });
  const co = useApi<Company>(code ? `/forecast/company/${code}` : null);
  const go = (c: string) => router.push(`/forecast?code=${encodeURIComponent(c)}`);

  const s = st.data;
  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow={t("Розслідування · прогноз", "Investigate · forecast")}
        title={t("Прогноз санкцій АМКУ для компанії", "Sanction forecast for a company")}
        lede={t(
          "Імовірність, що АМКУ назве компанію в рішенні про антиконкурентні узгоджені дії протягом 3, 6, 12 або 24 місяців, за публічними даними на дату прогнозу. Це не ймовірність вини чи корупції.",
          "The probability that the Antimonopoly Committee names a company in a decision on anticompetitive concerted actions within 3, 6, 12 or 24 months, from public records as of the prediction date. Not a probability of guilt or corruption.",
        )}
      />
      {st.error && <ErrorState error={st.error} />}
      {s && !s.validated && (
        <Panel title={t("Прогноз не показується", "No forecast is shown")}>
          <Why>{s.message ?? t("Модель не пройшла перевірку.", "The model did not pass validation.")}</Why>
        </Panel>
      )}
      {s?.validated && (
        <>
          <ValidationStrip s={s} />
          <Panel>
            <Field label={t("ЄДРПОУ або назва", "EDRPOU or name")}>
              <div className="flex flex-col gap-2 sm:flex-row">
                <Input value={q} onChange={(e) => setQ(e.target.value)} onKeyDown={(e) => e.key === "Enter" && /^\d{8,10}$/.test(q) && go(q)} placeholder="ЄДРПОУ / назва" className="h-10" />
                <Button variant="primary" onClick={() => /^\d{8,10}$/.test(q) && go(q)}>{t("Показати", "Show")}</Button>
              </div>
            </Field>
            {!!hits.data?.rows.length && (
              <DataTable
                className="mt-3"
                rows={hits.data.rows}
                cols={[
                  { key: "name", label: t("Компанія", "Company"), href: (x) => `/forecast?code=${x.edrpou}` },
                  { key: "edrpou", label: "ЄДРПОУ" },
                  { key: "p12", label: t("12 міс. / ранг", "12 months / rank"), align: "right", render: (x) => (x.p12 === null ? `${t("вище за", "above")} ${num(x.rank_pct * 100, locale, 0)}%` : pct(x.p12, locale)) },
                ]}
              />
            )}
          </Panel>
        </>
      )}
      {co.error && <ErrorState error={co.error} />}
      {co.isFetching && !co.data && <Loading label={t("Рахуємо…", "Loading the forecast…")} />}
      {co.data?.validated && <CompanyForecast c={co.data} />}
    </div>
  );
}

function ValidationStrip({ s }: { s: Status }) {
  const { t, locale } = usePrefs();
  const rv = s.revalidation;
  if (!rv) return null;
  const c12 = rv.per_horizon["12"]?.cohorts ?? {};
  const r12 = c12["final"] ?? c12["B"];
  const po = ["3", "6", "12"].flatMap((h) => Object.values(rv.per_horizon[h]?.cohorts ?? {}).map((x) => x.p_o));
  const lo = Math.min(...po);
  const hi = Math.max(...po);
  return (
    <Stagger className="grid grid-cols-1 gap-3 md:grid-cols-3">
      <Kpi
        value={r12 ? num(r12.auc, locale, 2) : "–"}
        label={t("ранжування, когорта 2025 р. (ROC AUC, 12 міс.)", "ranking, 2025 cohort (ROC AUC, 12 months)")}
        sub={t(`лише розмір: ${r12 ? num(r12.size_auc, locale, 2) : "–"}; когорту переоцінювали, перевірки наперед ще немає`,
          `size alone: ${r12 ? num(r12.size_auc, locale, 2) : "–"}; cohort re-evaluated, no prospective test yet`)}
        source="research"
      />
      <Kpi
        value={rv.calibration_pass ? t("пройдено", "passed") : t("не пройдено", "failed")}
        label={t("калібрування ймовірностей (дві когорти поспіль)", "probability calibration (two consecutive cohorts)")}
        sub={t(`прогноз / факт ${num(lo, locale, 2)}–${num(hi, locale, 2)}; ймовірності приховано`,
          `predicted / observed ${num(lo, locale, 2)}-${num(hi, locale, 2)}; probabilities withheld`)}
        source="research"
      />
      <Kpi
        value={rv.prospective_pass ? t("пройдено", "passed") : t("триває", "pending")}
        label={t("незалежна перевірка наперед", "independent prospective test")}
        sub={t("перший результат: березень 2027 р. (вікно 3 міс. + 60 днів)", "first readout: March 2027 (3-month window + 60 days)")}
        source="research"
      />
    </Stagger>
  );
}

function CompanyForecast({ c }: { c: Company }) {
  const { t, locale } = usePrefs();
  const me = useMe();
  const analyst = ["analyst", "admin", "owner"].includes(me.data?.org?.role ?? me.data?.role ?? "");
  const curve = useCallback(
    (tk: Tokens) => ({
      ...base(tk),
      grid: { left: 8, right: 16, top: 40, bottom: 8, containLabel: true },
      xAxis: { type: "value", min: 0, max: 24, interval: 3, name: t("місяців після дати прогнозу", "months after the prediction date"), nameLocation: "middle", nameGap: 28, ...axis(tk) },
      yAxis: { type: "value", ...axis(tk), axisLabel: { formatter: (x: number) => `${num(x * 100, locale, 1)}%`, color: tk.muted } },
      tooltip: { ...(base(tk).tooltip as object), trigger: "axis", valueFormatter: (x: number) => pct(x, locale) },
      series: [
        { name: t("ця компанія", "this company"), type: "line", step: false, symbolSize: 8, data: (c.curve ?? []).map((p) => [p.months, p.p]), lineStyle: { width: 2, color: tk.crit }, itemStyle: { color: tk.crit } },
        { name: t("середнє серед усіх", "average of all companies"), type: "line", symbolSize: 6, data: [[0, 0], ...H.map((h) => [Number(h), c.baseline?.[h] ?? 0])], lineStyle: { width: 2, type: "dashed", color: tk.muted }, itemStyle: { color: tk.muted } },
      ],
      legend: { top: 0, left: 0, textStyle: { color: tk.ink2 } },
    }),
    [c, t, locale],
  );
  return (
    <Reveal className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h2 className="font-serif text-[26px] font-semibold text-ink">{c.name || c.edrpou}</h2>
          <div className="text-[13px] text-muted">
            ЄДРПОУ {c.edrpou} · {t("дата прогнозу", "prediction date")} {date(c.prediction_date, locale)} · {t("модель", "model")} {c.model_version}
          </div>
        </div>
        <Badge tone="info">{t("ймовірність дій АМКУ, не вини", "probability of AMCU action, not of guilt")}</Badge>
      </div>
      {!c.decision_grade && (
        <div role="note" className="rounded-2xl border border-warn/40 bg-warn/10 px-4 py-3 text-[13.5px] text-ink2">
          <b>{t("Експериментальний результат для досліджень.", "Experimental research output.")}</b>{" "}
          {t("Не для рішень щодо компанії: ранжування витримало перевірку на минулих даних, але ще не перевірене наперед; рівень ймовірності перевірку не пройшов, тому його приховано.",
            "Not for decisions about a company: the ranking held up on past data but has not yet been tested prospectively; the probability level failed, so it is withheld.")}{" "}
          {t("Що прогнозується:", "What is predicted:")} {c.outcome}.
        </div>
      )}
      <div className="flex flex-wrap gap-2 text-[12.5px]">
        <Badge tone={c.gates.ranking.state === "pass" ? "good" : c.gates.ranking.state === "retrospective pass" ? "info" : "warn"}>{t("ранжування", "ranking")}: {c.gates.ranking.state}</Badge>
        <Badge tone={c.gates.calibration.state === "pass" ? "good" : "crit"}>{t("калібрування", "calibration")}: {c.gates.calibration.state}</Badge>
        <Badge tone={c.gates.freshness.state === "current" ? "good" : "warn"}>{t("свіжість", "freshness")}: {c.gates.freshness.state} ({c.gates.freshness.age_days} {t("дн.", "days")})</Badge>
        {c.peers.overall_percentile !== null && (
          <Badge tone="neutral">{t("вища за", "higher than")} {num(c.peers.overall_percentile * 100, locale, 0)}% {t("компаній", "of companies")}</Badge>
        )}
      </div>
      <Stagger className="grid grid-cols-2 gap-3 md:grid-cols-4">
        {H.map((h) => {
          const g = c.gates.horizons[h];
          const p = c.probabilities[h];
          return (
            <Kpi
              key={h}
              value={g.state === "expired" ? t("завершено", "ended") : p === null ? t("приховано", "withheld") : pct(p, locale)}
              label={t(`до ${date(g.window[1], locale)} (${h} міс.)`, `to ${date(g.window[1], locale)} (${h} months)`)}
              sub={g.state === "expired" ? t("вікно минуло: історичний прогноз, не поточний", "window has passed: a historical forecast, not a current one")
                : p === null ? c.probabilities_withheld.reason
                : `${g.state === "not validated" ? t("не валідовано · ", "not validated · ") : t("експериментально · ", "experimental · ")}${t("середнє", "average")} ${pct(c.baseline?.[h] ?? 0, locale)}`}
              source="research"
            />
          );
        })}
      </Stagger>
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        {c.curve ? (
          <Panel title={t("Накопичений ризик", "Cumulative risk")} subtitle={c.uncertainty}>
            <EChart option={curve} height={280} label={t("Накопичений ризик", "Cumulative risk")} table={{ columns: [t("місяців", "months"), t("ймовірність", "probability")], rows: c.curve.map((p) => [p.months, pct(p.p, locale)]) }} />
          </Panel>
        ) : (
          <Panel title={t("Відносний ризик (експериментально)", "Relative risk (experimental)")} subtitle={c.probabilities_withheld.reason}>
            <p className="text-[15px] text-ink2">
              {t("Ранг серед усіх компаній:", "Rank among all companies:")} <b>{t("вище за", "higher than")} {num((c.peers.overall_percentile ?? 0) * 100, locale, 0)}%</b>.{" "}
              {t("Ранжування перевірене на минулих даних; рівень ймовірності ні, тому його не показано.",
                "The ranking held up on past data; the probability level did not, so it is not shown.")}
            </p>
          </Panel>
        )}
        <Panel title={t("Що вплинуло на оцінку", "What moved the estimate")} subtitle={t("внесок у ризик 6–12 міс. (log-odds); асоціації в минулих даних, не причини", "contribution to the 6-12 month hazard (log-odds); associations in past data, not causes")}>
          <DataTable
            rows={c.factors}
            cols={[
              { key: "label", label: t("Ознака", "Factor") },
              { key: "value", label: t("Значення", "Value"), render: (x) => (x.value === null ? "–" : typeof x.value === "number" ? num(x.value, locale, Number.isInteger(x.value) || Math.abs(x.value) >= 100 ? 0 : 2) : x.value) },
              { key: "effect", label: t("Вплив", "Effect"), render: (x) => <Badge tone={x.effect === "raises" ? "warn" : "good"}>{x.effect === "raises" ? t("підвищує", "raises") : t("знижує", "lowers")}</Badge> },
            ]}
          />
        </Panel>
      </div>
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <Panel title={t("Порівняння з подібними", "Against peers")}>
          <p className="text-[14px] text-ink2">
            {t("Вища за", "Higher than")} <b>{num(c.peers.industry_percentile * 100, locale, 0)}%</b> {t("компаній галузі CPV", "of companies in CPV division")} {c.peers.industry}
            {"; "}
            {t("вища за", "higher than")} <b>{num(c.peers.size_percentile * 100, locale, 0)}%</b> {t("компаній того ж розміру", "of companies of the same size")} ({c.peers.size_band}).
          </p>
        </Panel>
        <Panel title={t("Історія (12 міс. до дати прогнозу)", "History (12 months before the prediction date)")}>
          <ul className="space-y-1 text-[13.5px] text-ink2">
            <li>{t("ставок на лоти", "lot bids")}: {num(c.history.bids_12m ?? 0, locale)} · {t("перемог", "wins")}: {num(c.history.wins_12m ?? 0, locale)}</li>
            <li>{t("виграно", "value won")}: {uahShort(c.history.value_won_12m ?? 0, locale)} · {t("замовників", "buyers")}: {num(c.history.buyers_12m ?? 0, locale)}</li>
            <li>{t("попередніх рішень АМКУ", "earlier AMCU decisions")}: {num(c.history.prior_decisions ?? 0, locale)} · {t("суперників з рішеннями АМКУ", "rivals named by AMCU")}: {num(c.history.cobidders_sanctioned ?? 0, locale)}</li>
            <li>{t("висновків ДАСУ (12 міс.)", "state-audit conclusions (12 months)")}: {num(c.history.dasu_concluded ?? 0, locale)} · {t("з порушенням", "with a violation")}: {num(c.history.dasu_violations ?? 0, locale)}</li>
          </ul>
        </Panel>
        <Panel title={t("Повнота і свіжість даних", "Data completeness and freshness")}>
          <ul className="space-y-1 text-[13px] text-ink2">
            {Object.entries(c.completeness).map(([k, v]) => (
              <li key={k}>{v ? "✓" : "–"} {k}</li>
            ))}
            <li className="pt-1 text-muted">{t("ставки до", "bids to")} {c.data.bids_to} · {t("рішення АМКУ до", "AMCU decisions to")} {c.data.amcu_decisions_to}</li>
          </ul>
        </Panel>
      </div>
      <Why>{c.meaning}</Why>
      {analyst && <ScenarioPanel c={c} />}
    </Reveal>
  );
}

function ScenarioPanel({ c }: { c: Company }) {
  const { t, locale } = usePrefs();
  const [vals, setVals] = useState<Record<string, string>>({
    prior_decisions: String(c.history.prior_decisions ?? 0),
    cobidders_sanctioned: String(c.history.cobidders_sanctioned ?? 0),
    value_won_12m: String(Math.round(c.history.value_won_12m ?? 0)),
    buyers_12m: String(c.history.buyers_12m ?? 0),
  });
  const m = useApiMutation<{ changes: Record<string, number> }, Scenario>("POST", () => `/forecast/company/${c.edrpou}/scenario`);
  const labels: Record<string, [string, string]> = {
    prior_decisions: ["попередніх рішень АМКУ", "earlier AMCU decisions"],
    cobidders_sanctioned: ["суперників з рішеннями АМКУ", "rivals named by AMCU"],
    value_won_12m: ["виграно за 12 міс., ₴", "value won in 12 months, UAH"],
    buyers_12m: ["замовників за 12 міс.", "buyers in 12 months"],
  };
  return (
    <Panel
      title={t("Сценарій (лише для аналітиків)", "Scenario (analysts only)")}
      subtitle={t("Як змінюється оцінка, якщо змінити вибрані дані. Асоціація в минулих даних, не наслідок дій і не порада, як уникнути перевірки.", "How the estimate moves when selected inputs change. An association in past data, not the effect of any action, and not advice on avoiding scrutiny.")}
    >
      <div className="grid grid-cols-1 gap-3 md:grid-cols-4">
        {Object.keys(labels).map((k) => (
          <Field key={k} label={t(labels[k][0], labels[k][1])}>
            <Input value={vals[k]} onChange={(e) => setVals({ ...vals, [k]: e.target.value })} className="h-9" />
          </Field>
        ))}
      </div>
      <Button className="mt-3" variant="primary" onClick={() => m.mutate({ changes: Object.fromEntries(Object.entries(vals).map(([k, v]) => [k, Number(v) || 0])) })}>
        {t("Перерахувати", "Recalculate")}
      </Button>
      {m.error && <ErrorState error={m.error} className="mt-3" />}
      {m.data && (
        <table className="mt-3 text-[13.5px]">
          <thead>
            <tr className="text-muted"><th className="pr-6 text-left">{t("горизонт", "horizon")}</th><th className="pr-6 text-right">{t("зараз", "now")}</th><th className="text-right">{t("сценарій", "scenario")}</th></tr>
          </thead>
          <tbody>
            {H.map((h) => (
              <tr key={h}><td className="pr-6">{h} {t("міс.", "months")}</td><td className="pr-6 text-right">{pct(m.data.before[h], locale)}</td><td className="text-right">{pct(m.data.after[h], locale)}</td></tr>
            ))}
          </tbody>
        </table>
      )}
    </Panel>
  );
}
