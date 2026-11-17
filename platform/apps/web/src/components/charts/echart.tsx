"use client";

import { BarChart, CustomChart, HeatmapChart, LineChart, SankeyChart, ScatterChart } from "echarts/charts";
import {
  AriaComponent,
  DataZoomComponent,
  GridComponent,
  LegendComponent,
  MarkAreaComponent,
  MarkLineComponent,
  MarkPointComponent,
  TooltipComponent,
  VisualMapComponent,
} from "echarts/components";
import * as echarts from "echarts/core";
import type { EChartsCoreOption } from "echarts/core";
import { CanvasRenderer } from "echarts/renderers";
import { useReducedMotion } from "motion/react";
import { Table2 } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { cn } from "@/lib/cn";
import { usePrefs } from "@/lib/prefs";

echarts.use([
  BarChart, LineChart, HeatmapChart, ScatterChart, SankeyChart, CustomChart,
  GridComponent, TooltipComponent, LegendComponent, MarkLineComponent, MarkAreaComponent, MarkPointComponent,
  VisualMapComponent, DataZoomComponent, AriaComponent, CanvasRenderer,
]);

export type Tokens = Record<
  | "surface" | "page" | "ink" | "ink2" | "muted" | "axis" | "grid" | "line" | "lineStrong"
  | "s1" | "s2" | "s3" | "s4" | "s5" | "s7" | "good" | "warn" | "serious" | "crit" | "divLo" | "divMid" | "divHi" | "font",
  string
>;

const VARS: [keyof Tokens, string][] = [
  ["surface", "--surface"], ["page", "--page"], ["ink", "--ink"], ["ink2", "--ink-2"], ["muted", "--muted"], ["axis", "--axis"],
  ["grid", "--grid"], ["line", "--line"], ["lineStrong", "--line-strong"], ["s1", "--s1"], ["s2", "--s2"], ["s3", "--s3"],
  ["s4", "--s4"], ["s5", "--s5"], ["s7", "--s7"], ["good", "--good"], ["warn", "--warn"], ["serious", "--serious"],
  ["crit", "--crit"], ["divLo", "--div-lo"], ["divMid", "--div-mid"], ["divHi", "--div-hi"],
];

