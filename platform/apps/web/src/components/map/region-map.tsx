"use client";

import type { IControl } from "maplibre-gl";
import { useEffect, useRef } from "react";
import { useTokens } from "@/components/charts/echart";
import { diverging } from "@/lib/color";
import { usePrefs } from "@/lib/prefs";

export type Region = { region: string; region_en: string; lat: number; lon: number; all_lots: number; linked_lots: number; ratio: number };
export type Arc = { src: [number, number]; dst: [number, number]; officer: string; from: string; to: string };

const STYLES = {
  dark: "https://basemaps.cartocdn.com/gl/dark-matter-gl-style/style.json",
  light: "https://basemaps.cartocdn.com/gl/positron-gl-style/style.json",
};

/** Extruded columns per region (height = lots contested by linked bidders; colour = share against normal),
 *  arcs for suppliers that followed an officer to a new buyer. MapLibre basemap + deck.gl overlay. */
export function RegionMap({ regions, arcs, height = 520 }: { regions: Region[]; arcs: Arc[]; height?: number }) {
  const el = useRef<HTMLDivElement>(null);
  const t = useTokens();
  const { theme, locale } = usePrefs();

  useEffect(() => {
    let disposed = false;
    let cleanup = () => {};
    (async () => {
      const maplibregl = await import("maplibre-gl");
      maplibregl.setWorkerUrl("/maplibre/maplibre-gl-worker.mjs");
      const { MapboxOverlay } = await import("@deck.gl/mapbox");
      const { ColumnLayer, ArcLayer } = await import("@deck.gl/layers");
      if (disposed || !el.current) return;
      const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
      const map = new maplibregl.Map({
        container: el.current,
        style: STYLES[theme],
        center: [31.2, 48.2],
        zoom: window.innerWidth < 640 ? 4.1 : 5.0,
        pitch: 45,
        bearing: -4,
        attributionControl: { compact: true },
        cooperativeGestures: true,
      });
      map.addControl(new maplibregl.NavigationControl({ visualizePitch: true }), "top-right");
      const overlay = new MapboxOverlay({
        interleaved: false,
        layers: [
          new ColumnLayer<Region>({
            id: "regions",
            data: regions,
            getPosition: (d) => [d.lon, d.lat],
            getElevation: (d) => d.linked_lots,
            elevationScale: 110,
            radius: 15000,
            diskResolution: 24,
            extruded: true,
            pickable: true,
            autoHighlight: true,
            highlightColor: [255, 255, 255, 60],
            getFillColor: (d) => [...diverging(d.ratio, t.divLo, t.divMid, t.divHi), 235],
            transitions: reduce ? undefined : { getElevation: { duration: 1200, easing: (x: number) => 1 - Math.pow(1 - x, 3) } },
          }),
          new ArcLayer<Arc>({
            id: "arcs",
            data: arcs,
            getSourcePosition: (d) => d.src,
            getTargetPosition: (d) => d.dst,
            getSourceColor: [217, 89, 38, 220],
            getTargetColor: [255, 213, 0, 230],
            getWidth: 2.2,
            pickable: true,
            autoHighlight: true,
          }),
        ],
        getTooltip: ({ object }: { object?: Region | Arc }) => {
          if (!object) return null;
          const style = {
            backgroundColor: t.page, color: t.ink, fontSize: "12px", fontFamily: t.font, borderRadius: "10px",
            padding: "8px 10px", border: `1px solid ${t.lineStrong}`,
          };
          if ("ratio" in object) {
            const name = locale === "uk" ? object.region : object.region_en;
            const lots = locale === "uk" ? "лотів із пов'язаними учасниками" : "lots with linked bidders";
            const of = locale === "uk" ? "від норми" : "of normal";
            return { html: `<b>${name}</b><br/>${object.linked_lots.toLocaleString()} ${lots}<br/>${object.ratio.toFixed(1)}x ${of}`, style };
          }
          return { html: `<b>${object.officer}</b><br/>${object.from}<br/>→ ${object.to}`, style };
        },
      });
      map.addControl(overlay as unknown as IControl);
      cleanup = () => {
        map.remove();
      };
    })();
    return () => {
      disposed = true;
      cleanup();
    };
  }, [regions, arcs, theme, t, locale]);

  return <div ref={el} style={{ height }} className="w-full overflow-hidden rounded-xl" role="img" aria-label="Map of Ukraine: lots contested by linked bidders, by region" />;
}
