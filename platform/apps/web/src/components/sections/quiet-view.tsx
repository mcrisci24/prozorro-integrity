"use client";

import { useRouter } from "next/navigation";
import { useCallback, useState } from "react";
import { axis, base, EChart, type Tokens } from "@/components/charts/echart";
import { DataTable } from "@/components/data/data-table";
import { Reveal, Stagger, Swap } from "@/components/motion/reveal";
import { Badge, ErrorState, Field, Kpi, Loading, PageHeader, Panel, Range, Toolbar, Why } from "@/components/ui/primitives";
import { useApi } from "@/lib/api";
import { num, pct } from "@/lib/format";
import { usePrefs } from "@/lib/prefs";

type Pt = { firm_a: string; name_a: string; firm_b: string; name_b: string; n_shared: number; share_just_two: number; asymmetry: number; owner: number; both_amcu: number; tier?: string };
type Resp = {
  density: { bins: number; counts: number[][]; n: number };
  points: Pt[];
  zone: Pt[];
  kpis: { tied_in_zone: number; tied_in_zone_both_amcu: number | null; other_in_zone_both_amcu: number | null; pairs_screened: number };
  zone_box: { x0: number; y0: number };
};

export function QuietView() {
  const { t, locale } = usePrefs();
  const router = useRouter();
  const [mn, setMn] = useState(5);
  const [applied, setApplied] = useState(5);
  const q = useApi<Resp>("/quiet-markets", { min_shared: applied });

  const option = useCallback(
    (tk: Tokens) => {
      const d = q.data;
      if (!d) return {};
      const B = d.density.bins;
      const heat: [number, number, number][] = [];
      d.density.counts.forEach((row, i) => row.forEach((c, j) => c && heat.push([(i + 0.5) / B, (j + 0.5) / B, c])));
      const max = Math.max(1, ...heat.map((h) => h[2]));
      const series = (own: number, color: string, label: string) => {
        const g = d.points.filter((p) => p.owner === own);
        return {
          name: `${label} (${g.length})`,
          type: "scatter",
          itemStyle: { color },          // series colour, so the legend swatch matches the points
          data: g.map((p) => ({
            value: [p.share_just_two, p.asymmetry],
            p,
            symbolSize: Math.min(30, Math.max(8, Math.sqrt(p.n_shared) * 3)),
            itemStyle: { color, opacity: 0.92, borderColor: p.both_amcu ? tk.crit : tk.surface, borderWidth: p.both_amcu ? 3 : 1.2 },
          })),
          z: 3,
        };
      };
      return {
        ...base(tk),
        grid: { left: 8, right: 16, top: 40, bottom: 34, containLabel: true },
        tooltip: {
          ...(base(tk).tooltip as object),
          trigger: "item",
          formatter: (pp: { data: { p?: Pt } }) => {
            const p = pp.data?.p;
            if (!p) return "";
            return `${p.name_a ?? p.firm_a} ↔ ${p.name_b ?? p.firm_b}<br/>${t("спільних лотів", "shared lots")}: ${p.n_shared}<br/>${t("лише вдвох", "only the two")}: ${pct(p.share_just_two, locale)} · ${t("асиметрія", "asymmetry")}: ${num(p.asymmetry, locale, 2)}`;
          },
        },
        legend: { ...(base(tk).legend as object) },
        xAxis: { type: "value", min: 0, max: 1.02, ...axis(tk), name: t("частка спільних лотів, де були лише вони двоє", "share of shared lots with only these two bidders"), nameLocation: "middle", nameGap: 26, axisLabel: { color: tk.muted, formatter: (v: number) => pct(v, locale) } },
        yAxis: { type: "value", min: 0, max: 1.05, ...axis(tk), name: t("наскільки один завжди виграє", "how much one side always wins"), nameTextStyle: { color: tk.muted, align: "left" } },
        series: [
          {
            name: t("усі інші пари (щільність)", "all other pairs (density)"),
            type: "custom",
            silent: true,
            z: 1,
            itemStyle: { color: tk.ink2 },
            // each bin is drawn as a rectangle that exactly fills its cell of the 0-1 grid
            renderItem: (_: unknown, api: { value: (i: number) => number; coord: (v: number[]) => number[] }) => {
              const half = 0.5 / B;
              const [x0, y0] = api.coord([api.value(0) - half, api.value(1) + half]);
              const [x1, y1] = api.coord([api.value(0) + half, api.value(1) - half]);
              return { type: "rect", shape: { x: x0, y: y0, width: x1 - x0, height: y1 - y0 }, style: { fill: tk.ink2, opacity: 0.04 + 0.42 * Math.sqrt(api.value(2) / max) } };
            },
            data: heat,
            markArea: {
              silent: true,
              itemStyle: { color: "rgba(208,59,59,0.06)", borderColor: tk.crit, borderType: "dashed", borderWidth: 1 },
              label: { show: true, position: "insideTop", color: tk.crit, fontSize: 11, formatter: t("зона інсценованої конкуренції", "staged-competition zone") },
              data: [[{ xAxis: d.zone_box.x0, yAxis: d.zone_box.y0 }, { xAxis: 1.02, yAxis: 1.05 }]],
            },
          },
          series(0, tk.s2, t("спільний телефон/e-mail", "shared phone/email")),
          series(1, tk.s1, t("спільний власник", "shared owner")),
        ],
      };
    },
    [q.data, t, locale],
  );

  return (
    <div className="space-y-5">
      <PageHeader
        eyebrow={t("Скринінг · 3", "Screens · 3")}
        title={t("Тихі ринки: інсценована конкуренція без жодної скарги", "Quiet markets: staged competition nobody complains about")}
        lede={t(
          "У фіктивній конкуренції переможений належить тому самому власнику, тож скаржитися нікому. Правило, а не модель на минулих справах: не повторює упередженості скарг.",
          "In staged competition the loser belongs to the same owner, so nobody complains. A rule, not a model trained on past cases, so it does not repeat complaint bias.",
        )}
      />
      <Toolbar>
        <Field label={t("Мінімум спільних лотів", "Minimum shared lots")} className="w-full max-w-md">
          <div onPointerUp={() => setApplied(mn)} onKeyUp={() => setApplied(mn)}>
            <Range label="min shared" min={3} max={30} value={mn} onChange={setMn} />
          </div>
        </Field>
      </Toolbar>
      {q.error && <ErrorState error={q.error} />}
      {q.isLoading && <Loading label={t("Будуємо карту пар…", "Mapping every pair…")} />}
      {q.data && (
        <Swap k={String(applied)} className="space-y-5">
          <Panel
            title={t("Пари учасників: як часто лише вдвох і наскільки однобокі перемоги", "Bidder pairs: how often alone together, and how lopsided the wins")}
            subtitle={t("Розмір точки = спільні лоти. Червоне кільце: обидві фірми з рішенням АМКУ. Натисніть, щоб відкрити пару.", "Dot size = shared lots. Red ring: both firms have an AMCU decision. Click to open the pair.")}
          >
            <EChart
              option={option}
              height={560}
              label={t("Розсіювання пар учасників", "Scatter of bidder pairs")}
              onEvent={{ name: "click", handler: (p) => { const pt = (p as { data?: { p?: Pt } }).data?.p; if (pt) router.push(`/pair/${pt.firm_a}/${pt.firm_b}`); } }}
            />
          </Panel>
          <Stagger className="grid grid-cols-1 gap-3 md:grid-cols-3">
            <Kpi value={num(q.data.kpis.tied_in_zone, locale)} label={t("пов'язаних пар у зоні", "tied pairs in the zone")} sub={t("пріоритет для перевірки", "priority for review")} source="live" />
            <Kpi value={q.data.kpis.tied_in_zone_both_amcu === null ? "–" : pct(q.data.kpis.tied_in_zone_both_amcu, locale)} label={t("з них обидві вже покарані АМКУ", "of them both already sanctioned")} source="live" />
            <Kpi value={q.data.kpis.other_in_zone_both_amcu === null ? "–" : pct(q.data.kpis.other_in_zone_both_amcu, locale)} label={t("серед решти пар у зоні", "among other pairs in the zone")} source="live" />
          </Stagger>
          <Reveal>
            <Panel title={t("Пари в зоні", "Pairs in the zone")}>
              <DataTable
                rows={q.data.zone}
                filename="quiet_markets.csv"
                cols={[
                  { key: "tier", label: t("Рівень", "Tier"), render: (r) => <Badge tone={r.tier === "investigate first" ? "crit" : "warn"}>{r.tier === "investigate first" ? t("перевірити першими", "investigate first") : t("перевірити", "investigate")}</Badge> },
                  { key: "name_a", label: t("Фірма A", "Firm A"), href: (r) => `/company/${r.firm_a}` },
                  { key: "name_b", label: t("Фірма B", "Firm B"), href: (r) => `/company/${r.firm_b}` },
                  { key: "n_shared", label: t("Спільних лотів", "Shared lots"), align: "right", href: (r) => `/pair/${r.firm_a}/${r.firm_b}` },
                  { key: "share_just_two", label: t("Лише вдвох", "Only the two"), align: "right", render: (r) => pct(r.share_just_two, locale) },
                  { key: "asymmetry", label: t("Асиметрія", "Asymmetry"), align: "right", render: (r) => num(r.asymmetry, locale, 2) },
                  { key: "owner", label: t("Зв'язок", "Tie"), render: (r) => (r.owner ? t("власник", "owner") : t("контакт", "contact")) },
                  { key: "both_amcu", label: t("Обидві АМКУ", "Both AMCU"), render: (r) => (r.both_amcu ? <Badge tone="crit">{t("так", "yes")}</Badge> : "–") },
                ]}
              />
            </Panel>
          </Reveal>
          <h3 className="pt-2 font-serif text-[20px] font-semibold text-ink">{t("Де провести межу: перевірені правила", "Where to draw the line: calibrated rules")}</h3>
          <Stagger className="grid grid-cols-1 gap-3 md:grid-cols-3">
            <Kpi value="10.3x" label={t("ПЕРЕВІРИТИ ПЕРШИМИ", "INVESTIGATE FIRST")} sub={t("10+ спільних лотів і спільний власник, телефон або e-mail: 105 пар, 12,4% обидві покарані", "10+ shared lots and a shared owner, phone or email: 105 pairs, 12.4% both sanctioned")} source="research" />
            <Kpi value="8.6x" label={t("ПЕРЕВІРИТИ", "INVESTIGATE")} sub={t("будь-який такий зв'язок: 492 пари, 10,4%", "any such tie: 492 pairs, 10.4%")} source="research" />
            <Kpi value="2.5x" label={t("СТЕЖИТИ", "WATCH")} sub={t("10+ лотів і вдвох на 40%+ із них: 5 706 пар", "10+ lots, alone together on 40%+ of them: 5,706 pairs")} source="research" />
          </Stagger>
          <Why>
            {t(
              "Форма точки сама по собі слабка: часті зустрічі, лише вдвох чи однобокі перемоги дають щонайбільше 1,7x. Сигнал дає зв'язок. Тож правило не «будь-яка велика точка», а «будь-яка точка зі зв'язком, і спершу великі».",
              "The shape of a dot alone is weak: meeting often, being alone together or lopsided wins give at most 1.7x. The tie is the signal. So the rule is not 'any big dot', but 'any dot with a tie, and the big ones first'.",
            )}
          </Why>
        </Swap>
      )}
    </div>
  );
}
