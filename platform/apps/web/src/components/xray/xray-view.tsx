"use client";

import { ArrowUpRight, Building2, FileWarning, Landmark } from "lucide-react";
import { motion } from "motion/react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useMemo, useState } from "react";
import { axis, base, EChart, type Tokens } from "@/components/charts/echart";
import { DataTable } from "@/components/data/data-table";
import { Reveal, Stagger } from "@/components/motion/reveal";
import { NetworkGraph } from "@/components/network/network-graph";
import { Badge, ErrorState, Kpi, Loading, Panel, STATE_STYLE, Why } from "@/components/ui/primitives";
import { useApi } from "@/lib/api";
import { cn } from "@/lib/cn";
import { date, num, pct, uah, uahShort } from "@/lib/format";
import { usePrefs } from "@/lib/prefs";
import { checkText, summaryText, TAG, type XRay } from "@/lib/xray";
import { CaseActions } from "./case-actions";
import { CheckTile } from "./check-tile";

const SECTIONS = [
  { id: "checks", uk: "Перевірки", en: "Checks" },
  { id: "buyer", uk: "Бік замовника", en: "Buyer's side" },
  { id: "bids", uk: "Пропозиції", en: "Bids" },
  { id: "links", uk: "Зв'язки", en: "Links" },
  { id: "records", uk: "Записи", en: "Records" },
  { id: "limits", uk: "Обмеження", en: "Limitations" },
];

function Toc() {
  const { locale } = usePrefs();
  const [on, setOn] = useState("checks");
  useEffect(() => {
    const io = new IntersectionObserver(
      (es) => {
        const v = es.filter((e) => e.isIntersecting).sort((a, b) => a.boundingClientRect.top - b.boundingClientRect.top)[0];
        if (v) setOn(v.target.id);
      },
      { rootMargin: "-20% 0px -60% 0px" },
    );
    SECTIONS.forEach((s) => {
      const el = document.getElementById(s.id);
      if (el) io.observe(el);
    });
    return () => io.disconnect();
  }, []);
  return (
    <nav aria-label="On this page" className="sticky top-24 hidden w-44 shrink-0 self-start xl:block">
      <div className="mb-2 text-[10.5px] font-semibold uppercase tracking-[0.14em] text-muted">{locale === "uk" ? "Справа" : "Case file"}</div>
      <ol className="relative border-l border-line">
        {SECTIONS.map((s) => (
          <li key={s.id}>
            <a href={`#${s.id}`} className={cn("relative block py-1.5 pl-4 text-[13px] transition-colors", on === s.id ? "text-ink" : "text-muted hover:text-ink-2")}>
              {on === s.id && <motion.span layoutId="toc" className="absolute -left-px top-1 bottom-1 w-[2px] rounded bg-accent" />}
              {locale === "uk" ? s.uk : s.en}
            </a>
          </li>
        ))}
      </ol>
    </nav>
  );
}

function Meter({ x }: { x: XRay }) {
  const { locale } = usePrefs();
  return (
    <div className="flex items-center gap-4">
      <div className="num font-serif text-[56px] font-semibold leading-none tracking-[-0.03em] text-ink">
        {x.n_raised}
        <span className="text-[22px] text-muted">/{x.n_checks}</span>
      </div>
      <div className="min-w-0">
        <div className="mb-2 flex gap-1" aria-hidden>
          {x.checks.map((c, i) => (
            <motion.span
              key={c.key}
              title={checkText(c, locale).title}
              initial={{ scaleY: 0.2, opacity: 0 }}
              animate={{ scaleY: 1, opacity: 1 }}
              transition={{ delay: 0.15 + i * 0.06, duration: 0.4 }}
              className="h-7 w-3.5 origin-bottom rounded-[3px]"
              style={{ background: STATE_STYLE[c.state].bar }}
            />
          ))}
        </div>
        <p className="max-w-md text-[13px] leading-snug text-ink-2">{summaryText(x.n_raised, x.n_checks, x.single_bid_lots, locale)}</p>
      </div>
    </div>
  );
}

