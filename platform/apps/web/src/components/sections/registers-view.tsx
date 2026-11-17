"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { useCallback, useMemo, useState } from "react";
import { base, EChart, type Tokens } from "@/components/charts/echart";
import { DataTable } from "@/components/data/data-table";
import { Reveal, Stagger } from "@/components/motion/reveal";
import { NetworkGraph } from "@/components/network/network-graph";
import { Badge, Button, ErrorState, Field, Input, Kpi, Loading, PageHeader, Panel, Select, Why } from "@/components/ui/primitives";
import { CaseActions } from "@/components/xray/case-actions";
import { api, useApi } from "@/lib/api";
import { date, num, uahShort } from "@/lib/format";
import { usePrefs } from "@/lib/prefs";
import { useQueryClient } from "@tanstack/react-query";

type Node = { id: string; label: string; person: boolean; amcu: boolean; kind: string };
type Company = {
  kind: "company"; code: string; name: string;
  badges: { registered: string | null; status: string | null; amcu_n: number; amcu_last: string | null; successors: string[]; successor_of: string[]; review_ties: number | null };
  kpis: { bids: number; wins: number; won: number; buyers: number };
  people: { name: string; role: string }[];
  graph: { nodes: Node[]; edges: { a: string; b: string; kind: string }[] };
  other_companies: { edrpou: string; name: string; amcu: boolean }[];
};
type Person = {
  kind: "person"; label: string; query: string;
  companies: { edrpou: string; name: string; amcu: boolean }[];
  officer_at: { buyer_id: string; buyer: string; tenders: number; first: string; last: string }[];
  convictions: Record<string, string>[];
  badges: { companies: number; officer_tenders: number; convictions: number };
  graph: { nodes: Node[]; edges: { a: string; b: string; kind: string }[] };
};

export function EntityBadges({ c }: { c: Company }) {
  const { t, locale } = usePrefs();
  const b = c.badges;
  return (
    <div className="flex flex-wrap gap-1.5">
      {b.registered && <Badge>{t("зареєстровано", "registered")} {date(b.registered, locale)}</Badge>}
      {b.status && <Badge>{b.status}</Badge>}
      {b.amcu_n > 0 && <Badge tone="crit">⚠ {t("АМКУ", "AMCU")}: {b.amcu_n} · {date(b.amcu_last, locale)}</Badge>}
      {b.successors.length > 0 && <Badge tone="crit">↪ {t(`наступники після рішення АМКУ: ${b.successors.length}`, `successor firms after its AMCU decision: ${b.successors.length}`)}</Badge>}
      {b.successor_of.length > 0 && <Badge tone="crit">↩ {t("наступник покараної фірми", "successor of a sanctioned firm")} · {b.successor_of.slice(0, 4).join(", ")}</Badge>}
      {b.review_ties !== null && <Badge tone={b.review_ties >= 2 ? "crit" : b.review_ties ? "warn" : "neutral"}>🚩 {t(`пріоритет перевірки: ${b.review_ties} з 4 зв'язків`, `review priority: ${b.review_ties} of 4 ties`)}</Badge>}
    </div>
  );
}

export function CompanyBlock({ c }: { c: Company }) {
  const { t, locale } = usePrefs();
  const router = useRouter();
  const kinds = useMemo(() => ({ role: { label: t("засновник / керівник", "founder / director"), color: "s1" as const }, other: { label: t("інші компанії цієї особи", "the person's other companies"), color: "s3" as const } }), [t]);
  return (
    <div className="space-y-5">
      <Stagger className="grid grid-cols-2 gap-3 xl:grid-cols-4">
        <Kpi value={num(c.kpis.bids, locale)} label={t("заявок", "bids")} source="live" />
        <Kpi value={num(c.kpis.wins, locale)} label={t("перемог", "wins")} source="live" />
        <Kpi value={uahShort(c.kpis.won, locale)} label={t("сума перемог", "value won")} source="live" />
        <Kpi value={num(c.kpis.buyers, locale)} label={t("замовників", "buyers")} source="live" />
      </Stagger>
      <Panel title={t("Засновники, керівники та їхні інші компанії", "Founders, directors and their other companies")}>
        <NetworkGraph nodes={c.graph.nodes} edges={c.graph.edges} kinds={kinds} height={460} label={t("Граф власності", "Ownership graph")} onNodeClick={(n) => n.kind === "company" && router.push(`/company/${n.id}`)} />
      </Panel>
    </div>
  );
}

