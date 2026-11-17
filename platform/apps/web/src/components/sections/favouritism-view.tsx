"use client";

import { useCallback, useState } from "react";
import { axis, base, EChart, type Tokens } from "@/components/charts/echart";
import { DataTable } from "@/components/data/data-table";
import { Reveal, Stagger, Swap } from "@/components/motion/reveal";
import { Button, ErrorState, Field, Input, Kpi, Loading, PageHeader, Panel, Segmented, Toolbar, Why } from "@/components/ui/primitives";
import { useApi } from "@/lib/api";
import { num, pct, uahShort } from "@/lib/format";
import { usePrefs } from "@/lib/prefs";

type Top = { row: string; who: string; supplier: string; edrpou: string; wins: number; expected: number; ratio: number; bids: number };
type Resp = { level: string; top: Top[]; all: Record<string, string | number | boolean>[]; n: number };
export type Lens = { total: number; hhi: number; top1: number; direct: number; national_hhi: number; national_top1: number; suppliers: number } | null;
export type Profile = { buyer: string; lens: Lens; suppliers: { supplier: string; edrpou: string; m_uah: number; share: number; direct: number | null; contracts: number }[] };

export function BuyerLens({ lens }: { lens: NonNullable<Lens> }) {
  const { t, locale } = usePrefs();
  return (
    <Stagger className="grid grid-cols-1 gap-3 sm:grid-cols-3">
      <Kpi value={num(lens.hhi, locale)} compare={`vs ${num(lens.national_hhi, locale)}`} label={t("HHI замовника", "Buyer HHI")} sub={t("медіана по Україні; понад 2 500 = висока концентрація", "national median; above 2,500 = highly concentrated")} source="live" />
      <Kpi value={pct(lens.top1, locale)} compare={`vs ${pct(lens.national_top1, locale)}`} label={t("частка найбільшого постачальника", "largest supplier's share")} sub={t("медіана по Україні", "national median")} source="live" />
      <Kpi value={pct(lens.direct, locale)} label={t("без конкурентних торгів", "awarded without a competitive tender")} sub={`${t("з", "of")} ${uahShort(lens.total, locale)}, 2018-2025, ${t("номінально", "nominal")}`} source="live" />
    </Stagger>
  );
}

export function SupplierTable({ p }: { p: Profile }) {
  const { t, locale } = usePrefs();
  return (
    <DataTable
      rows={p.suppliers}
      searchable={false}
      cols={[
        { key: "supplier", label: t("Постачальник", "Supplier"), href: (r) => `/company/${r.edrpou}` },
        { key: "edrpou", label: "EDRPOU" },
        { key: "m_uah", label: t("млн ₴", "M UAH"), align: "right", render: (r) => num(r.m_uah, locale, 1) },
        { key: "share", label: t("частка, %", "share, %"), align: "right", render: (r) => num(r.share, locale, 1) },
        { key: "direct", label: t("без торгів, %", "direct, %"), align: "right", render: (r) => num(r.direct, locale) },
        { key: "contracts", label: t("договорів", "contracts"), align: "right" },
      ]}
    />
  );
}