/** Current design tokens as plain colour strings (canvas charts cannot read CSS variables). */
export function useTokens(): Tokens {
  const { theme } = usePrefs();
  return useMemo(() => {
    if (typeof window === "undefined") return FALLBACK;
    const cs = getComputedStyle(document.documentElement);
    const t = Object.fromEntries(VARS.map(([k, v]) => [k, cs.getPropertyValue(v).trim()])) as Tokens;
    t.font = getComputedStyle(document.body).fontFamily;
    return t.ink ? t : FALLBACK;
    // theme is the dependency: the CSS variables change when it does
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [theme]);
}

const FALLBACK = ({
      surface: "#1a1a19", page: "#0d0d0d", ink: "#f0efec", ink2: "#c3c2b7", muted: "#8f8e85", axis: "#898781", grid: "#2c2c2a",
      line: "#2c2c2a", lineStrong: "#383835", s1: "#3987e5", s2: "#d95926", s3: "#199e70", s4: "#c98500", s5: "#d55181",
      s7: "#9085e9", good: "#0ca30c", warn: "#fab219", serious: "#ec835a", crit: "#d03b3b", divLo: "#3987e5", divMid: "#383835",
      divHi: "#e66767", font: "Inter, system-ui, sans-serif",
    } as Tokens);

/** Shared chart chrome: recessive axes and grid, the app's type, a tooltip on the page surface. */
export function base(t: Tokens): EChartsCoreOption {
  return {
    backgroundColor: "transparent",
    textStyle: { fontFamily: t.font, color: t.ink2, fontSize: 12 },
    grid: { left: 8, right: 16, top: 28, bottom: 8, containLabel: true },
    tooltip: {
      backgroundColor: t.page,
      borderColor: t.lineStrong,
      borderWidth: 1,
      padding: [8, 10],
      textStyle: { color: t.ink, fontFamily: t.font, fontSize: 12 },
      extraCssText: "border-radius:10px;box-shadow:0 10px 30px -10px rgba(0,0,0,.45)",
      confine: true,
    },
    legend: { textStyle: { color: t.ink2, fontFamily: t.font }, icon: "roundRect", itemWidth: 10, itemHeight: 10, top: 0 },
    aria: { enabled: true, decal: { show: false } },
  };
}

export function axis(t: Tokens, extra: Record<string, unknown> = {}) {
  return {
    axisLine: { lineStyle: { color: t.lineStrong } },
    axisTick: { show: false },
    axisLabel: { color: t.muted, fontFamily: t.font, fontSize: 11 },
    splitLine: { lineStyle: { color: t.grid } },
    nameTextStyle: { color: t.muted, fontFamily: t.font, fontSize: 11 },
    ...extra,
  };
}

type TableData = { columns: string[]; rows: (string | number | null)[][] };

export function EChart({
  option,
  height = 320,
  label,
  table,
  onEvent,
  className,
}: {
  option: (t: Tokens) => EChartsCoreOption;
  height?: number;
  label: string;
  table?: TableData;
  onEvent?: { name: string; handler: (p: unknown) => void };
  className?: string;
}) {
  const ref = useRef<HTMLDivElement>(null);
  const chart = useRef<echarts.ECharts | null>(null);
  const t = useTokens();
  const reduce = useReducedMotion();
  const [visible, setVisible] = useState(false);
  const [showTable, setShowTable] = useState(false);
  const opt = useMemo(() => option(t), [option, t]);

  // initialise only once the chart scrolls into view, so its entrance animation is seen
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const io = new IntersectionObserver((es) => es.some((e) => e.isIntersecting) && setVisible(true), { rootMargin: "0px 0px -10% 0px" });
    io.observe(el);
    return () => io.disconnect();
  }, []);

  useEffect(() => {
    if (!visible || !ref.current || showTable) return;
    const c = echarts.init(ref.current, undefined, { renderer: "canvas" });
    chart.current = c;
    const ro = new ResizeObserver(() => c.resize());
    ro.observe(ref.current);
    return () => {
      ro.disconnect();
      c.dispose();
      chart.current = null;
    };
  }, [visible, showTable]);

  useEffect(() => {
    const c = chart.current;
    if (!c) return;
    c.setOption(
      { animation: !reduce, animationDuration: 700, animationDurationUpdate: 450, animationEasing: "cubicOut", ...opt },
      { notMerge: true },
    );
  }, [opt, reduce, visible, showTable]);

  useEffect(() => {
    const c = chart.current;
    if (!c || !onEvent) return;
    c.on(onEvent.name, onEvent.handler);
    return () => {
      c.off(onEvent.name, onEvent.handler);
    };
  }, [onEvent, visible, showTable]);

  return (
    <div className={cn("relative", className)}>
      {table && (
        <button
          onClick={() => setShowTable((s) => !s)}
          className="absolute right-0 top-0 z-10 inline-flex items-center gap-1 rounded-md px-2 py-1 text-[11px] text-muted hover:bg-surface-2 hover:text-ink"
          aria-pressed={showTable}
        >
          <Table2 className="h-3.5 w-3.5" aria-hidden /> {showTable ? "chart" : "table"}
        </button>
      )}
      {showTable && table ? (
        <div className="max-h-[480px] overflow-auto rounded-lg hairline" style={{ minHeight: Math.min(height, 200) }}>
          <table className="w-full text-left text-[12.5px]">
            <thead className="sticky top-0 bg-surface-2">
              <tr>{table.columns.map((c) => <th key={c} className="px-3 py-2 font-medium text-ink-2">{c}</th>)}</tr>
            </thead>
            <tbody>
              {table.rows.map((r, i) => (
                <tr key={i} className="border-t border-line">
                  {r.map((v, j) => <td key={j} className="num px-3 py-1.5 text-ink">{v ?? "–"}</td>)}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <div ref={ref} role="img" aria-label={label} style={{ height }} className="w-full" />
      )}
    </div>
  );
}
