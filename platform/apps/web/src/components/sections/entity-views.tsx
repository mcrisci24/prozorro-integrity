"use client";

import { ArrowLeftRight } from "lucide-react";
import Link from "next/link";
import { useCallback } from "react";
import { axis, base, EChart, type Tokens } from "@/components/charts/echart";
import { DataTable } from "@/components/data/data-table";
import { Reveal, Stagger } from "@/components/motion/reveal";
import { Badge, Empty, ErrorState, Kpi, Loading, Panel, Why } from "@/components/ui/primitives";
import { CaseActions } from "@/components/xray/case-actions";
import { useApi } from "@/lib/api";
import { date, num, uahShort } from "@/lib/format";
import { usePrefs } from "@/lib/prefs";
import { BuyerLens, SupplierTable, type Lens } from "./favouritism-view";
import { CompanyBlock, EntityBadges, type Company } from "./registers-view";

type Tender = { tid: string; d: string; buyer: string; buyer_id: string; cpv: string; bidders: number; won: boolean | number; award: number | null };

function Header({ eyebrow, title, code, children, actions }: { eyebrow: string; title: string; code?: string; children?: React.ReactNode; actions?: React.ReactNode }) {
  return (
    <Reveal>
      <div className="relative overflow-hidden rounded-3xl bg-surface p-6 hairline shadow-1 sm:p-8">
        <span className="absolute inset-y-0 left-0 w-1.5" style={{ background: "linear-gradient(var(--ua-blue) 0 50%, var(--ua-yellow) 50% 100%)" }} aria-hidden />
        <div className="mb-2 flex flex-wrap items-center gap-2 text-[12px] text-muted">
          <span className="font-semibold uppercase tracking-[0.14em]">{eyebrow}</span>
          {code && <span className="font-mono">{code}</span>}
        </div>
        <h1 className="font-serif text-[26px] font-semibold leading-tight tracking-[-0.01em] text-ink sm:text-[32px]">{title}</h1>
        {children && <div className="mt-3">{children}</div>}
        {actions && <div className="mt-5 border-t border-line pt-4">{actions}</div>}
      </div>
    </Reveal>
  );
}

function Tenders({ rows, showWon }: { rows: Tender[]; showWon?: boolean }) {
  const { t, locale } = usePrefs();
  return (
    <DataTable
      rows={rows}
      cols={[
        { key: "d", label: t("Дата", "Date"), render: (r) => date(r.d, locale) },
        { key: "buyer", label: t("Замовник", "Buyer"), href: (r) => `/buyer/${r.buyer_id}` },
        { key: "cpv", label: "CPV" },
        { key: "bidders", label: t("Учасн.", "Bidders"), align: "right" },
        ...(showWon ? [{ key: "won" as const, label: t("Переміг", "Won"), render: (r: Tender) => (r.won ? <Badge tone="info">{t("так", "yes")}</Badge> : "–") }] : []),
        { key: "award", label: t("Сума, ₴", "Award, ₴"), align: "right", render: (r) => num(r.award, locale) },
        { key: "tid", label: t("Рентген", "X-ray"), render: () => "→", href: (r) => `/xray/${r.tid}` },
      ]}
    />
  );
}

/* ------------------------------------------------------------------ company */
type CompanyCase = Company & {
  review_priority: null | { ties: number; contact_partners: number; owner_tie: boolean; quiet_pair: boolean; favoured: boolean };
  amcu_decisions: { decision_number: string; decision_date: string; until: string; court: string | null }[];
  favoured_by_buyers: { buyer_id: string; buyer_name: string; wins: number; expected: number; ratio: number }[];
  favoured_by_officers: { officer: string; buyer: string; wins: number; expected: number; ratio: number }[];
  recent_tenders: Tender[];
};

