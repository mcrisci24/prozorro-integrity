"use client";

import { useCallback, useMemo, useState } from "react";
import { axis, base, EChart, type Tokens } from "@/components/charts/echart";
import { DataTable } from "@/components/data/data-table";
import { Reveal, Stagger } from "@/components/motion/reveal";
import { ErrorState, Field, Kpi, Loading, PageHeader, Panel, Range, Segmented, Select, Why } from "@/components/ui/primitives";
import { useApi } from "@/lib/api";
import { num, pct } from "@/lib/format";
import { usePrefs } from "@/lib/prefs";

type Card = Record<string, string | number | null> & { key: string; name: string };
type Cards = { models: Card[]; comparison: { name: string; family: string; roc_auc: number }[]; dasu_codes: Record<string, Record<string, number | string>[]> };
type Detail = { card: Card; thresholds: Card[]; curves: { roc: { x: number; y: number }[]; pr: { x: number; y: number }[]; calibration: { x: number; y: number }[] } };

const n = (v: unknown) => (typeof v === "number" ? v : Number(v));

export function ModelsView() {
  const { t, locale } = usePrefs();
  const c = useApi<Cards>("/models");
  const [pick, setPick] = useState<string | null>(null);
  const key = pick ?? c.data?.models[0]?.key ?? null;
  const d = useApi<Detail>(key ? `/models/${key}` : null);
  const [ti, setTi] = useState<number | null>(null);
  const [ver, setVer] = useState("dasu_dashboard");

  const th = useMemo(() => d.data?.thresholds ?? [], [d.data]);
  const defIdx = useMemo(() => {
    if (!d.data || !th.length) return 0;
    const target = n(d.data.card.threshold);
    if (Number.isNaN(target)) return Math.floor(th.length / 2);
    let best = 0;
    th.forEach((r, i) => { if (Math.abs(n(r.threshold) - target) < Math.abs(n(th[best].threshold) - target)) best = i; });
    return best;
  }, [d.data, th]);
  const idx = ti ?? defIdx;
  const m: Card | undefined = th.length ? th[Math.min(idx, th.length - 1)] : d.data?.card;

  const cm = useCallback(
    (tk: Tokens) => {
      if (!m) return {};
      const v = [[0, 0, n(m.tp)], [1, 0, n(m.fn)], [0, 1, n(m.fp)], [1, 1, n(m.tn)]];
      const lab = ["TP", "FN", "FP", "TN"];
      return {
        ...base(tk),
        grid: { left: 8, right: 8, top: 8, bottom: 8, containLabel: true },
        xAxis: { type: "category", data: [t("позначено", "flagged"), t("не позначено", "not flagged")], ...axis(tk, { splitLine: { show: false } }), position: "top" },
        yAxis: { type: "category", data: [t("справді позитивні", "actually positive"), t("справді негативні", "actually negative")], inverse: true, ...axis(tk, { splitLine: { show: false } }) },
        visualMap: { show: false, min: 0, max: Math.max(...v.map((x) => x[2])), inRange: { color: [tk.surface, "#256abf"] } },
        series: [{ type: "heatmap", data: v, itemStyle: { borderColor: tk.surface, borderWidth: 3, borderRadius: 6 }, label: { show: true, color: tk.ink, fontSize: 14, textBorderColor: tk.surface, textBorderWidth: 3, formatter: (p: { dataIndex: number; value: number[] }) => `${lab[p.dataIndex]}\n${num(p.value[2], locale)}` } }],
      };
    },
    [m, t, locale],
  );

  const curve = useCallback(
    (kind: "roc" | "pr") => (tk: Tokens) => {
      const cv = d.data?.curves[kind] ?? [];
      const card = d.data?.card;
      const point = m ? (kind === "roc" ? [n(m.fpr), n(m.recall_tpr)] : [n(m.recall_tpr), n(m.precision)]) : null;
      const ref = kind === "roc" ? [[0, 0], [1, 1]] : [[0, n(card?.base_rate)], [1, n(card?.base_rate)]];
      return {
        ...base(tk),
        grid: { left: 8, right: 12, top: 30, bottom: 28, containLabel: true },
        legend: { ...(base(tk).legend as object) },
        tooltip: { ...(base(tk).tooltip as object), trigger: "axis", valueFormatter: (v: number) => num(v, locale, 3) },
        xAxis: { type: "value", min: 0, max: 1, ...axis(tk), name: kind === "roc" ? "FPR" : t("повнота", "recall"), nameLocation: "middle", nameGap: 22 },
        yAxis: { type: "value", min: 0, max: 1, ...axis(tk), name: kind === "roc" ? "TPR" : t("точність", "precision") },
        series: [
          { name: kind === "roc" ? t("випадково", "chance") : t("базова частка", "base rate"), type: "line", data: ref, showSymbol: false, lineStyle: { color: tk.muted, type: "dotted" } },
          { name: kind === "roc" ? `AUC ${num(n(card?.roc_auc), locale, 3)}` : `PR AUC ${num(n(card?.pr_auc), locale, 3)}`, type: "line", data: cv.map((p) => [p.x, p.y]), showSymbol: false, lineStyle: { color: kind === "roc" ? tk.s1 : tk.s3, width: 2 } },
          ...(point ? [{ name: t("обраний поріг", "chosen threshold"), type: "scatter", data: [point], symbolSize: 12, itemStyle: { color: tk.s2, borderColor: tk.surface, borderWidth: 2 } }] : []),
        ],
      };
    },
    [d.data, m, t, locale],
  );

  const calib = useCallback(
    (tk: Tokens) => ({
      ...base(tk),
      grid: { left: 8, right: 12, top: 30, bottom: 28, containLabel: true },
      legend: { ...(base(tk).legend as object) },
      xAxis: { type: "value", min: 0, max: 1, ...axis(tk), name: t("передбачена ймовірність", "predicted probability"), nameLocation: "middle", nameGap: 22 },
      yAxis: { type: "value", min: 0, max: 1, ...axis(tk), name: t("фактична частка", "observed rate") },
      series: [
        { name: t("ідеально", "perfect"), type: "line", data: [[0, 0], [1, 1]], showSymbol: false, lineStyle: { color: tk.muted, type: "dotted" } },
        { name: `Brier ${num(n(d.data?.card.brier), locale, 3)}`, type: "line", data: (d.data?.curves.calibration ?? []).map((p) => [p.x, p.y]), symbolSize: 8, lineStyle: { color: tk.s1, width: 2 }, itemStyle: { color: tk.s1 } },
      ],
    }),
    [d.data, t, locale],
  );

  const comparison = useCallback(
    (tk: Tokens) => {
      const cp = c.data?.comparison ?? [];
      return {
        ...base(tk),
        grid: { left: 8, right: 48, top: 8, bottom: 28, containLabel: true },
        tooltip: { ...(base(tk).tooltip as object), trigger: "item", formatter: (p: { dataIndex: number }) => `${cp[p.dataIndex].name}<br/>${cp[p.dataIndex].family}<br/>AUC ${num(cp[p.dataIndex].roc_auc, locale, 3)}` },
        xAxis: { type: "value", min: 0.5, max: 0.85, ...axis(tk), name: t("AUC на рівні фірми (тест)", "firm-level AUC (test)"), nameLocation: "middle", nameGap: 22 },
        yAxis: { type: "category", data: cp.map((x) => x.name), ...axis(tk, { splitLine: { show: false } }), axisLabel: { color: tk.ink2, fontSize: 11 } },
        series: [{ type: "bar", barMaxWidth: 16, data: cp.map((x) => x.roc_auc), itemStyle: { color: tk.s1, borderRadius: [0, 4, 4, 0] }, label: { show: true, position: "right", color: tk.ink2, formatter: (p: { value: number }) => num(p.value, locale, 3) } }],
      };
    },
    [c.data, t, locale],
  );

  const P = (v: unknown, dg = 1) => (v === null || v === undefined || Number.isNaN(n(v)) ? "–" : pct(n(v), locale, dg));
  const F = (v: unknown, dg = 3) => (v === null || v === undefined || Number.isNaN(n(v)) ? "–" : num(n(v), locale, dg));

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow={t("Метод · 9", "Method · 9")}
        title={t("Наскільки добре працюють моделі", "How well the models work")}
        lede={t(
          "Кожну модель і правило перевірено на даних, яких вони не бачили: пізніший період, інші фірми або незалежна мітка (рішення АМКУ, висновки ДАСУ).",
          "Every model and rule is tested on data it did not see: a later period, other firms, or an outside label (AMCU decisions, DASU findings).",
        )}
      />
      <Stagger className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <Kpi value="GLM" label={t("логістична регресія (біноміальна, логіт)", "logistic regression (binomial, logit link)")} sub={t("коди ДАСУ, прогноз АМКУ, хто виграє. Метод максимальної правдоподібності, L2.", "DASU codes, AMCU forecast, who wins. Maximum likelihood, L2 penalty.")} />
        <Kpi value="Poisson" label={t("тест Пуассона + контроль FDR", "Poisson test + false-discovery control")} sub={t("фаворитизм: очікувані перемоги з поведінки постачальника деінде", "favoritism: expected wins from the supplier's record elsewhere")} />
        <Kpi value={t("Правила", "Rules")} label={t("без навчених параметрів", "no fitted parameters")} sub={t("рівні перевірки, позначка пріоритету: прозорі, легко пояснити", "review tiers, priority flag: transparent, easy to explain")} />
        <Kpi value={t("Порівняно", "Compared")} label={t("ліс, бустинг, нейромережі", "forest, boosting, neural nets")} sub={t("перевірено в C12: не кращі за логістичну регресію; у дашборді не використовуються", "tested in C12: no better than logistic regression; not used in the dashboard")} />
      </Stagger>
      {c.error && <ErrorState error={c.error} />}
      {c.isLoading && <Loading label="…" />}
      {c.data && (
        <Reveal>
          <Panel title={t("Усі показники", "All the measures")}>
            <DataTable
              rows={c.data.models}
              filename="model_cards.csv"
              cols={[
                { key: "name", label: t("Модель", "Model") },
                { key: "family", label: t("Сімейство", "Family") },
                { key: "n_test", label: t("тест, n", "test n"), align: "right", render: (r) => F(r.n_test, 0) },
                { key: "base_rate", label: t("частка позитивних", "base rate"), align: "right", render: (r) => P(r.base_rate) },
                { key: "roc_auc", label: "ROC AUC", align: "right", render: (r) => F(r.roc_auc) },
                { key: "pr_auc", label: "PR AUC", align: "right", render: (r) => F(r.pr_auc) },
                { key: "precision", label: t("точність", "precision"), align: "right", render: (r) => P(r.precision) },
                { key: "recall_tpr", label: t("повнота", "recall"), align: "right", render: (r) => P(r.recall_tpr) },
                { key: "f1", label: "F1", align: "right", render: (r) => F(r.f1) },
                { key: "fpr", label: "FPR", align: "right", render: (r) => P(r.fpr, 2) },
                { key: "mcc", label: "MCC", align: "right", render: (r) => F(r.mcc) },
                { key: "brier", label: "Brier", align: "right", render: (r) => F(r.brier) },
                { key: "on_dashboard", label: t("У консолі", "In console") },
              ]}
            />
          </Panel>
        </Reveal>
      )}
      {c.data && (
        <Panel title={t("Розібрати одну модель", "Inspect one model")} subtitle={d.data ? `${d.data.card.family} · ${t("мітка", "label")}: ${d.data.card.label} · ${d.data.card.test_design}` : undefined}>
          <div className="mb-4 grid grid-cols-1 gap-3 lg:grid-cols-2">
            <Field label={t("Модель", "Model")}>
              <Select value={key ?? ""} onChange={(e) => { setPick(e.target.value); setTi(null); }}>
                {c.data.models.map((x) => <option key={x.key} value={x.key}>{x.name}</option>)}
              </Select>
            </Field>
            {th.length > 0 && (
              <Field label={t("Поріг (вище порогу = позначено)", "Threshold (at or above = flagged)")}>
                <Range label="threshold" min={0} max={th.length - 1} value={idx} onChange={setTi} format={(i) => num(n(th[i]?.threshold), locale, 3)} />
              </Field>
            )}
          </div>
          {d.isLoading && <Loading label="…" />}
          {m && (
            <>
              <Stagger className="grid grid-cols-2 gap-3 lg:grid-cols-5">
                <Kpi value={P(m.precision)} label={t("точність", "precision")} sub={t("з позначених, справді позитивні", "of those flagged, truly positive")} />
                <Kpi value={P(m.recall_tpr)} label={t("повнота / TPR", "recall / TPR")} sub={t("з усіх позитивних, знайдено", "of all positives, found")} />
                <Kpi value={F(m.f1)} label="F1" sub={t("баланс точності й повноти", "balance of precision and recall")} />
                <Kpi value={P(m.fpr, 2)} label="FPR" sub={t("з негативних, хибно позначено", "of negatives, wrongly flagged")} />
                <Kpi value={Number.isNaN(n(m.lift)) ? "–" : `${num(n(m.lift), locale, 1)}x`} label={t("підйом", "lift")} sub={t("точність / базова частка", "precision / base rate")} />
              </Stagger>
              <div className="mt-5 grid grid-cols-1 gap-5 lg:grid-cols-3">
                <div><div className="mb-1 text-[13px] font-medium text-ink">{t("Матриця помилок", "Confusion matrix")}</div><EChart option={cm} height={280} label="Confusion matrix" /></div>
                {d.data && d.data.curves.roc.length > 0 ? (
                  <>
                    <div><div className="mb-1 text-[13px] font-medium text-ink">ROC</div><EChart option={curve("roc")} height={280} label="ROC curve" /></div>
                    <div><div className="mb-1 text-[13px] font-medium text-ink">{t("Точність-повнота", "Precision-recall")}</div><EChart option={curve("pr")} height={280} label="PR curve" /></div>
                  </>
                ) : (
                  <p className="text-[13px] text-muted lg:col-span-2">{t("Для правил немає кривих: є лише одна точка (вище).", "Rules have no curves: they have one operating point (above).")}</p>
                )}
              </div>
              {d.data && d.data.curves.calibration.length > 0 && (
                <div className="mt-5"><div className="mb-1 text-[13px] font-medium text-ink">{t("Калібрування: чи відповідають ймовірності дійсності", "Calibration: do the probabilities match reality")}</div><EChart option={calib} height={300} label="Calibration" /></div>
              )}
              {d.data?.card.notes && <p className="mt-3 text-[12.5px] text-muted">{t("Примітка", "Note")}: {String(d.data.card.notes)}</p>}
            </>
          )}
        </Panel>
      )}
      {c.data && Object.keys(c.data.dasu_codes).length > 0 && (
        <Panel title={t("Коди ДАСУ, кожен окремо", "DASU codes, one by one")} actions={<Segmented label="version" value={ver} onChange={setVer} options={[{ value: "dasu_dashboard", label: t("у консолі", "in the console") }, { value: "dasu_full", label: t("повна (C6)", "full (C6)") }]} />}>
          <DataTable
            rows={c.data.dasu_codes[ver] ?? []}
            searchable={false}
            cols={[
              { key: "code", label: t("Код", "Code") },
              { key: "n_test", label: "n", align: "right" },
              { key: "prevalence", label: t("поширеність", "prevalence"), align: "right", render: (r) => P(r.prevalence) },
              { key: "roc_auc", label: "ROC AUC", align: "right", render: (r) => F(r.roc_auc) },
              { key: "pr_auc", label: "PR AUC", align: "right", render: (r) => F(r.pr_auc) },
              { key: "precision", label: t("точність", "precision"), align: "right", render: (r) => P(r.precision) },
              { key: "recall_tpr", label: t("повнота", "recall"), align: "right", render: (r) => P(r.recall_tpr) },
              { key: "f1", label: "F1", align: "right", render: (r) => F(r.f1) },
            ]}
          />
        </Panel>
      )}
      {c.data && c.data.comparison.length > 0 && (
        <Panel title={t("Сім алгоритмів на одній задачі (C12)", "Seven learners on one task (C12)")}>
          <EChart option={comparison} height={320} label="Learner comparison" />
          <Why className="mt-3">{t("Найкращий алгоритм, випадковий ліс (0,762), лише на 0,010 AUC кращий за логістичну регресію (0,752); нейромережі на рівні регресії, градієнтний бустинг гірший (0,730 і 0,662). Обмеження не в алгоритмі, а в мітці: рішення АМКУ значною мірою передбачає розмір фірми.", "The best learner, a random forest (0.762), beats logistic regression (0.752) by only 0.010 AUC; the neural networks match the regression and gradient boosting does worse (0.730 and 0.662). The limit is not the algorithm but the label: AMCU decisions are largely predicted by firm size.")}</Why>
        </Panel>
      )}
      <Panel title={t("Що означає кожен показник", "What each measure means")}>
        <ul className="grid grid-cols-1 gap-x-8 gap-y-2 text-[13.5px] leading-relaxed text-ink-2 md:grid-cols-2">
          <li><b className="text-ink">{t("Точність", "Precision")}</b>: {t("з позначених випадків яка частка справді позитивна.", "of the cases flagged, the share that are truly positive.")}</li>
          <li><b className="text-ink">{t("Повнота (TPR)", "Recall (TPR)")}</b>: {t("з усіх справжніх позитивних яку частку знайдено.", "of all the true positives, the share found.")}</li>
          <li><b className="text-ink">F1</b>: {t("середнє гармонійне точності й повноти.", "the harmonic mean of precision and recall.")}</li>
          <li><b className="text-ink">FPR</b>: {t("з усіх негативних яку частку помилково позначено.", "of all the negatives, the share wrongly flagged.")}</li>
          <li><b className="text-ink">ROC AUC</b>: {t("імовірність, що випадковий позитивний отримає вищу оцінку, ніж випадковий негативний.", "the chance a random positive gets a higher score than a random negative.")}</li>
          <li><b className="text-ink">PR AUC</b>: {t("площа під кривою точність-повнота; порівнювати з базовою часткою.", "area under the precision-recall curve; compare it with the base rate.")}</li>
          <li><b className="text-ink">Brier</b>: {t("середня квадратична помилка ймовірності (менше = краще).", "mean squared error of the probabilities (lower is better).")}</li>
          <li><b className="text-ink">MCC</b>: {t("кореляція між позначками й мітками, стійка до рідкісних позитивних.", "correlation between flags and labels, robust when positives are rare.")}</li>
          <li><b className="text-ink">{t("Підйом", "Lift")}</b>: {t("у скільки разів точність вища за базову частку.", "how many times the precision exceeds the base rate.")}</li>
          <li><b className="text-ink">{t("«Найкращий F1 на тесті»", "'Best F1 on test'")}</b>: {t("обрано на тих самих даних, тому оптимістичний.", "chosen on the same data it is scored on, so it is optimistic.")}</li>
        </ul>
      </Panel>
    </div>
  );
}
