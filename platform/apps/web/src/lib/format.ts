export type Loc = "uk" | "en";

const nf = (loc: Loc, o?: Intl.NumberFormatOptions) => new Intl.NumberFormat(loc === "uk" ? "uk-UA" : "en-GB", o);

export function num(v: number | null | undefined, loc: Loc, digits = 0): string {
  if (v === null || v === undefined || Number.isNaN(v)) return "–";
  return nf(loc, { maximumFractionDigits: digits, minimumFractionDigits: digits }).format(v);
}

export function pct(v: number | null | undefined, loc: Loc, digits = 0): string {
  if (v === null || v === undefined || Number.isNaN(v)) return "–";
  return nf(loc, { style: "percent", maximumFractionDigits: digits, minimumFractionDigits: digits }).format(v);
}

export function uah(v: number | null | undefined, loc: Loc): string {
  if (v === null || v === undefined || Number.isNaN(v)) return "–";
  return `${num(v, loc)} ₴`;
}

/** 1.2M ₴ / 1,2 млн ₴ */
export function uahShort(v: number | null | undefined, loc: Loc): string {
  if (v === null || v === undefined || Number.isNaN(v)) return "–";
  const a = Math.abs(v);
  if (a >= 1e9) return `${num(v / 1e9, loc, 1)} ${loc === "uk" ? "млрд" : "bn"} ₴`;
  if (a >= 1e6) return `${num(v / 1e6, loc, 1)} ${loc === "uk" ? "млн" : "M"} ₴`;
  if (a >= 1e3) return `${num(v / 1e3, loc, 0)} ${loc === "uk" ? "тис." : "k"} ₴`;
  return uah(v, loc);
}

export function ratio(v: number | null | undefined, loc: Loc, digits = 1): string {
  if (v === null || v === undefined || Number.isNaN(v)) return "–";
  return `${num(v, loc, digits)}x`;
}

export function date(v: string | null | undefined, loc: Loc): string {
  if (!v) return "–";
  const d = new Date(v.length === 10 ? `${v}T00:00:00Z` : v);
  if (Number.isNaN(d.getTime())) return v;
  return d.toLocaleDateString(loc === "uk" ? "uk-UA" : "en-GB", { year: "numeric", month: "short", day: "numeric", timeZone: "UTC" });
}

export const PROZORRO_API = "https://public-api.prozorro.gov.ua/api/2.5/tenders/";