export function CompanyView({ code }: { code: string }) {
  const { t, locale } = usePrefs();
  const q = useApi<CompanyCase>(`/company/${code}`);
  if (q.isLoading) return <Loading label={t("Збираємо справу компанії…", "Assembling the company case…")} className="min-h-[50vh]" />;
  if (q.error) return <ErrorState error={q.error} />;
  const c = q.data!;
  const rp = c.review_priority;
  return (
    <div className="space-y-6">
      <Header eyebrow={t("Справа компанії", "Company case")} title={c.name} code={c.code} actions={<CaseActions kind="company" refId={c.code} title={c.name} snapshot={{ amcu: c.amcu_decisions.length, ties: rp?.ties ?? 0 }} />}>
        <EntityBadges c={c} />
      </Header>
      <CompanyBlock c={c} />
      <div className="grid grid-cols-1 gap-5 xl:grid-cols-2">
        <Reveal>
          <Panel title={t("Пріоритет перевірки", "Review priority")} subtitle={t("Рахує зв'язки; не ймовірність корупції.", "Counts ties; not a probability of corruption.")}>
            {rp ? (
              <Stagger className="grid grid-cols-2 gap-3">
                <Kpi value={`${rp.ties} / 4`} label={t("зв'язків", "ties")} source="research" />
                <Kpi value={num(rp.contact_partners, locale)} label={t("партнерів по контакту", "contact partners")} source="research" />
                <Kpi value={rp.owner_tie ? t("так", "yes") : t("ні", "no")} label={t("спільний власник із конкурентом", "shared owner with a rival")} source="research" />
                <Kpi value={rp.quiet_pair ? t("так", "yes") : t("ні", "no")} label={t("«тиха пара»", "quiet pair")} source="research" />
              </Stagger>
            ) : (
              <Empty>{t("Компанії немає в розрахунку пріоритету.", "The company is not in the priority scoring.")}</Empty>
            )}
          </Panel>
        </Reveal>
        <Reveal delay={0.05}>
          <Panel title={t("Рішення АМКУ", "AMCU decisions")}>
            {c.amcu_decisions.length ? (
              <DataTable rows={c.amcu_decisions} searchable={false} cols={[{ key: "decision_number", label: "№" }, { key: "decision_date", label: t("Дата", "Date"), render: (r) => date(r.decision_date, locale) }, { key: "until", label: t("Строк до", "Window until"), render: (r) => date(r.until, locale) }, { key: "court", label: t("Суд", "Court"), render: (r) => r.court ?? "–" }]} />
            ) : (
              <Empty icon="ok">{t("Рішень АМКУ щодо компанії немає.", "No AMCU decisions against this company.")}</Empty>
            )}
          </Panel>
        </Reveal>
      </div>
      {(c.favoured_by_buyers.length > 0 || c.favoured_by_officers.length > 0) && (
        <Reveal>
          <Panel title={t("Фаворит понад очікування", "Favoured beyond expectation")}>
            {c.favoured_by_buyers.length > 0 && <DataTable rows={c.favoured_by_buyers} searchable={false} cols={[{ key: "buyer_name", label: t("Замовник", "Buyer"), href: (r) => `/buyer/${r.buyer_id}` }, { key: "wins", label: t("Перемог", "Wins"), align: "right" }, { key: "expected", label: t("Очікувано", "Expected"), align: "right", render: (r) => num(r.expected, locale, 1) }, { key: "ratio", label: "x", align: "right", render: (r) => num(r.ratio, locale, 1) }]} />}
            {c.favoured_by_officers.length > 0 && <DataTable className="mt-3" rows={c.favoured_by_officers} searchable={false} cols={[{ key: "officer", label: t("Уповноважена особа", "Officer") }, { key: "buyer", label: t("Замовник", "Buyer") }, { key: "wins", label: t("Перемог", "Wins"), align: "right" }, { key: "expected", label: t("Очікувано", "Expected"), align: "right", render: (r) => num(r.expected, locale, 1) }, { key: "ratio", label: "x", align: "right", render: (r) => num(r.ratio, locale, 1) }]} />}
          </Panel>
        </Reveal>
      )}
      <Reveal>
        <Panel title={t("Останні тендери", "Recent tenders")} subtitle={t("Натисніть →, щоб зробити рентген тендера.", "Click → to X-ray a tender.")}>
          <Tenders rows={c.recent_tenders} showWon />
        </Panel>
      </Reveal>
    </div>
  );
}

/* ------------------------------------------------------------------ buyer */
type BuyerCase = {
  code: string; name: string; region: string; tenders: number; suppliers_bidding: number; first: string; last: string;
  lens: Lens; suppliers: { supplier: string; edrpou: string; m_uah: number; share: number; direct: number | null; contracts: number }[];
  favoured: { edrpou: string; wins: number; expected: number; ratio: number; q: number }[];
  officers: { officer: string; tenders: number; first: string; last: string }[];
  recent_tenders: Tender[];
};

