"use client";

import { useRouter } from "next/navigation";
import { useMemo, useState } from "react";
import { DataTable } from "@/components/data/data-table";
import { Reveal, Stagger, Swap } from "@/components/motion/reveal";
import { NetworkGraph } from "@/components/network/network-graph";
import { Badge, ErrorState, Field, Kpi, Loading, PageHeader, Panel, Segmented, Select, Toolbar, Why } from "@/components/ui/primitives";
import { useApi } from "@/lib/api";
import { date, num } from "@/lib/format";
import { INDUSTRIES } from "@/lib/industries";
import { usePrefs } from "@/lib/prefs";

type Row = {
  tid: string; lot_id: string; date: string; buyer_name: string; buyer_region: string; winner: string; award_amount: number | null;
  code_a: string; name_a: string; code_b: string; name_b: string; why: string; amcu_a: boolean; amcu_b: boolean; prozorro: string;
};
type Resp = {
  kpis: { lots: number; shared_owner: number; shared_contact: number; both_amcu: number };
  graph: { nodes: { id: string; label: string; person: boolean; amcu: boolean; comp: number; degree: number }[]; edges: { a: string; b: string; kind: string }[] };
  rows: Row[];
};

export function LinkedView() {
  const { t, locale } = usePrefs();
  const router = useRouter();
  const [days, setDays] = useState(180);
  const [ind, setInd] = useState("all");
  const q = useApi<Resp>("/linked-bidders", { days, industry: ind });
  const kinds = useMemo(
    () => ({
      owner: { label: t("спільний власник", "shared owner"), color: "s1" as const },
      phone: { label: t("спільний телефон", "shared phone"), color: "s2" as const },
      email: { label: t("спільний e-mail", "shared email"), color: "s3" as const },
    }),
    [t],
  );
  const why = { owner: t("власник", "owner"), phone: t("телефон", "phone"), email: "e-mail" } as Record<string, string>;

  return (
    <div>
      <PageHeader
        eyebrow={t("Скринінг · 1", "Screens · 1")}
        title={t("Пов'язані учасники на одному лоті", "Linked bidders on the same lot")}
        lede={t(
          "Автоматична перевірка: спільний власник, телефон або e-mail у двох учасників одного лота. Контакти, якими користуються понад 5 учасників (тендерні агенти, бухгалтери), не враховуються.",
          "Automatic review: a shared owner, phone or email between two bidders on one lot. Contacts used by more than 5 bidders (tender agents, accountants) are ignored.",
        )}
      />
      <Toolbar>
        <Field label={t("Період", "Window")}>
          <Segmented
            label="window"
            value={days}
            onChange={setDays}
            options={[30, 60, 90, 180, 365, 730].map((d) => ({ value: d, label: t(`${d} дн.`, `${d}d`) }))}
          />
        </Field>
        <Field label={t("Галузь", "Industry")} className="min-w-56">
          <Select value={ind} onChange={(e) => setInd(e.target.value)}>
            {INDUSTRIES.map((i) => <option key={i.key} value={i.key}>{locale === "uk" ? i.uk : i.en}</option>)}
          </Select>
        </Field>
      </Toolbar>
      {q.error && <ErrorState error={q.error} />}
      {q.isLoading && <Loading label={t("Перевіряємо кожну пару учасників…", "Checking every pair of bidders…")} />}
      {q.data && (
        <Swap k={`${days}-${ind}`} className="space-y-5">
          <Stagger className="grid grid-cols-2 gap-3 xl:grid-cols-4">
            <Kpi value={num(q.data.kpis.lots, locale)} label={t("лотів на перевірку", "lots to review")} source="live" />
            <Kpi value={num(q.data.kpis.shared_owner, locale)} label={t("спільний власник", "shared owner")} source="live" />
            <Kpi value={num(q.data.kpis.shared_contact, locale)} label={t("спільний телефон/e-mail", "shared phone/email")} source="live" />
            <Kpi value={num(q.data.kpis.both_amcu, locale)} label={t("обидва з рішенням АМКУ", "both with an AMCU decision")} source="live" />
          </Stagger>
          <Why>
            {t(
              "Пари зі спільним телефоном/e-mail, що зустрілися на 3+ лотах: обидві фірми покарані АМКУ у 20,4% випадків проти 1,1%.",
              "Pairs sharing a phone/email that met on 3+ lots: both firms sanctioned by AMCU in 20.4% of cases vs 1.1%.",
            )}
          </Why>
          <Reveal>
            <Panel
              title={t("Кластери пов'язаних учасників (3+ учасники)", "Clusters of linked bidders (3 or more)")}
              subtitle={t("Наведіть на вузол, щоб побачити назву; натисніть, щоб відкрити компанію.", "Hover a node for its name; click to open the company.")}
            >
              {q.data.graph.nodes.length ? (
                <NetworkGraph
                  nodes={q.data.graph.nodes}
                  edges={q.data.graph.edges}
                  kinds={kinds}
                  height={600}
                  label={t("Мережа пов'язаних учасників", "Network of linked bidders")}
                  onNodeClick={(n) => router.push(`/company/${n.id}`)}
                />
              ) : (
                <p className="text-sm text-muted">{t("У цьому періоді немає кластерів із 3+ учасників.", "No clusters of 3 or more in this window.")}</p>
              )}
            </Panel>
          </Reveal>
          <Reveal>
            <Panel title={t("Черга перевірки", "Review queue")}>
              <DataTable
                rows={q.data.rows}
                filename="review_queue.csv"
                cols={[
                  { key: "date", label: t("Дата", "Date"), render: (r) => date(r.date, locale) },
                  { key: "buyer_name", label: t("Замовник", "Buyer"), href: (r) => `/xray/${r.tid}` },
                  { key: "buyer_region", label: t("Регіон", "Region") },
                  { key: "name_a", label: t("Учасник A", "Bidder A"), href: (r) => `/company/${r.code_a}` },
                  { key: "name_b", label: t("Учасник B", "Bidder B"), href: (r) => `/company/${r.code_b}` },
                  {
                    key: "why",
                    label: t("Зв'язок", "Tie"),
                    render: (r) => <Badge tone={r.why === "owner" ? "info" : "warn"}>{why[r.why] ?? r.why}</Badge>,
                    href: (r) => `/pair/${r.code_a}/${r.code_b}`,
                  },
                  { key: "award_amount", label: t("Сума, ₴", "Award, ₴"), align: "right", render: (r) => num(r.award_amount, locale) },
                  {
                    key: "amcu_a",
                    label: t("АМКУ", "AMCU"),
                    value: (r) => Number(r.amcu_a) + Number(r.amcu_b),
                    render: (r) => (r.amcu_a && r.amcu_b ? <Badge tone="crit">{t("обидва", "both")}</Badge> : r.amcu_a || r.amcu_b ? <Badge tone="warn">{t("один", "one")}</Badge> : "–"),
                  },
                  { key: "prozorro", label: "Prozorro", render: () => "↗", href: (r) => r.prozorro, external: true },
                ]}
              />
            </Panel>
          </Reveal>
        </Swap>
      )}
    </div>
  );
}
