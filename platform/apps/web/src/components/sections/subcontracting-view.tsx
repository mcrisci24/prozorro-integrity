"use client";

import { useRouter } from "next/navigation";
import { useCallback } from "react";
import { base, EChart, type Tokens } from "@/components/charts/echart";
import { Reveal, Stagger } from "@/components/motion/reveal";
import { ErrorState, Kpi, Loading, PageHeader, Panel, Why } from "@/components/ui/primitives";
import { useApi } from "@/lib/api";
import { num } from "@/lib/format";
import { usePrefs } from "@/lib/prefs";

type Resp = {
  nodes: { id: string; label: string; sole_trader: boolean; middle: boolean }[];
  links: { source: string; target: string; lots: number; rival_same_lot: boolean }[];
  kpis: { links: number; sole_trader_subs: number; middle_firms: number; named_rival: number };
};

export function SubcontractingView() {
  const { t, locale } = usePrefs();
  const router = useRouter();
  const q = useApi<Resp>("/subcontracting");

  const option = useCallback(
    (tk: Tokens) => {
      const d = q.data;
      if (!d) return {};
      const lab = Object.fromEntries(d.nodes.map((n) => [n.id, `${n.label}${n.sole_trader && !/ФОП|Sole trader/.test(n.label) ? t(" (ФОП)", " (sole trader)") : ""}`]));
      return {
        ...base(tk),
        tooltip: {
          ...(base(tk).tooltip as object),
          trigger: "item",
          formatter: (p: { dataType: string; data: { source?: string; target?: string; value?: number; name?: string } }) =>
            p.dataType === "edge" ? `${lab[p.data.source!]} → ${lab[p.data.target!]}<br/>${p.data.value} ${t("лотів", "lots")}` : `${lab[p.data.name!]} · ${p.data.name}`,
        },
        series: [
          {
            type: "sankey",
            left: 8,
            right: 180,
            top: 8,
            bottom: 8,
            nodeGap: 10,
            nodeWidth: 12,
            draggable: true,
            emphasis: { focus: "adjacency" },
            data: d.nodes.map((n) => ({ name: n.id, itemStyle: { color: n.middle ? tk.s3 : n.sole_trader ? tk.s2 : tk.s1, borderColor: tk.surface } })),
            links: d.links.map((l) => ({ source: l.source, target: l.target, value: l.lots, lineStyle: { color: l.rival_same_lot ? "rgba(208,59,59,.55)" : "rgba(57,135,229,.28)" } })),
            label: { color: tk.ink2, fontSize: 11, formatter: (p: { name: string }) => lab[p.name] },
            lineStyle: { curveness: 0.5 },
          },
        ],
      };
    },
    [q.data, t],
  );

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow={t("Скринінг · 7", "Screens · 7")}
        title={t("Куди йде робота після перемоги", "Where the work goes after the win")}
        lede={t(
          "ОЕСР: «переможець передає роботу тим, хто програв» це класична ознака змови. Prozorro бачить лише заявлених субпідрядників; фактичний субпідряд після договору не фіксується. Ось що видно вже зараз.",
          "OECD: 'the winner subcontracts to the losers' is a classic collusion sign. Prozorro sees only declared subcontractors; actual post-award subcontracting is not recorded. This is what is visible already.",
        )}
      />
      {q.error && <ErrorState error={q.error} />}
      {q.isLoading && <Loading label={t("Розбираємо субпідряд…", "Tracing subcontractors…")} />}
      {q.data && (
        <>
          <Reveal>
            <Panel
              title={t("Ланцюги субпідряду: переможець → субпідрядник → далі", "Subcontract chains: winner → subcontractor → onward")}
              subtitle={t("Зелені вузли: посередники, які самі передають роботу далі. Червоні потоки: субпідрядник змагався на тому ж лоті.", "Green nodes: middle firms that pass work on again. Red flows: the subcontractor bid on the same lot.")}
            >
              <EChart
                option={option}
                height={620}
                label={t("Санкі-діаграма ланцюгів субпідряду", "Sankey of subcontract chains")}
                onEvent={{ name: "click", handler: (p) => { const d = p as { dataType: string; name: string }; if (d.dataType === "node") router.push(`/company/${d.name}`); } }}
                table={{ columns: [t("Переможець", "Winner"), t("Субпідрядник", "Subcontractor"), t("Лотів", "Lots"), t("Суперник на лоті", "Rival on lot")], rows: q.data.links.map((l) => [l.source, l.target, l.lots, l.rival_same_lot ? t("так", "yes") : ""]) }}
              />
            </Panel>
          </Reveal>
          <Stagger className="grid grid-cols-2 gap-3 xl:grid-cols-4">
            <Kpi value={num(q.data.kpis.links, locale)} label={t("зв'язків «переможець → субпідрядник»", "winner → subcontractor links")} source="live" />
            <Kpi value={num(q.data.kpis.sole_trader_subs, locale)} label={t("субпідрядник ФОП", "subcontractor is a sole trader")} source="live" />
            <Kpi value={num(q.data.kpis.middle_firms, locale)} label={t("посередників у ланцюгах", "middle firms in chains")} source="live" />
            <Kpi value={num(q.data.kpis.named_rival, locale)} label={t("названо конкурента з того ж лота", "named a rival from the same lot")} source="live" />
          </Stagger>
          <div className="rounded-2xl p-5 hairline" style={{ boxShadow: "inset 0 0 0 1.5px var(--ua-yellow)" }}>
            <b className="text-ink">{t("Малий бізнес бачить посередника першим.", "Small firms see the middleman first.")}</b>{" "}
            <span className="text-ink-2">{t("Повідомити анонімно, вказавши ID тендера Prozorro:", "Report anonymously, citing the Prozorro tender ID:")}</span>{" "}
            <a className="text-s1 hover:underline" href="https://whistleblowers.nazk.gov.ua/" target="_blank" rel="noreferrer noopener">{t("Портал викривачів НАЗК", "NAZK whistleblower portal")}</a> ·{" "}
            <a className="text-s1 hover:underline" href="https://amcu.gov.ua/" target="_blank" rel="noreferrer noopener">{t("АМКУ: звільнення від відповідальності", "AMCU leniency programme")}</a>
          </div>
          <Why>{t("Задекларований субпідряд не є порушенням. Червоний потік це привід перевірити, чи переможець не ділить роботу з тим, хто програв.", "Declared subcontracting is not a violation. A red flow is a reason to check whether the winner shares the work with a loser.")}</Why>
        </>
      )}
    </div>
  );
}
