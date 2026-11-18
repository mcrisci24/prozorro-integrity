"use client";

import { useCallback, useState } from "react";
import { axis, base, EChart, type Tokens } from "@/components/charts/echart";
import { DataTable } from "@/components/data/data-table";
import { Reveal, Stagger } from "@/components/motion/reveal";
import { Badge, Button, Empty, ErrorState, Input, Kpi, Loading, PageHeader, Panel, Why } from "@/components/ui/primitives";
import { useApi } from "@/lib/api";
import { date, num, pct } from "@/lib/format";
import { usePrefs } from "@/lib/prefs";

type Check = {
  anchor: string;
  codes: string[];
  example: boolean;
  firms: { edrpou: string; firm: string; windows: { decision_number: string; decision_date: string; until: string; court: string | null }[]; inside_now: boolean; until_max: string | null }[];
  wins: { edrpou: string; date: string; award_amount: number | null; buyer_name: string; inside: boolean }[];
  decisions: Record<string, unknown>[];
  people: null | { rows: { bidder: string; linked: string; linked_name: string; via: string; last_decision: string; until: string; inside_window: boolean }[]; bidders: number; bidders_inside: number };
};
type Effect = {
  bars: { status: string; bids: number; wins: number; win_rate: number }[];
  successor_comparison: { grp: string; sizes: { size: string; with_successor: number; firms: number }[] }[] | null;
};
type Succ = { rows: Record<string, string | number>[]; total: number };