export function XRayView({ tid }: { tid: string }) {
  const { t, locale } = usePrefs();
  const router = useRouter();
  const q = useApi<XRay>(`/xray/${tid}`);
  const x = q.data;

  const bidsOption = useCallback(
    (tk: Tokens) => {
      if (!x) return {};
      const bb = x.bids.filter((b) => b.lot_index <= 8 && b.amount !== null);
      const multi = x.tender.n_lots > 1;
      const rows = bb.map((b) => `${b.short} · ${b.edrpou}${multi ? `  [${t("лот", "lot")} ${b.lot_index}]` : ""}`);
      return {
        ...base(tk),
        grid: { left: 8, right: 140, top: 8, bottom: 28, containLabel: true },
        tooltip: { ...(base(tk).tooltip as object), trigger: "item", formatter: (p: { name: string; value: number }) => `${p.name}<br/><b>${uah(p.value, locale)}</b>` },
        xAxis: { type: "value", ...axis(tk), name: t("пропозиція, ₴", "bid, ₴"), nameLocation: "middle", nameGap: 26 },
        yAxis: { type: "category", data: rows, inverse: true, ...axis(tk, { splitLine: { show: false } }), axisLabel: { color: tk.ink2, fontSize: 11, width: 260, overflow: "truncate" } },
        series: [
          {
            type: "bar",
            barMaxWidth: 18,
            data: bb.map((b) => ({
              value: b.amount,
              itemStyle: { color: b.won ? tk.s1 : b.lowest ? tk.s2 : tk.lineStrong, borderRadius: [0, 4, 4, 0] },
            })),
            label: {
              show: true,
              position: "right",
              color: tk.ink2,
              fontSize: 11,
              formatter: (p: { dataIndex: number }) => bb[p.dataIndex].tags.map((g) => TAG[g as keyof typeof TAG]?.[locale] ?? g).join(", "),
            },
          },
        ],
      };
    },
    [x, t, locale],
  );

  const nameOf = useMemo(() => Object.fromEntries((x?.bids ?? []).map((b) => [b.edrpou, b.name])), [x]);
  const kinds = useMemo(
    () => ({
      owner: { label: t("спільний засновник / керівник", "shared founder / director"), color: "s1" as const },
      contact: { label: t("спільний телефон / e-mail", "shared phone / email"), color: "s2" as const },
      pair: { label: t("пара з однією особою за реєстром", "register pair"), color: "s3" as const },
    }),
    [t],
  );

  if (q.isLoading) return <Loading label={t("Робимо рентген: усі перевірки на цьому тендері…", "Running every check on this tender…")} className="min-h-[50vh]" />;
  if (q.error) return <ErrorState error={q.error} />;
  if (!x) return null;
  const tn = x.tender;

  return (
    <div className="flex gap-10">
      <Toc />
      <div className="min-w-0 flex-1 space-y-8">
        {/* case header */}
        <Reveal>
          <div className="relative overflow-hidden rounded-3xl bg-surface p-6 hairline shadow-1 sm:p-8">
            <span className="absolute inset-y-0 left-0 w-1.5" style={{ background: "linear-gradient(var(--ua-blue) 0 50%, var(--ua-yellow) 50% 100%)" }} aria-hidden />
            <div className="flex flex-wrap items-start justify-between gap-6">
              <div className="min-w-0 max-w-3xl">
                <div className="mb-2 flex flex-wrap items-center gap-2 text-[12px] text-muted">
                  <span className="font-semibold uppercase tracking-[0.14em]">{t("Рентген тендера", "Tender X-ray")}</span>
                  <span className="font-mono text-[11.5px]">{tn.tid}</span>
                </div>
                <h1 className="font-serif text-[26px] font-semibold leading-tight tracking-[-0.01em] text-ink sm:text-[32px]">
                  <Link href={`/buyer/${tn.buyer_id}`} className="hover:underline decoration-line-strong">
                    {tn.buyer_name}
                  </Link>
                </h1>
                <div className="mt-3 flex flex-wrap gap-1.5">
                  <Badge>{date(tn.date, locale)}</Badge>
                  {tn.buyer_region && <Badge>{tn.buyer_region}</Badge>}
                  <Badge>CPV {tn.cpv}</Badge>
                  <Badge>{tn.method}</Badge>
                  <Badge>
                    {tn.n_lots} {t("лот(и)", "lot(s)")} · {tn.n_bidders} {t("учасників", "bidders")}
                  </Badge>
                  <a href={tn.prozorro_url} target="_blank" rel="noreferrer noopener">
                    <Badge tone="info">
                      Prozorro API <ArrowUpRight className="h-3 w-3" />
                    </Badge>
                  </a>
                </div>
              </div>
              <Meter x={x} />
            </div>
            <div className="mt-6 border-t border-line pt-4">
              <CaseActions
                kind="tender"
                refId={tn.tid}
                title={`${tn.buyer_name} · ${tn.tid.slice(0, 8)}`}
                exportPath={`/xray/${tn.tid}/report`}
                snapshot={{ n_raised: x.n_raised, checks: x.checks.map((c) => ({ key: c.key, state: c.state })), date: tn.date }}
              />
            </div>
          </div>
        </Reveal>

        {/* checks */}
        <section id="checks" className="scroll-mt-24">
          <h2 className="mb-3 text-[13px] font-semibold uppercase tracking-[0.12em] text-muted">{t("Вісім перевірок", "Eight checks")}</h2>
          <Stagger className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
            {x.checks.map((c) => <CheckTile key={c.key} c={c} />)}
          </Stagger>
          <Why className="mt-4">
            {t(
              "Дев'ять інструментів консолі працюють тут разом на одному тендері. Під кожною перевіркою подано, наскільки вона підтвердилась на незалежних даних. Сигнал це привід придивитися, а не доказ.",
              "The console's tools run together here on one tender. Under every check is how well it held up on independent data. A raised check is a reason to look closer, not proof.",
            )}
          </Why>
        </section>

        {/* buyer side */}
        <section id="buyer" className="scroll-mt-24">
          <Reveal>
            <Panel
              title={t("Бік замовника", "The buyer's side")}
              subtitle={t("Контекст, а не перевірка: концентрація буває природною монополією чи малими закупівлями.", "Context, not a check: concentration can be a natural monopoly or a small buyer.")}
              actions={
                <Link href={`/buyer/${tn.buyer_id}`} className="inline-flex items-center gap-1 text-[13px] text-s1 hover:underline">
                  <Landmark className="h-3.5 w-3.5" /> {t("Профіль замовника", "Buyer profile")}
                </Link>
              }
            >
              {x.buyer_side ? (
                <Stagger className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
                  <Kpi value={num(x.buyer_side.hhi, locale)} compare={`vs ${num(x.buyer_side.national_hhi, locale)}`} label={t("HHI замовника", "Buyer HHI")} sub={t("медіана по Україні; понад 2 500 = висока концентрація", "national median; above 2,500 = highly concentrated")} source="live" />
                  <Kpi value={pct(x.buyer_side.top1, locale)} compare={`vs ${pct(x.buyer_side.national_top1, locale)}`} label={t("частка найбільшого постачальника", "largest supplier's share")} sub={t("медіана по Україні", "national median")} source="live" />
                  <Kpi value={pct(x.buyer_side.direct, locale)} label={t("без конкурентних торгів", "awarded without a competitive tender")} sub={`${t("з", "of")} ${uahShort(x.buyer_side.total, locale)}, 2018-2025, ${t("номінально", "nominal")}`} source="live" />
                  <Kpi
                    value={x.buyer_side.winner_rank ? `#${x.buyer_side.winner_rank}` : t("немає", "none")}
                    compare={x.buyer_side.winner_share !== null ? `· ${pct(x.buyer_side.winner_share, locale, x.buyer_side.winner_share >= 0.1 ? 0 : 1)}` : undefined}
                    label={t("місце переможця серед постачальників замовника", "winner's rank among the buyer's suppliers")}
                    sub={x.buyer_side.winner_rank ? t("за сумою, 2018-2025", "by money, 2018 to 2025") : t("переможець не має договорів 2018-2025", "the winner has no contracts here, 2018 to 2025")}
                    source="live"
                  />
                </Stagger>
              ) : (
                <p className="text-sm text-muted">{t("Немає договорів 2018-2025 для цього замовника.", "No contracts in 2018 to 2025 for this buyer.")}</p>
              )}
            </Panel>
          </Reveal>
        </section>

        {/* bids */}
        <section id="bids" className="scroll-mt-24">
          <Reveal>
            <Panel title={t("Пропозиції, лот за лотом", "Bids, lot by lot")} subtitle={t("синій = переможець, помаранчевий = найдешевша, що програла", "blue = winner, orange = cheapest bid that lost")}>
              <EChart
                option={bidsOption}
                height={Math.max(160, 70 + 34 * x.bids.filter((b) => b.lot_index <= 8 && b.amount !== null).length)}
                label={t("Пропозиції учасників", "Bids by bidder")}
                table={{
                  columns: [t("Лот", "Lot"), t("Учасник", "Bidder"), "EDRPOU", t("Пропозиція, ₴", "Bid, ₴"), t("Позначки", "Tags")],
                  rows: x.bids.map((b) => [b.lot_index, b.name, b.edrpou, b.amount === null ? null : num(b.amount, locale), b.tags.map((g) => TAG[g as keyof typeof TAG]?.[locale] ?? g).join(", ")]),
                }}
              />
              {x.lots.length > 0 && (
                <div className="mt-4 grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-3">
                  {x.lots.map((l, i) => (
                    <div key={l.lot_id} className={cn("rounded-xl px-3 py-2 text-[12.5px] hairline", l.lost ? "bg-[color-mix(in_oklab,var(--s2)_8%,transparent)]" : "bg-surface-2")}>
                      <div className="text-muted">
                        {t("Лот", "Lot")} {i + 1}
                      </div>
                      <div className="num text-ink">
                        {uah(l.winning, locale)} {l.lost && <span className="text-crit-ink">(+{uah(l.gap, locale)} {t("до найдешевшої", "over cheapest")})</span>}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </Panel>
          </Reveal>
        </section>

        {/* links */}
        <section id="links" className="scroll-mt-24">
          <Reveal>
            <Panel
              title={t("Зв'язки між учасниками", "Links between the bidders")}
              subtitle={t("Спільний власник, телефон/e-mail (без агентів із 6+ клієнтами) або пара з реєстру.", "Shared owner, phone/email (excluding agents with 6+ clients) or a register pair.")}
            >
              {x.links.length ? (
                <NetworkGraph
                  nodes={x.graph.nodes}
                  edges={x.graph.edges}
                  kinds={kinds}
                  height={420}
                  label={t("Граф зв'язків між учасниками", "Graph of links between bidders")}
                  onNodeClick={(n) => n.kind === "bidder" && router.push(`/company/${n.id}`)}
                />
              ) : (
                <p className="text-sm text-ink-2">{t("Спільних власників і контактів між учасниками не знайдено.", "No shared owner or contact between the bidders.")}</p>
              )}
              {x.links.length > 0 && x.links.length <= 12 && (
                <ul className="mt-4 flex flex-wrap gap-2">
                  {x.links.map((l, i) => (
                    <li key={i}>
                      <Link href={`/pair/${l.a}/${l.b}`} className="inline-flex items-center gap-1.5 rounded-full bg-surface-2 px-3 py-1 text-[12px] text-ink-2 hairline hover:text-ink">
                        {l.a} ↔ {l.b} <span className="text-muted">· {l.kind}</span>
                      </Link>
                    </li>
                  ))}
                </ul>
              )}
            </Panel>
          </Reveal>
        </section>

        {/* records */}
        <section id="records" className="scroll-mt-24 space-y-4">
          <Reveal>
            <Panel title={t("Усі пропозиції та учасники", "Every bid and bidder")}>
              <DataTable
                rows={x.bids}
                filename={`xray_${tn.tid}_bids.csv`}
                cols={[
                  { key: "lot_index", label: t("Лот", "Lot"), align: "right" },
                  { key: "name", label: t("Учасник", "Bidder"), href: (r) => `/company/${r.edrpou}` },
                  { key: "edrpou", label: "EDRPOU" },
                  { key: "amount", label: t("Пропозиція, ₴", "Bid, ₴"), align: "right", render: (r) => (r.amount === null ? "–" : num(r.amount, locale)) },
                  { key: "tags", label: t("Позначки", "Tags"), value: (r) => r.tags.join(", "), render: (r) => r.tags.map((g) => TAG[g as keyof typeof TAG]?.[locale] ?? g).join(", ") },
                  { key: "review_ties", label: t("Зв'язки (пріоритет)", "Ties (priority)"), align: "right", render: (r) => (r.review_ties ?? "–").toString() },
                ]}
              />
            </Panel>
          </Reveal>
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            <Reveal>
              <Panel title={t("Історія АМКУ учасників", "Bidders' AMCU history")}>
                {x.amcu.length ? (
                  <ul className="space-y-2 text-[13px]">
                    {x.amcu.map((a) => (
                      <li key={a.edrpou} className="flex items-center justify-between gap-3">
                        <Link href={`/company/${a.edrpou}`} className="truncate text-s1 hover:underline">
                          <Building2 className="mr-1 inline h-3.5 w-3.5" />
                          {nameOf[a.edrpou] ?? a.edrpou}
                        </Link>
                        <Badge tone="crit">
                          {a.n} · {t("останнє", "last")} {date(a.last, locale)}
                        </Badge>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="text-sm text-ink-2">{t("Рішень АМКУ щодо учасників немає.", "No AMCU decision against any bidder.")}</p>
                )}
                {x.successors.length > 0 && (
                  <div className="mt-3 border-t border-line pt-3 text-[13px]">
                    {x.successors.map((s) => (
                      <div key={s.bidder} className="text-ink-2">
                        ↪ {nameOf[s.bidder] ?? s.bidder} — {t("наступник покараної фірми", "successor of sanctioned firm")}{" "}
                        <Link href={`/company/${s.sanctioned_parent}`} className="font-mono text-s1 hover:underline">
                          {s.sanctioned_parent}
                        </Link>
                      </div>
                    ))}
                  </div>
                )}
              </Panel>
            </Reveal>
            <Reveal delay={0.05}>
              <Panel title={t("Моніторинг ДАСУ та фаворитизм", "DASU monitoring and favouritism")}>
                <div className="space-y-3 text-[13px]">
                  {x.monitoring.length ? (
                    x.monitoring.map((m, i) => (
                      <div key={i} className="flex items-start gap-2">
                        <FileWarning className="mt-0.5 h-4 w-4 text-warn-ink" />
                        <div>
                          <div className="text-ink">
                            {date(m.d, locale)} · {m.status}
                          </div>
                          {m.codes && <div className="text-muted">{m.codes}</div>}
                        </div>
                      </div>
                    ))
                  ) : (
                    <p className="text-ink-2">{t("ДАСУ не перевіряла цей тендер. Неперевірене не означає чисте.", "DASU has not audited this tender. Unaudited is not the same as clean.")}</p>
                  )}
                  {x.favoured_buyer.map((f) => (
                    <div key={f.edrpou} className="text-ink-2">
                      {t("Фаворит замовника", "Buyer's favoured supplier")}: {nameOf[f.edrpou] ?? f.edrpou} · {num(f.wins, locale)} {t("перемог при очікуваних", "wins vs expected")} {num(f.expected, locale, 1)}
                    </div>
                  ))}
                  {x.favoured_officer.map((f, i) => (
                    <div key={i} className="text-ink-2">
                      {t("Фаворит особи", "Officer's favoured supplier")} {f.officer_name}: {nameOf[f.edrpou] ?? f.edrpou} · {num(f.ratio, locale, 1)}x
                    </div>
                  ))}
                </div>
              </Panel>
            </Reveal>
          </div>
        </section>

        {/* limitations */}
        <section id="limits" className="scroll-mt-24">
          <Reveal>
            <Panel title={t("Обмеження цього аналізу", "Limitations of this analysis")}>
              <ul className="list-disc space-y-1.5 pl-5 text-[13.5px] leading-relaxed text-ink-2">
                <li>{t("Кожен сигнал це привід придивитися, а не доказ вини і не ймовірність корупції.", "Every flag is a reason to look closer, not proof of guilt and not a probability of corruption.")}</li>
                <li>{t("Знахідка ДАСУ це виявлена невідповідність, а не вирок; неперевірене не означає чисте.", "A DASU finding is a detected irregularity, not a conviction; unaudited is not the same as clean.")}</li>
                <li>{t("Різниця з найдешевшою пропозицією не є ні збитком, ні крадіжкою: дешевшу часто відхиляють законно.", "The gap to the cheapest bid is neither a loss nor theft: the cheaper bid is often lawfully rejected.")}</li>
                <li>{t("Одна пропозиція означає обмежену участь, а не доказ.", "A single bid means restricted participation, not proof.")}</li>
                <li>{t("Секретні оборонні закупівлі воєнного часу в Prozorro не публікуються: висновки стосуються лише оприлюдненого.", "Classified wartime defence purchases are not published in Prozorro: results cover only what is published.")}</li>
                {!x.personal_data && <li>{t("Імена фізичних осіб приховано псевдонімами (план або роль без доступу до персональних даних).", "Natural persons are shown as pseudonyms (plan or role without personal-data access).")}</li>}
              </ul>
            </Panel>
          </Reveal>
        </section>
      </div>
    </div>
  );
}