function Referrals() {
  const { t, locale } = usePrefs();
  const qc = useQueryClient();
  const r = useApi<{ rows: Record<string, string>[]; flows: { from: string; to: string; n: number }[] }>("/workspace/referrals");
  const [f, setF] = useState({ from_body: "ДАСУ/DASU", to_body: "АМКУ/AMCU", ref_id: "", note: "" });
  const save = async () => {
    if (!f.ref_id) return;
    await api("/workspace/referrals", { method: "POST", json: f });
    setF({ ...f, ref_id: "", note: "" });
    qc.invalidateQueries({ queryKey: ["/workspace/referrals"] });
  };
  const sankey = useCallback(
    (tk: Tokens) => {
      const fl = r.data?.flows ?? [];
      const names = Array.from(new Set(fl.flatMap((x) => [x.from, x.to])));
      return {
        ...base(tk),
        tooltip: { ...(base(tk).tooltip as object), trigger: "item" },
        series: [{ type: "sankey", left: 8, right: 120, data: names.map((n) => ({ name: n, itemStyle: { color: tk.s1 } })), links: fl.map((x) => ({ source: x.from, target: x.to, value: x.n })), lineStyle: { color: "source", opacity: 0.35 }, label: { color: tk.ink2 } }],
      };
    },
    [r.data],
  );
  const FROM = ["ДАСУ/DASU", "АМКУ/AMCU", "НАБУ/NABU", "НАЗК/NAZK", "Prozorro"];
  const TO = ["АМКУ/AMCU", "НАБУ/NABU", "ДАСУ/DASU", "НАЗК/NAZK", "Прокуратура/Prosecutor"];
  return (
    <Panel title={t("Журнал передачі справ ДАСУ → АМКУ → НАБУ", "Referral log DASU → AMCU → NABU")} subtitle={t("Зберігається у вашому робочому просторі, а не в даних дослідження.", "Kept in your workspace, not in the research data.")}>
      <div className="grid grid-cols-1 gap-2 md:grid-cols-[1fr_1fr_1.4fr_2fr_auto]">
        <Select aria-label="from" value={f.from_body} onChange={(e) => setF({ ...f, from_body: e.target.value })}>{FROM.map((x) => <option key={x}>{x}</option>)}</Select>
        <Select aria-label="to" value={f.to_body} onChange={(e) => setF({ ...f, to_body: e.target.value })}>{TO.map((x) => <option key={x}>{x}</option>)}</Select>
        <Input value={f.ref_id} onChange={(e) => setF({ ...f, ref_id: e.target.value })} placeholder={t("ID тендера / справи", "Tender / case ID")} />
        <Input value={f.note} onChange={(e) => setF({ ...f, note: e.target.value })} placeholder={t("Коди учасників і примітка", "Bidder codes and note")} />
        <Button onClick={save} variant="primary">{t("Записати", "Record")}</Button>
      </div>
      {!!r.data?.flows.length && <EChart option={sankey} height={220} label="Referral flows" className="mt-4" />}
      {!!r.data?.rows.length && <DataTable rows={r.data.rows} className="mt-3" cols={[{ key: "date", label: t("Дата", "Date"), render: (x) => date(x.date, locale) }, { key: "from", label: t("Від", "From") }, { key: "to", label: t("Кому", "To") }, { key: "id_ref", label: "ID" }, { key: "note", label: t("Примітка", "Note") }]} />}
    </Panel>
  );
}