export function BuyerView({ code }: { code: string }) {
  const { t, locale } = usePrefs();
  const q = useApi<BuyerCase>(`/buyer/${code}`);
  if (q.isLoading) return <Loading label={t("Збираємо профіль замовника…", "Assembling the buyer profile…")} className="min-h-[50vh]" />;
  if (q.error) return <ErrorState error={q.error} />;
  const b = q.data!;
  return (
    <div className="space-y-6">
      <Header eyebrow={t("Профіль замовника", "Buyer profile")} title={b.name} code={b.code} actions={<CaseActions kind="buyer" refId={b.code} title={b.name} />}>
        <div className="flex flex-wrap gap-1.5">
          {b.region && <Badge>{b.region}</Badge>}
          <Badge>{num(b.tenders, locale)} {t("конкурентних тендерів", "contested tenders")}</Badge>
          <Badge>{num(b.suppliers_bidding, locale)} {t("учасників", "bidders")}</Badge>
          <Badge>{date(b.first, locale)} → {date(b.last, locale)}</Badge>
        </div>
      </Header>
      {b.lens ? (
        <Reveal>
          <Panel title={t("Бік замовника", "The buyer's side")} subtitle={t("Контекст, а не перевірка.", "Context, not a check.")}>
            <BuyerLens lens={b.lens} />
            <div className="mt-4"><SupplierTable p={{ buyer: b.code, lens: b.lens, suppliers: b.suppliers }} /></div>
          </Panel>
        </Reveal>
      ) : (
        <Empty>{t("Немає договорів 2018-2025.", "No contracts in 2018 to 2025.")}</Empty>
      )}
      <div className="grid grid-cols-1 gap-5 xl:grid-cols-2">
        <Reveal>
          <Panel title={t("Постачальники, обрані понад очікування", "Suppliers chosen beyond expectation")}>
            {b.favoured.length ? <DataTable rows={b.favoured} searchable={false} cols={[{ key: "edrpou", label: "EDRPOU", href: (r) => `/company/${r.edrpou}` }, { key: "wins", label: t("Перемог", "Wins"), align: "right" }, { key: "expected", label: t("Очікувано", "Expected"), align: "right", render: (r) => num(r.expected, locale, 1) }, { key: "ratio", label: "x", align: "right", render: (r) => num(r.ratio, locale, 1) }]} /> : <Empty icon="ok">{t("Немає.", "None.")}</Empty>}
          </Panel>
        </Reveal>
        <Reveal delay={0.05}>
          <Panel title={t("Уповноважені особи", "Contact officers")}>
            {b.officers.length ? <DataTable rows={b.officers} searchable={false} cols={[{ key: "officer", label: t("Особа", "Officer") }, { key: "tenders", label: t("Тендерів", "Tenders"), align: "right" }, { key: "first", label: t("Перший", "First"), render: (r) => date(r.first, locale) }, { key: "last", label: t("Останній", "Last"), render: (r) => date(r.last, locale) }]} /> : <Empty>{t("Не вказано.", "None listed.")}</Empty>}
          </Panel>
        </Reveal>
      </div>
      <Reveal>
        <Panel title={t("Останні тендери", "Recent tenders")}>
          <Tenders rows={b.recent_tenders} />
        </Panel>
      </Reveal>
    </div>
  );
}

/* ------------------------------------------------------------------ pair */
type PairCase = {
  a: string; b: string; name_a: string; name_b: string;
  cover: null | { n_shared: number; share_just_two: number; asymmetry: number; wins_a: number; wins_b: number };
  shared_owner: boolean; shared_contact: boolean; amcu: string[];
  lots: { tid: string; lot_id: string; d: string; buyer_name: string; n_bidders: number; winner: string; amount_a: number | null; amount_b: number | null }[];
  met: { lots: number; wins_a: number; wins_b: number; only_two: number };
};