export function FavouritismView() {
  const { t, locale } = usePrefs();
  const [level, setLevel] = useState<"officer" | "buyer">("officer");
  const [q, setQ] = useState("");
  const [dq, setDq] = useState("");
  const [buyer, setBuyer] = useState("");
  const [bq, setBq] = useState("");
  const f = useApi<Resp>("/favouritism", { level, q: dq });
  const prof = useApi<Profile>(/^\d{8}$/.test(bq) ? `/buyer/${bq}` : null);

  const dumbbell = useCallback(
    (tk: Tokens) => {
      const top = [...(f.data?.top ?? [])].reverse();
      return {
        ...base(tk),
        grid: { left: 8, right: 24, top: 34, bottom: 8, containLabel: true },
        legend: { ...(base(tk).legend as object), data: [t("очікувано", "expected"), t("фактично", "actual")] },
        tooltip: { ...(base(tk).tooltip as object), trigger: "item", formatter: (p: { seriesName: string; dataIndex: number }) => { const r = top[p.dataIndex]; return `${r.row}<br/>${num(r.wins, locale)} ${t("перемог", "wins")} · ${t("очікувано", "expected")} ${num(r.expected, locale, 1)} · ${num(r.ratio, locale, 1)}x · ${num(r.bids, locale)} ${t("заявок", "bids")}`; } },
        xAxis: { type: "value", ...axis(tk), name: t("перемог", "wins"), nameLocation: "middle", nameGap: 24 },
        yAxis: { type: "category", data: top.map((r) => r.row), ...axis(tk, { splitLine: { show: false } }), axisLabel: { color: tk.ink2, fontSize: 10.5, width: 380, overflow: "truncate" } },
        series: [
          { type: "custom", renderItem: (_: unknown, api: { value: (i: number) => number; coord: (v: number[]) => number[]; style: (o: object) => object }) => { const a = api.coord([api.value(0), api.value(2)]); const b = api.coord([api.value(1), api.value(2)]); return { type: "line", shape: { x1: a[0], y1: a[1], x2: b[0], y2: b[1] }, style: { stroke: tk.lineStrong, lineWidth: 4, lineCap: "round" } }; }, data: top.map((r, i) => [r.expected, r.wins, i]), silent: true, z: 1 },
          { name: t("очікувано", "expected"), type: "scatter", data: top.map((r) => r.expected), symbolSize: 11, itemStyle: { color: tk.muted, borderColor: tk.surface, borderWidth: 2 }, z: 2 },
          { name: t("фактично", "actual"), type: "scatter", data: top.map((r) => r.wins), symbolSize: 13, itemStyle: { color: tk.s2, borderColor: tk.surface, borderWidth: 2 }, z: 3 },
        ],
      };
    },
    [f.data, t, locale],
  );

  const excess = useCallback(
    (tk: Tokens) => ({
      ...base(tk),
      grid: { left: 8, right: 60, top: 8, bottom: 30, containLabel: true },
      xAxis: { type: "value", max: 1500, ...axis(tk), name: t("надлишковий HHI понад колег", "excess HHI above peers"), nameLocation: "middle", nameGap: 24 },
      yAxis: { type: "category", data: [t("Центральні міністерства", "Central ministries"), t("Комунальні підприємства, лікарні", "Municipal enterprises, hospitals"), t("Міські ради, департаменти", "City councils, municipal depts")], ...axis(tk, { splitLine: { show: false } }), axisLabel: { color: tk.ink2 } },
      series: [{ type: "bar", barMaxWidth: 18, data: [{ value: 365, itemStyle: { color: tk.lineStrong } }, { value: 1181, itemStyle: { color: tk.s2 } }, { value: 1228, itemStyle: { color: tk.s2 } }], itemStyle: { borderRadius: [0, 4, 4, 0] }, label: { show: true, position: "right", color: tk.ink2, formatter: (p: { value: number }) => `+${num(p.value, locale)}` } }],
    }),
    [t, locale],
  );

  const channels = [
    { c: t("відхилити дешевшого суперника", "reject a cheaper rival"), fav: "10.35%", ord: "12.24%", v: t("відхилено, 0,85x", "rejected, 0.85x"), ours: t("Погоджуємось. Але ДАСУ: пропозицію фаворита слід було відхилити, 54,6% проти 37,7%", "Agree. But DASU: the favourite's own bid should have been rejected, 54.6% vs 37.7%") },
    { c: t("пряма закупівля понад 200 тис.", "direct award over 200k"), fav: "38.73%", ord: "26.16%", v: t("підтверджено, 1,48x", "confirmed, 1.48x"), ours: t("Розрив відтворено (1,49x), але в межах замовника 1,22x, а з комунальними послугами 0,86x (перший прохід)", "Gap reproduced (1.49x), but 1.22x within the same buyer and 0.86x with utilities included (first pass)") },
    { c: t("пов'язаний суперник", "linked losing rival"), fav: "0.110%", ord: "0.064%", v: t("підтверджено, 1,73x", "confirmed, 1.73x"), ours: t("Напрям тримається, але рідко і переважно до вторгнення. Спільні власники: обидві покарані АМКУ 10,1% проти 1,2%", "Holds in direction, but rare and mostly pre-war. Shared owners: both sanctioned by AMCU 10.1% vs 1.2%") },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow={t("Скринінг · 6", "Screens · 6")}
        title={t("Хто кого обирає понад очікування", "Who keeps choosing whom, beyond expectation")}
        lede={t(
          "Очікування: результат постачальника в інших замовників/посадовців із поправкою на кількість учасників. Позначено, якщо перемог щонайменше вдвічі більше (FDR < 1%). Це шаблони для перевірки, а не звинувачення.",
          "Expected: the supplier's record at other buyers/officers, adjusted for crowding. Flagged at twice the expected wins (FDR < 1%). Patterns to review, not accusations.",
        )}
      />
      <Toolbar>
        <Field label={t("Рівень", "Level")}>
          <Segmented label="level" value={level} onChange={setLevel} options={[{ value: "officer", label: t("Уповноважена особа", "Officer") }, { value: "buyer", label: t("Замовник", "Buyer") }]} />
        </Field>
        <Field label={t("Пошук (ПІБ, замовник, код)", "Search (name, buyer, code)")} className="min-w-64 flex-1">
          <Input value={q} onChange={(e) => setQ(e.target.value)} onKeyDown={(e) => e.key === "Enter" && setDq(q)} onBlur={() => setDq(q)} />
        </Field>
      </Toolbar>
      {f.error && <ErrorState error={f.error} />}
      {f.isLoading && <Loading label="…" />}
      {f.data && (
        <Swap k={`${level}-${dq}`} className="space-y-5">
          <Panel title={t("22 найбільші перевищення: очікувано проти фактично", "The 22 largest excesses: expected vs actual")}>
            <EChart option={dumbbell} height={140 + 30 * f.data.top.length} label={t("Очікувані та фактичні перемоги", "Expected and actual wins")} table={{ columns: [t("Пара", "Pair"), t("перемог", "wins"), t("очікувано", "expected"), "x"], rows: f.data.top.map((r) => [r.row, r.wins, num(r.expected, locale, 1), num(r.ratio, locale, 1)]) }} />
          </Panel>
          <Stagger className="grid grid-cols-1 gap-3 md:grid-cols-3">
            <Kpi value="54.5%" compare="vs 41.7%" label={t("ДАСУ: пропозицію слід було відхилити", "DASU: bid should have been rejected")} sub={t("тендери обраного постачальника vs інші", "favoured supplier's tenders vs others")} source="research" />
            <Kpi value="17.7%" compare="vs 12.5%" label={t("постачальники «йдуть» за посадовцем", "suppliers follow the officer")} sub={t("той самий ПІБ і телефон, p = 3e-4", "same name and phone, p = 3e-4")} source="research" />
            <Kpi value="43%" label={t("видно лише на рівні посадовця", "visible only at officer level")} sub={t("70 з 161 шаблону", "70 of 161 patterns")} source="research" />
          </Stagger>
          <Reveal>
            <Panel title={t(`Усі позначені зв'язки (${f.data.n})`, `All flagged relationships (${f.data.n})`)}>
              <DataTable
                rows={f.data.all}
                filename={`favouritism_${level}.csv`}
                cols={Object.keys(f.data.all[0] ?? {}).filter((k) => !["who"].includes(k)).slice(0, 10).map((k) => ({
                  key: k,
                  label: k,
                  align: typeof f.data!.all[0][k] === "number" ? ("right" as const) : undefined,
                  render: (r: Record<string, string | number | boolean>) => (typeof r[k] === "number" ? num(r[k] as number, locale, Number.isInteger(r[k]) ? 0 : 2) : String(r[k] ?? "–")),
                  href: k === "edrpou" ? (r: Record<string, string | number | boolean>) => `/company/${r.edrpou}` : k === "buyer_id" || k === "main_buyer" ? (r: Record<string, string | number | boolean>) => `/buyer/${r[k]}` : undefined,
                }))}
              />
            </Panel>
          </Reveal>
        </Swap>
      )}

      <h2 className="pt-4 font-serif text-[24px] font-semibold text-ink">{t("Бік замовника: концентрація понад регіональних колег", "The buyer's side: concentration beyond regional peers")}</h2>
      <Why>
        {t(
          "Чи віддає замовник значно більше грошей одному постачальнику, ніж сусідні замовники того ж сектору? Фаворит: щонайменше 5x частки серед колег (FDR q < 0,05). Ці цифри подано як повідомлені в дослідженні.",
          "Does a buyer send far more money to one supplier than neighbouring buyers in the same sector? Favoured = at least 5x the peer market share (FDR q < 0.05). These figures are shown as reported by the study.",
        )}
      </Why>
      <Stagger className="grid grid-cols-1 gap-3 md:grid-cols-3">
        <Kpi value="2,067" label={t("медіана HHI замовника", "median buyer HHI")} sub={t("усі канали", "all channels")} source="reported" />
        <Kpi value="39.5%" label={t("замовнико-років понад 2 500", "of buyer-years above 2,500")} sub={t("поріг антимонопольних органів США", "the US antitrust line")} source="reported" />
        <Kpi value="279 / 290" label={t("замовників з фаворитом не сконцентровані", "buyers with a favoured supplier are not concentrated")} sub={t("тому концентрація сама по собі не сигнал", "so concentration alone is not the signal")} source="reported" />
      </Stagger>
      <Panel title={t("Надлишковий HHI за типом замовника", "Excess HHI by buyer type")}>
        <EChart option={excess} height={220} label="Excess HHI" />
      </Panel>
      <Panel title={t("Канали і наша перевірка", "Channels and our check")}>
        <DataTable
          rows={channels}
          searchable={false}
          cols={[{ key: "c", label: t("Канал", "Channel") }, { key: "fav", label: t("фаворит", "favoured"), align: "right" }, { key: "ord", label: t("звичайний", "ordinary"), align: "right" }, { key: "v", label: t("Висновок дослідження", "The study's verdict") }, { key: "ours", label: t("Наша перевірка", "Our check"), render: (r) => <span className="whitespace-normal">{r.ours}</span> }]}
        />
      </Panel>
      <Panel title={t("Профіль замовника", "Buyer profile")}>
        <div className="flex flex-col gap-2 sm:flex-row">
          <Input value={buyer} onChange={(e) => setBuyer(e.target.value)} onKeyDown={(e) => e.key === "Enter" && setBq(buyer.trim())} placeholder={t("напр. 02142359 або 04348409", "e.g. 02142359 or 04348409")} className="font-mono" />
          <Button variant="primary" onClick={() => setBq(buyer.trim())}>{t("Показати", "Show")}</Button>
        </div>
        {prof.isFetching && <Loading label="…" />}
        {prof.error && <ErrorState error={prof.error} className="mt-3" />}
        {prof.data && (prof.data.lens ? (
          <div className="mt-4 space-y-4">
            <BuyerLens lens={prof.data.lens} />
            <SupplierTable p={prof.data} />
            <Why>{t("Висока частка може бути природною монополією (тепло, вода) або малими закупівлями.", "A high share can be a natural monopoly (heat, water) or a small buyer.")}</Why>
          </div>
        ) : <p className="mt-3 text-sm text-muted">{t("Немає договорів 2018-2025 для цього коду.", "No contracts in 2018 to 2025 for this code.")}</p>)}
      </Panel>
      <Panel title={t("Два приклади, з виправленими цифрами", "Two case studies, with corrected figures")}>
        <div className="space-y-3 text-[14px] leading-relaxed text-ink-2">
          <p>{t(
            "02142359. Це управління освіти Марганецької міської ради (Дніпропетровська обл.), а не Миколаєва. Без торгів 84,7% з 419,6 млн ₴ (2018-2025), що відтворює заявлені 82%. Але один прямий договір, 233,2 млн ₴ у грудні 2023 на капремонт ліцею № 11 з ТОВ «БК Профіжитлобуд» (42459279), становить 55,6% усіх витрат.",
            "02142359. The buyer is the education department of Marhanets (Dnipropetrovsk region), not Mykolaiv. 84.7% of 419.6M UAH (2018 to 2025) was awarded without a tender, which reproduces the reported 82%. But one direct contract, 233.2M UAH in December 2023 for the repair of Lyceum No. 11 to BK Profizhytlobud (42459279), is 55.6% of all spend.",
          )}</p>
          <p>{t(
            "04348409. Оліївська сільська рада. 92% процедур без торгів або переговорні. Сигнал дає одна пара зі спільною уповноваженою особою (ВКФ «Урарту» 13577250 і ПП «Євробуд-9» 36427918): 7 з 90 конкурентних лотів, приблизно 24x від середнього по країні, а не 100x.",
            "04348409. Oliivka village council. 92% of procedures were direct or negotiated. The signal is one pair sharing a signatory (VKF Urartu 13577250 and PP Yevrobud-9 36427918): 7 of 90 contested lots, about 24x the national rate, not 100x.",
          )}</p>
        </div>
      </Panel>
    </div>
  );
}
