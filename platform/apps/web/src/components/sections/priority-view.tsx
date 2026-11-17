"use client";

import { useCallback, useState } from "react";
import { axis, base, EChart, type Tokens } from "@/components/charts/echart";
import { DataTable } from "@/components/data/data-table";
import { Reveal, Stagger, Swap } from "@/components/motion/reveal";
import { Badge, ErrorState, Field, Kpi, Loading, PageHeader, Panel, Segmented, Toolbar, Why } from "@/components/ui/primitives";
import { useApi } from "@/lib/api";
import { date, num } from "@/lib/format";
import { usePrefs } from "@/lib/prefs";

type Row = { ties: number; name: string; edrpou: string; bids: number; wins: number; buyers: number; contact_partners: number; owner_tie: boolean; quiet_pair: boolean; favoured: boolean; first_d: string | null };
type Resp = { distribution: { ties: number; companies: number }[]; total: number; rows: Row[] };

export function PriorityView() {
  const { t, locale } = usePrefs();
  const [mt, setMt] = useState(2);
  const q = useApi<Resp>("/review-priority", { min_ties: mt });

  const dist = useCallback(
    (tk: Tokens) => {
      const d = q.data?.distribution ?? [];
      const col = [tk.warn, tk.serious, tk.crit, tk.crit];
      return {
        ...base(tk),
        grid: { left: 8, right: 8, top: 24, bottom: 8, containLabel: true },
        tooltip: { ...(base(tk).tooltip as object), trigger: "item", formatter: (p: { name: string; value: number }) => `${p.name}: ${num(p.value, locale)}` },
        xAxis: { type: "category", data: d.map((x) => `${x.ties} ${t("зв.", "ties")}`), ...axis(tk, { splitLine: { show: false } }) },
        yAxis: { type: "log", ...axis(tk), name: t("компаній (лог. шкала)", "companies (log scale)"), nameTextStyle: { color: tk.muted, align: "left" } },
        series: [{ type: "bar", barMaxWidth: 54, data: d.map((x, i) => ({ value: x.companies, itemStyle: { color: col[i], borderRadius: [4, 4, 0, 0] } })), label: { show: true, position: "top", color: tk.ink2, formatter: (p: { value: number }) => num(p.value, locale) } }],
      };
    },
    [q.data, t, locale],
  );

  const yes = (v: boolean) => (v ? <Badge tone="warn">{t("так", "yes")}</Badge> : "–");
  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow={t("Нагляд · 8", "Enforcement · 8")}
        title={t("Наскільки незвичайна компанія? Пріоритет перевірки", "How unusual is a company? Review priority")}
        lede={t(
          "Не ймовірність корупції. Позначка рахує зв'язки: спільний власник, спільний телефон/e-mail з конкурентом, «тиха пара», обраний постачальник. Перевірено наперед: ознаки до 2023 р., рішення АМКУ з 2023 р.",
          "Not a probability of corruption. The flag counts ties: a shared owner, a shared phone or email with a rival, a quiet pair, a favoured supplier. Tested forward: signals before 2023, AMCU decisions from 2023.",
        )}
      />
      <Stagger className="grid grid-cols-1 gap-3 md:grid-cols-3">
        <Kpi value="2.6x" label={t("1+ зв'язок: пізніше покарані", "1+ tie: later sanctioned")} sub="7.12% vs 2.77%" source="research" />
        <Kpi value="3.9x" label={t("2+ зв'язки: пізніше покарані", "2+ ties: later sanctioned")} sub="13.21% vs 3.42%" source="research" />
        <Kpi value="6.5%" compare="vs 3.0%" label={t("за однакового розміру фірми", "at the same firm size")} sub={t("не просто великі фірми", "not just big firms")} source="research" />
      </Stagger>
      <Toolbar>
        <Field label={t("Мінімум зв'язків", "Minimum ties")}>
          <Segmented label="min ties" value={mt} onChange={setMt} options={[1, 2, 3].map((v) => ({ value: v, label: String(v) }))} />
        </Field>
      </Toolbar>
      {q.error && <ErrorState error={q.error} />}
      {q.isLoading && <Loading label="…" />}
      {q.data && (
        <Swap k={String(mt)} className="grid grid-cols-1 gap-5 xl:grid-cols-[1fr_2fr]">
          <Panel title={t("Компанії за кількістю зв'язків", "Companies by number of ties")}>
            <EChart option={dist} height={320} label={t("Розподіл зв'язків", "Distribution of ties")} table={{ columns: [t("зв'язків", "ties"), t("компаній", "companies")], rows: q.data.distribution.map((d) => [d.ties, d.companies]) }} />
          </Panel>
          <Reveal>
            <Panel title={t(`${num(q.data.total, locale)} компаній із ${mt}+ зв'язками`, `${num(q.data.total, locale)} companies with ${mt}+ ties`)}>
              <DataTable
                rows={q.data.rows}
                filename="review_priority.csv"
                dense
                cols={[
                  { key: "ties", label: t("Зв'язки", "Ties"), align: "right", render: (r) => <Badge tone={r.ties >= 2 ? "crit" : "warn"}>{r.ties}</Badge> },
                  { key: "name", label: t("Назва", "Name"), href: (r) => `/company/${r.edrpou}` },
                  { key: "edrpou", label: "EDRPOU" },
                  { key: "bids", label: t("Заявок", "Bids"), align: "right", render: (r) => num(r.bids, locale) },
                  { key: "wins", label: t("Перемог", "Wins"), align: "right", render: (r) => num(r.wins, locale) },
                  { key: "contact_partners", label: t("Контакт", "Contact"), align: "right" },
                  { key: "owner_tie", label: t("Власник", "Owner"), render: (r) => yes(r.owner_tie) },
                  { key: "quiet_pair", label: t("Тиха пара", "Quiet pair"), render: (r) => yes(r.quiet_pair) },
                  { key: "favoured", label: t("Фаворит", "Favoured"), render: (r) => yes(r.favoured) },
                  { key: "first_d", label: t("Перша поява", "First seen"), render: (r) => date(r.first_d, locale) },
                ]}
              />
            </Panel>
          </Reveal>
        </Swap>
      )}
      <Why>
        {t(
          "Версію 2 обрано після невдачі версії 1 на тій самій перевірці, тож її цифри оптимістичні; чиста перевірка потребує рішень АМКУ 2027 року. «Обраний постачальник» не входив до перевірки наперед.",
          "Version 2 was chosen after version 1 failed the same test, so its numbers are optimistic; a clean check needs AMCU decisions from 2027. 'Favoured supplier' was not part of the forward test.",
        )}
      </Why>
    </div>
  );
}
