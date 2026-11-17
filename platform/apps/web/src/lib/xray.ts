import copy from "@/contracts/xray_checks.json";
import { num, type Loc } from "./format";

export type Check = {
  key: keyof typeof copy.checks;
  state: "raised" | "watch" | "clear" | "none";
  n?: number;
  of?: number;
  amount?: number;
  officers?: string[];
  date?: string;
  status?: string;
  codes?: string;
};

export type Bid = {
  lot_id: string;
  lot_index: number;
  edrpou: string;
  name: string;
  short: string;
  amount: number | null;
  award_amount: number | null;
  n_bidders: number | null;
  winner: string | null;
  won: boolean;
  lowest: boolean;
  tags: string[];
  review_ties: number | null;
};

export type XRay = {
  tender: { tid: string; date: string; method: string; buyer_id: string; buyer_name: string; buyer_region: string; cpv: string; n_lots: number; n_bidders: number; prozorro_url: string };
  checks: Check[];
  n_raised: number;
  n_checks: number;
  single_bid_lots: number;
  lots: { lot_id: string; winner: string; winning: number; cheapest: number; lost: boolean; gap: number }[];
  bids: Bid[];
  links: { a: string; b: string; kind: string; via: string }[];
  graph: { nodes: { id: string; label: string; person: boolean; amcu: boolean; kind: string }[]; edges: { a: string; b: string; kind: string }[] };
  amcu: { edrpou: string; n: number; last: string }[];
  successors: { bidder: string; sanctioned_parent: string }[];
  favoured_buyer: { edrpou: string; wins: number; expected: number }[];
  favoured_officer: { officer_name: string; edrpou: string; wins: number; expected: number; ratio: number; q: number }[];
  monitoring: { status: string; d: string; codes: string }[];
  buyer_side: null | { total: number; hhi: number; top1: number; direct: number; national_hhi: number; national_top1: number; suppliers: number; winner_rank: number | null; winner_share: number | null };
  personal_data: boolean;
};

/** (title, state word, detail, evidence) in the console's words; mirrors app/services/report.py check_text. */
export function checkText(c: Check, loc: Loc) {
  const k = copy.checks[c.key] as Record<string, Record<Loc, string>>;
  let det = "detail";
  if (c.state === "none" && k.detail_none) det = "detail_none";
  else if ((c.state === "clear" || (c.key === "officer_favoured" && !c.n)) && k.detail_clear) det = "detail_clear";
  const officers = (c.officers ?? []).join(", ") || (k.no_officer ? k.no_officer[loc] : "");
  const detail = k[det][loc]
    .replace("{n}", String(c.n ?? ""))
    .replace("{of}", String(c.of ?? ""))
    .replace("{amount}", num(c.amount ?? 0, loc))
    .replace("{date}", c.date ?? "")
    .replace("{status}", c.status ?? "")
    .replace("{codes}", c.codes ? ` · ${c.codes}` : "")
    .replace("{officers}", officers);
  const ev = (c.state === "none" && k.evidence_none ? k.evidence_none : k.evidence)[loc];
  return { title: k.title[loc], word: copy.states[c.state][loc], detail, evidence: ev };
}

export function summaryText(n: number, of: number, single: number, loc: Loc): string {
  const s = copy.summary[loc].replace("{n}", String(n)).replace("{of}", String(of));
  return single ? `${s} ${copy.single_bid[loc].replace("{n}", String(single))}` : s;
}

export const TAG = {
  winner: { uk: "переможець", en: "winner" },
  cheapest: { uk: "найдешевша", en: "cheapest" },
  amcu: { uk: "АМКУ", en: "AMCU" },
  successor: { uk: "наступник", en: "successor" },
  sole_trader: { uk: "ФОП", en: "sole trader" },
} as const;