export function RegistersView() {
  const { t, locale } = usePrefs();
  const sp = useSearchParams();
  const router = useRouter();
  const init = sp.get("q") ?? "";
  const [q, setQ] = useState(init);
  const [run, setRun] = useState(init);
  const r = useApi<Company | Person>(run.trim().length >= 3 ? "/registers/lookup" : null, { q: run });
  const kindsP = useMemo(() => ({ owns: { label: t("засновник / керівник", "founder / director"), color: "s1" as const }, officer: { label: t("уповноважена особа замовника", "contact officer for buyer"), color: "s2" as const } }), [t]);
  const go = () => {
    setRun(q);
    router.replace(`/registers?q=${encodeURIComponent(q)}`);
  };
  const d = r.data;

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow={t("Розслідування · 5", "Investigate · 5")}
        title={t("Одна особа, усі реєстри", "One entity, every register")}
        lede={t(
          "Реєстри поки не пов'язані кодами. Тут вони з'єднані: компанії, засновники, тендери, де особа була уповноваженою, рішення АМКУ та вироки, названі реєстром НАЗК.",
          "The registers are not yet connected by code. Here they are: companies, founders, tenders the person ran as an officer, AMCU decisions and convictions named by the NAZK register.",
        )}
      />
      <Panel>
        <Field label={t("ЄДРПОУ або повне ПІБ", "EDRPOU or full name")}>
          <div className="flex flex-col gap-2 sm:flex-row">
            <Input value={q} onChange={(e) => setQ(e.target.value)} onKeyDown={(e) => e.key === "Enter" && go()} placeholder="ЄДРПОУ / ПРІЗВИЩЕ ІМ'Я ПО БАТЬКОВІ" className="h-10" />
            <Button variant="primary" onClick={go}>{t("Знайти", "Look up")}</Button>
          </div>
        </Field>
      </Panel>
      {r.error && <ErrorState error={r.error} />}
      {r.isFetching && !d && <Loading label={t("Обходимо реєстри…", "Walking the registers…")} />}
      {d?.kind === "company" && (
        <Reveal className="space-y-4">
          <div className="flex flex-wrap items-end justify-between gap-3">
            <div>
              <h2 className="font-serif text-[26px] font-semibold text-ink">{d.name} <span className="font-mono text-[15px] text-muted">· {d.code}</span></h2>
              <div className="mt-2"><EntityBadges c={d} /></div>
            </div>
            <Button onClick={() => router.push(`/company/${d.code}`)}>{t("Повна справа компанії", "Full company case")}</Button>
          </div>
          <CompanyBlock c={d} />
        </Reveal>
      )}
      {d?.kind === "person" && (
        <Reveal className="space-y-4">
          <div className="flex flex-wrap items-end justify-between gap-3">
            <div>
              <h2 className="font-serif text-[26px] font-semibold text-ink">{d.label}</h2>
              <div className="mt-2 flex flex-wrap gap-1.5">
                <Badge>{d.badges.companies} {t("компаній", "companies")}</Badge>
                <Badge>{d.badges.officer_tenders} {t("тендерів як уповноважена особа", "tenders as officer")}</Badge>
                {d.badges.convictions > 0 && <Badge tone="crit">⚖ {d.badges.convictions} {t("вирок(и), реєстр НАЗК", "conviction(s), NAZK register")}</Badge>}
              </div>
            </div>
            <CaseActions kind="company" refId={d.query.slice(0, 80)} title={d.label} />
          </div>
          {d.graph.nodes.length > 1 && (
            <Panel title={t("Компанії та замовники цієї особи", "This person's companies and buyers")}>
              <NetworkGraph nodes={d.graph.nodes} edges={d.graph.edges} kinds={kindsP} height={440} label="Person graph" onNodeClick={(n) => n.kind === "company" ? router.push(`/company/${n.id}`) : n.kind === "buyer" && router.push(`/buyer/${n.id.slice(2)}`)} />
            </Panel>
          )}
          {d.officer_at.length > 0 && (
            <Panel title={t("Уповноважена особа замовників", "Contact officer for buyers")}>
              <DataTable rows={d.officer_at} cols={[{ key: "buyer", label: t("Замовник", "Buyer"), href: (x) => `/buyer/${x.buyer_id}` }, { key: "tenders", label: t("Тендерів", "Tenders"), align: "right" }, { key: "first", label: t("Перший", "First"), render: (x) => date(x.first, locale) }, { key: "last", label: t("Останній", "Last"), render: (x) => date(x.last, locale) }]} />
            </Panel>
          )}
          {d.convictions.length > 0 && (
            <Panel title={t("Вироки (реєстр НАЗК)", "Convictions (NAZK register)")}>
              <DataTable rows={d.convictions} cols={Object.keys(d.convictions[0]).slice(0, 6).map((k) => ({ key: k, label: k }))} />
            </Panel>
          )}
        </Reveal>
      )}
      <Why>{t("Зв'язок у реєстрі це привід перевірити, а не доказ. Імена фізичних осіб показано лише за наявності доступу до персональних даних.", "A register link is a reason to check, not proof. Natural persons' names are shown only with personal-data access.")}</Why>
      <Reveal>
        <Referrals />
      </Reveal>
    </div>
  );
}

export type { Company };