export function AmcuView() {
  const { t, locale } = usePrefs();
  const [text, setText] = useState("");
  const [codes, setCodes] = useState("");
  const [sq, setSq] = useState("");
  const q = useApi<Check>("/amcu/check", { codes });
  const eff = useApi<Effect>("/amcu/sanction-effect");
  const succ = useApi<Succ>("/amcu/successors", { q: sq });

  const timeline = useCallback(
    (tk: Tokens) => {
      const d = q.data;
      if (!d) return {};
      const lab = (f: Check["firms"][number]) => `${f.firm?.slice(0, 38) ?? ""} · ${f.edrpou}`;
      const labels = d.firms.map(lab);
      const byCode = Object.fromEntries(d.firms.map((f) => [f.edrpou, lab(f)]));
      const windows = d.firms.flatMap((f) =>
        f.windows.filter((w) => w.decision_date && w.until).map((w) => ({
          type: "line",
          silent: false,
          symbol: "none",
          lineStyle: { width: 14, color: "rgba(208,59,59,.5)", cap: "round" },
          data: [[w.decision_date, lab(f)], [w.until, lab(f)]],
          tooltip: { formatter: () => `${t("рішення", "decision")} ${w.decision_number}<br/>${w.decision_date} → ${w.until}` },
          z: 1,
        })),
      );
      const pts = (inside: boolean) =>
        d.wins.filter((w) => w.inside === inside && byCode[w.edrpou]).map((w) => ({ value: [w.date, byCode[w.edrpou]], w }));
      const tip = (p: { data: { w: Check["wins"][number] } }) => `${date(p.data.w.date, locale)}<br/>${p.data.w.buyer_name}<br/>${num(p.data.w.award_amount, locale)} ₴`;
      return {
        ...base(tk),
        grid: { left: 8, right: 16, top: 34, bottom: 8, containLabel: true },
        tooltip: { ...(base(tk).tooltip as object), trigger: "item" },
        legend: { ...(base(tk).legend as object), data: [t("перемога в межах строку", "win inside the window"), t("інша перемога", "other win")] },
        xAxis: { type: "time", ...axis(tk, { splitLine: { show: false } }) },
        yAxis: { type: "category", data: labels, ...axis(tk, { splitLine: { show: false } }), axisLabel: { color: tk.ink2, fontSize: 11, width: 280, overflow: "truncate" } },
        series: [
          ...windows,
          { name: t("перемога в межах строку", "win inside the window"), type: "scatter", data: pts(true), symbolSize: 8, itemStyle: { color: tk.warn, borderColor: tk.surface, borderWidth: 1 }, tooltip: { formatter: tip }, z: 3 },
          { name: t("інша перемога", "other win"), type: "scatter", data: pts(false), symbolSize: 8, itemStyle: { color: tk.s1, borderColor: tk.surface, borderWidth: 1 }, tooltip: { formatter: tip }, z: 2 },
          { type: "line", data: [], markLine: { silent: true, symbol: "none", lineStyle: { color: tk.muted, type: "dotted" }, label: { show: false }, data: [{ xAxis: d.anchor }] } },
        ],
      };
    },
    [q.data, t, locale],
  );

  const SL: Record<string, [string, string]> = {
    "never sanctioned": ["ніколи не покарана", "never sanctioned"],
    "before its decision": ["до рішення АМКУ", "before its decision"],
    "within 3 years after": ["до 3 років після рішення", "within 3 years after"],
    "over 3 years after": ["понад 3 роки після", "over 3 years after"],
  };
  const effect = useCallback(
    (tk: Tokens) => {
      const b = eff.data?.bars ?? [];
      return {
        ...base(tk),
        grid: { left: 8, right: 8, top: 24, bottom: 8, containLabel: true },
        tooltip: { ...(base(tk).tooltip as object), trigger: "item", formatter: (p: { name: string; value: number }) => `${p.name}: ${pct(p.value, locale, 1)}` },
        xAxis: { type: "category", data: b.map((x) => (locale === "uk" ? SL[x.status][0] : SL[x.status][1])), ...axis(tk, { splitLine: { show: false } }), axisLabel: { color: tk.ink2, interval: 0, fontSize: 11 } },
        yAxis: { type: "value", max: 1, ...axis(tk), axisLabel: { color: tk.muted, formatter: (v: number) => pct(v, locale) }, name: t("виграш, коли найдешевша", "win rate when cheapest"), nameTextStyle: { color: tk.muted, align: "left" } },
        series: [
          {
            type: "bar",
            barMaxWidth: 56,
            data: b.map((x) => ({ value: x.win_rate, itemStyle: { color: x.status === "within 3 years after" ? tk.crit : tk.lineStrong, borderRadius: [4, 4, 0, 0] } })),
            label: { show: true, position: "top", color: tk.ink2, formatter: (p: { value: number }) => pct(p.value, locale) },
          },
        ],
      };
    },
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [eff.data, t, locale],
  );

  const SZ: Record<string, [string, string]> = { smallest: ["найменші", "smallest"], small: ["малі", "small"], large: ["великі", "large"], largest: ["найбільші", "largest"] };
  const successor = useCallback(
    (tk: Tokens) => {
      const sc = eff.data?.successor_comparison ?? [];
      const sizes = ["smallest", "small", "large", "largest"];
      return {
        ...base(tk),
        grid: { left: 8, right: 8, top: 34, bottom: 30, containLabel: true },
        legend: { ...(base(tk).legend as object) },
        tooltip: { ...(base(tk).tooltip as object), trigger: "axis", axisPointer: { type: "shadow" }, valueFormatter: (v: number) => pct(v, locale, 1) },
        xAxis: { type: "category", data: sizes.map((s) => (locale === "uk" ? SZ[s][0] : SZ[s][1])), ...axis(tk, { splitLine: { show: false } }), name: t("розмір фірми (перемоги за останній рік)", "firm size (wins in its last year)"), nameLocation: "middle", nameGap: 26 },
        yAxis: { type: "value", max: 0.3, ...axis(tk), axisLabel: { color: tk.muted, formatter: (v: number) => pct(v, locale) } },
        series: sc.map((g) => ({
          name: g.grp === "never sanctioned" ? t("ніколи не покарані", "never sanctioned") : t("покарані", "sanctioned"),
          type: "bar",
          barMaxWidth: 28,
          data: g.sizes.map((s) => s.with_successor),
          itemStyle: { color: g.grp === "never sanctioned" ? tk.lineStrong : tk.crit, borderRadius: [4, 4, 0, 0] },
          label: { show: true, position: "top", color: tk.ink2, fontSize: 11, formatter: (p: { value: number }) => pct(p.value, locale) },
        })),
      };
    },
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [eff.data, t, locale],
  );

  const d = q.data;
  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow={t("Нагляд · 2", "Enforcement · 2")}
        title={t("Повна історія АМКУ для кожного учасника", "Full AMCU history for every bidder")}
        lede={t(
          "Стаття 17: 221 санкціонована фірма виграла 1 700 лотів упродовж трьох років після власного рішення АМКУ. Це список для перевірки (фірма могла довести «самоочищення»), а не перелік порушень.",
          "Article 17: 221 sanctioned firms won 1,700 lots within three years of their own AMCU decision. A list to check (a firm may have shown it 'self-cleaned'), not a list of breaches.",
        )}
      />
      <Panel title={t("Коди ЄДРПОУ / РНОКПП учасників", "Bidder EDRPOU / RNOKPP codes")}>
        <div className="flex flex-col gap-2 sm:flex-row">
          <Input value={text} onChange={(e) => setText(e.target.value)} onKeyDown={(e) => e.key === "Enter" && setCodes(text)} placeholder={t("вставте коди учасників тендеру", "paste the tender's bidder codes")} className="h-10 font-mono" />
          <Button variant="primary" onClick={() => setCodes(text)}>{t("Перевірити", "Check")}</Button>
          {codes && <Button variant="ghost" onClick={() => { setText(""); setCodes(""); }}>{t("Приклад", "Example")}</Button>}
        </div>
        {d?.example && <p className="mt-2 text-[12.5px] text-muted">{t("Приклад: фірми з найбільшою кількістю перемог у межах свого трирічного строку.", "Example: firms with the most wins inside their own three-year window.")}</p>}
      </Panel>
      {q.error && <ErrorState error={q.error} />}
      {q.isLoading && <Loading label={t("Шукаємо рішення АМКУ…", "Looking up AMCU decisions…")} />}
      {d && (
        <Reveal>
          <Panel title={t("Строки заборони та перемоги", "Ban windows and wins")} subtitle={t("Червона смуга: трирічний строк після рішення АМКУ. Жовті точки: перемоги в межах строку.", "Red band: the three-year window after an AMCU decision. Yellow dots: wins inside the window.")}>
            {d.firms.length ? (
              <>
                <EChart option={timeline} height={130 + 46 * d.firms.length} label={t("Часова шкала рішень АМКУ і перемог", "Timeline of AMCU decisions and wins")} />
                <div className="mt-3 flex flex-wrap gap-1.5">
                  {d.firms.filter((f) => f.inside_now).map((f) => (
                    <Badge key={f.edrpou} tone="crit">⚠ {f.firm?.slice(0, 40)} · {t("до", "until")} {date(f.until_max, locale)}</Badge>
                  ))}
                </div>
              </>
            ) : (
              <Empty icon="ok">{t("Рішень АМКУ щодо цих кодів не знайдено.", "No AMCU decisions for these codes.")}</Empty>
            )}
          </Panel>
        </Reveal>
      )}
      {d?.people && (
        <Reveal>
          <Panel title={t("Люди та контакти за учасниками", "The people and contacts behind the bidders")} subtitle={t("Як радить C19 E: перевірка за ст. 17 має охоплювати людей і контакти, а не лише код. Зв'язок не є доказом.", "As C19 E recommends: the Article 17 check should cover people and contacts, not only the code. A link is not proof.")}>
            {d.people.rows.length ? (
              <>
                <Badge tone="crit" className="mb-3">
                  ⚠ {t(`${d.people.bidders} учасник(и) пов'язані з покараними фірмами; ${d.people.bidders_inside} — з фірмою, що ще в межах заборони`, `${d.people.bidders} bidder(s) linked to sanctioned firms; ${d.people.bidders_inside} to a firm still inside its ban`)}
                </Badge>
                <DataTable
                  rows={d.people.rows}
                  cols={[
                    { key: "bidder", label: t("Учасник", "Bidder"), href: (r) => `/company/${r.bidder}` },
                    { key: "linked", label: t("Пов'язана фірма", "Linked firm"), href: (r) => `/company/${r.linked}` },
                    { key: "linked_name", label: t("Назва", "Name") },
                    { key: "via", label: t("Через", "Via") },
                    { key: "last_decision", label: t("Останнє рішення", "Last decision"), render: (r) => date(r.last_decision, locale) },
                    { key: "inside_window", label: t("У межах заборони", "Inside ban"), render: (r) => (r.inside_window ? <Badge tone="crit">{t("так", "yes")}</Badge> : t("ні", "no")) },
                  ]}
                />
              </>
            ) : (
              <Empty icon="ok">{t("Жодного зв'язку з покараними фірмами через засновників, керівників чи контакти.", "No link to a sanctioned firm through founders, directors or contacts.")}</Empty>
            )}
          </Panel>
        </Reveal>
      )}

      <h2 className="pt-4 font-serif text-[24px] font-semibold text-ink">{t("Чи працюють санкції?", "Do sanctions work?")}</h2>
      <div className="grid grid-cols-1 gap-5 xl:grid-cols-[1.4fr_1fr]">
        <Reveal>
          <Panel title={t("Виграш найдешевшої пропозиції за статусом фірми", "Win rate of the cheapest bid by the firm's status")}>
            {eff.data ? <EChart option={effect} height={320} label={t("Частка перемог за статусом санкцій", "Win rate by sanction status")} table={{ columns: [t("Статус", "Status"), t("заявок", "bids"), t("перемог", "wins"), t("частка", "rate")], rows: eff.data.bars.map((b) => [locale === "uk" ? SL[b.status][0] : SL[b.status][1], b.bids, b.wins, pct(b.win_rate, locale, 1)]) }} /> : <Loading label="…" />}
          </Panel>
        </Reveal>
        <Stagger className="grid grid-cols-1 gap-3">
          <Kpi value="0.76" label={t("шанси виграти в межах заборони", "odds of winning inside the ban")} sub={t("проти схожої непокараної фірми", "vs a similar unsanctioned firm")} source="research" />
          <Kpi value="−94%" label={t("перемог через рік після рішення", "wins in the year after the decision")} sub={t("797 фірм; 29% ще подають заявки", "797 firms; 29% still bid")} source="research" />
          <Kpi value="2.6x" label={t("перемоги в межах заборони в обороні", "wins inside the ban in defense")} sub={t("порівняно з усіма галузями", "vs all industries")} source="research" />
        </Stagger>
      </div>

      <h2 className="pt-4 font-serif text-[24px] font-semibold text-ink">{t("Чи повертаються під новим кодом?", "Do they come back under a new code?")}</h2>
      <div className="grid grid-cols-1 gap-5 xl:grid-cols-[1.4fr_1fr]">
        <Reveal>
          <Panel title={t("Фірми, що припинили участь, із наступником", "Firms that stopped bidding with a successor")}>
            {eff.data?.successor_comparison ? <EChart option={successor} height={330} label={t("Частка фірм із наступником", "Share of firms with a successor")} /> : <Loading label="…" />}
          </Panel>
        </Reveal>
        <Stagger className="grid grid-cols-1 gap-3">
          <Kpi value="2.4x" label={t("наступник у покараних фірм частіше", "more often a successor for sanctioned firms")} sub={t("19,3% проти 8,2%; 19,3% проти 9,0% за розміром", "19.3% vs 8.2%; 19.3% vs 9.0% at equal size")} source="research" />
          <Kpi value="14%" label={t("покараних фірм мають наступника", "of sanctioned firms have a successor")} sub={t("той самий засновник, телефон або назва", "same founder, phone or name")} source="research" />
          <Kpi value="23.5%" label={t("перемог повернуто з наступниками", "of wins recovered with successors")} sub={t("проти 5,6% власними силами", "vs 5.6% on their own")} source="research" />
        </Stagger>
      </div>
      <Why>
        {t(
          "Наступник: нова в Prozorro фірма, пов'язана з покараною тим самим засновником чи керівником, телефоном/e-mail або назвою. Це узгоджується з обходом заборони, але не доводить його. Нижня межа: номінальні власники невидимі.",
          "A successor: a firm new to Prozorro linked to the sanctioned one by the same founder or director, phone or email, or name. Consistent with evading the ban, not proof of it. A floor: nominee owners are invisible.",
        )}
      </Why>
      <Reveal>
        <Panel title={t(`Список: ${succ.data?.total ?? "…"} покараних фірм і їхні наступники`, `The list: ${succ.data?.total ?? "…"} sanctioned firms and their successors`)}>
          <Input value={sq} onChange={(e) => setSq(e.target.value)} placeholder={t("Пошук (назва або код)", "Search (name or code)")} className="mb-3 max-w-sm" />
          <DataTable
            rows={succ.data?.rows ?? []}
            searchable={false}
            filename="successor_firms.csv"
            cols={[
              { key: "edrpou", label: "EDRPOU", href: (r) => `/company/${r.edrpou}` },
              { key: "name", label: t("Назва", "Name") },
              { key: "anchor", label: t("Рішення", "Decision") },
              { key: "wins_before", label: t("Перемог до", "Wins before"), align: "right" },
              { key: "wins_after", label: t("Перемог після", "Wins after"), align: "right" },
              { key: "n_succ", label: t("Наступників", "Successors"), align: "right" },
              { key: "successors", label: t("Коди наступників", "Successor codes") },
              { key: "succ_wins_after", label: t("Їхні перемоги", "Their wins"), align: "right" },
            ]}
          />
        </Panel>
      </Reveal>
    </div>
  );
}