export function PairView({ a, b }: { a: string; b: string }) {
  const { t, locale } = usePrefs();
  const q = useApi<PairCase>(`/pair/${a}/${b}`);
  const scatter = useCallback(
    (tk: Tokens) => {
      const lots = (q.data?.lots ?? []).filter((l) => l.amount_a && l.amount_b);
      const max = Math.max(1, ...lots.flatMap((l) => [l.amount_a!, l.amount_b!]));
      return {
        ...base(tk),
        grid: { left: 8, right: 16, top: 16, bottom: 30, containLabel: true },
        tooltip: { ...(base(tk).tooltip as object), trigger: "item", formatter: (p: { data: { l: PairCase["lots"][number] } }) => `${p.data.l.buyer_name}<br/>${date(p.data.l.d, locale)}<br/>A ${num(p.data.l.amount_a, locale)} ₴ · B ${num(p.data.l.amount_b, locale)} ₴` },
        xAxis: { type: "log", ...axis(tk), name: `A, ₴`, nameLocation: "middle", nameGap: 24 },
        yAxis: { type: "log", ...axis(tk), name: `B, ₴` },
        series: [
          { type: "line", data: [[1, 1], [max, max]], showSymbol: false, silent: true, lineStyle: { color: tk.muted, type: "dotted" } },
          { type: "scatter", symbolSize: 9, data: lots.map((l) => ({ value: [l.amount_a, l.amount_b], l, itemStyle: { color: l.winner === q.data!.a ? tk.s1 : l.winner === q.data!.b ? tk.s2 : tk.lineStrong, borderColor: tk.surface, borderWidth: 1 } })) },
        ],
      };
    },
    [q.data, locale],
  );
  if (q.isLoading) return <Loading label={t("Порівнюємо пару…", "Comparing the pair…")} className="min-h-[50vh]" />;
  if (q.error) return <ErrorState error={q.error} />;
  const p = q.data!;
  return (
    <div className="space-y-6">
      <Header eyebrow={t("Пара учасників", "Bidder pair")} title={`${p.name_a} ↔ ${p.name_b}`} actions={<CaseActions kind="pair" refId={`${p.a}-${p.b}`} title={`${p.name_a} ↔ ${p.name_b}`} />}>
        <div className="flex flex-wrap items-center gap-1.5">
          <Link href={`/company/${p.a}`}><Badge tone="info">A · {p.a}</Badge></Link>
          <ArrowLeftRight className="h-3.5 w-3.5 text-muted" />
          <Link href={`/company/${p.b}`}><Badge tone="info">B · {p.b}</Badge></Link>
          {p.shared_owner && <Badge tone="crit">{t("спільний власник", "shared owner")}</Badge>}
          {p.shared_contact && <Badge tone="crit">{t("спільний телефон/e-mail", "shared phone/email")}</Badge>}
          {p.amcu.length > 0 && <Badge tone="crit">{t("АМКУ", "AMCU")}: {p.amcu.join(", ")}</Badge>}
        </div>
      </Header>
      <Stagger className="grid grid-cols-2 gap-3 xl:grid-cols-4">
        <Kpi value={num(p.met.lots, locale)} label={t("спільних лотів (до 300)", "lots met (up to 300)")} source="live" />
        <Kpi value={num(p.met.only_two, locale)} label={t("лише вони двоє", "only the two of them")} source="live" />
        <Kpi value={num(p.met.wins_a, locale)} compare={`/ ${num(p.met.wins_b, locale)}`} label={t("перемоги A / B", "wins A / B")} source="live" />
        <Kpi value={p.cover ? num(p.cover.asymmetry, locale, 2) : "–"} label={t("асиметрія (тихі ринки)", "asymmetry (quiet markets)")} source="live" />
      </Stagger>
      {p.lots.some((l) => l.amount_a && l.amount_b) && (
        <Reveal>
          <Panel title={t("Ціни пари на тих самих лотах", "The pair's prices on the same lots")} subtitle={t("Синій: переміг A; помаранчевий: переміг B; сірий: хтось третій. Пунктир: однакова ціна.", "Blue: A won; orange: B won; grey: someone else. Dotted: equal price.")}>
            <EChart option={scatter} height={360} label="Pair prices" />
          </Panel>
        </Reveal>
      )}
      <Reveal>
        <Panel title={t("Лоти, де вони зустрілися", "The lots where they met")}>
          <DataTable rows={p.lots} filename={`pair_${p.a}_${p.b}.csv`} cols={[{ key: "d", label: t("Дата", "Date"), render: (r) => date(r.d, locale) }, { key: "buyer_name", label: t("Замовник", "Buyer"), href: (r) => `/xray/${r.tid}` }, { key: "n_bidders", label: t("Учасн.", "Bidders"), align: "right" }, { key: "amount_a", label: "A, ₴", align: "right", render: (r) => num(r.amount_a, locale) }, { key: "amount_b", label: "B, ₴", align: "right", render: (r) => num(r.amount_b, locale) }, { key: "winner", label: t("Переможець", "Winner"), render: (r) => (r.winner === p.a ? "A" : r.winner === p.b ? "B" : r.winner ?? "–") }]} />
        </Panel>
      </Reveal>
      <Why>{t("Часті зустрічі самі по собі слабкий сигнал (до 1,7x). Сигнал дає зв'язок: спільний власник або контакт.", "Meeting often is weak on its own (at most 1.7x). The tie is the signal: a shared owner or contact.")}</Why>
    </div>
  );
}

export { uahShort };
