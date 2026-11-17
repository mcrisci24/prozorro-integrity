"use client";

import type { Core, ElementDefinition } from "cytoscape";
import { Maximize2, Minus, Plus } from "lucide-react";
import { useEffect, useRef } from "react";
import { useTokens } from "@/components/charts/echart";
import { cn } from "@/lib/cn";

const BTN = "grid h-7 w-7 place-items-center rounded-md bg-surface text-ink-2 hairline hover:text-ink";

export type GNode = { id: string; label: string; person?: boolean; amcu?: boolean; kind?: string; comp?: number; degree?: number };
export type GEdge = { a: string; b: string; kind: string };
export type EdgeKinds = Record<string, { label: string; color: "s1" | "s2" | "s3" | "muted" }>;

/** Bidder / ownership network. Companies are circles, people and sole traders diamonds;
 *  a red ring marks an AMCU decision. Edge colour = the kind of tie (legend below the graph). */
export function NetworkGraph({
  nodes,
  edges,
  kinds,
  height = 520,
  onNodeClick,
  label,
  className,
}: {
  nodes: GNode[];
  edges: GEdge[];
  kinds: EdgeKinds;
  height?: number;
  onNodeClick?: (n: GNode) => void;
  label: string;
  className?: string;
}) {
  const el = useRef<HTMLDivElement>(null);
  const cy = useRef<Core | null>(null);
  const t = useTokens();

  useEffect(() => {
    let dead = false;
    (async () => {
      const cytoscape = (await import("cytoscape")).default;
      const fcose = (await import("cytoscape-fcose")).default;
      try {
        cytoscape.use(fcose);
      } catch {
        /* already registered */
      }
      if (dead || !el.current) return;
      const els: ElementDefinition[] = [
        ...nodes.map((n) => ({ data: { ...n, deg: n.degree ?? 1 } })),
        ...edges
          .filter((e) => nodes.some((n) => n.id === e.a) && nodes.some((n) => n.id === e.b))
          .map((e, i) => ({ data: { id: `e${i}`, source: e.a, target: e.b, kind: e.kind } })),
      ];
      const colour = (k: string) => {
        const c = kinds[k]?.color ?? "muted";
        return c === "muted" ? t.muted : t[c];
      };
      const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
      const c = cytoscape({
        container: el.current,
        elements: els,
        wheelSensitivity: 0.25,
        minZoom: 0.15,
        maxZoom: 3,
        style: [
          {
            selector: "node",
            style: {
              "background-color": t.ink,
              width: "mapData(deg, 1, 8, 14, 34)",
              height: "mapData(deg, 1, 8, 14, 34)",
              "border-width": 2,
              "border-color": t.surface,
              label: "",
              "font-family": t.font,
              "font-size": 10,
              color: t.ink2,
              "text-valign": "bottom",
              "text-margin-y": 4,
              "text-wrap": "ellipsis",
              "text-max-width": "140px",
              "text-background-color": t.surface,
              "text-background-opacity": 0.85,
              "text-background-padding": "2px",
            },
          },
          { selector: "node[?person]", style: { shape: "diamond", "background-color": t.ink2 } },
          { selector: "node[?amcu]", style: { "border-color": t.crit, "border-width": 3.5 } },
          { selector: "node[kind = 'focus']", style: { "background-color": t.s1, width: 30, height: 30, label: "data(label)" } },
          { selector: "node:selected, node.hover", style: { label: "data(label)", "z-index": 10, "overlay-opacity": 0 } },
          {
            selector: "edge",
            style: { width: 2, "line-color": (e: { data: (k: string) => string }) => colour(e.data("kind")), "curve-style": "haystack", opacity: 0.9 },
          },
          { selector: "edge.dim, node.dim", style: { opacity: 0.15 } },
        ],
        layout: {
          name: nodes.length > 1 ? "fcose" : "grid",
          animate: !reduce,
          animationDuration: 700,
          randomize: true,
          nodeRepulsion: 6500,
          idealEdgeLength: 70,
          packComponents: true,
          padding: 24,
        } as unknown as cytoscape.LayoutOptions,
      });
      c.on("mouseover", "node", (e) => {
        const n = e.target;
        n.addClass("hover");
        c.elements().not(n.closedNeighborhood()).addClass("dim");
      });
      c.on("mouseout", "node", (e) => {
        e.target.removeClass("hover");
        c.elements().removeClass("dim");
      });
      if (onNodeClick) c.on("tap", "node", (e) => onNodeClick(e.target.data() as GNode));
      cy.current = c;
    })();
    return () => {
      dead = true;
      cy.current?.destroy();
      cy.current = null;
    };
  }, [nodes, edges, kinds, t, onNodeClick]);

  const fit = () => cy.current?.fit(undefined, 24);
  const zoom = (f: number) => {
    const c = cy.current;
    if (!c) return;
    c.zoom({ level: c.zoom() * f, renderedPosition: { x: c.width() / 2, y: c.height() / 2 } });
  };

  return (
    <div className={cn("relative", className)}>
      <div ref={el} role="img" aria-label={label} style={{ height }} className="w-full rounded-xl bg-surface-2/50" />
      <div className="absolute right-2 top-2 flex flex-col gap-1">
        <button aria-label="zoom in" onClick={() => zoom(1.25)} className={BTN}>
          <Plus className="h-3.5 w-3.5" />
        </button>
        <button aria-label="zoom out" onClick={() => zoom(0.8)} className={BTN}>
          <Minus className="h-3.5 w-3.5" />
        </button>
        <button aria-label="fit" onClick={() => fit()} className={BTN}>
          <Maximize2 className="h-3.5 w-3.5" />
        </button>
      </div>
      <ul className="mt-3 flex flex-wrap gap-x-5 gap-y-1.5 text-[12px] text-ink-2">
        {Object.entries(kinds).map(([k, v]) => (
          <li key={k} className="flex items-center gap-1.5">
            <span className="h-0.5 w-5 rounded" style={{ background: v.color === "muted" ? t.muted : t[v.color] }} /> {v.label}
          </li>
        ))}
        <li className="flex items-center gap-1.5">
          <span className="h-3 w-3 rounded-full" style={{ background: t.ink }} /> company
        </li>
        <li className="flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rotate-45" style={{ background: t.ink2 }} /> person / sole trader
        </li>
        <li className="flex items-center gap-1.5">
          <span className="h-3 w-3 rounded-full" style={{ boxShadow: `inset 0 0 0 2.5px ${t.crit}` }} /> AMCU decision
        </li>
      </ul>
    </div>
  );
}
