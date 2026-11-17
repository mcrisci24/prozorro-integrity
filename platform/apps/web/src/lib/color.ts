/** Colour helpers shared by the map and charts; the same diverging rule as the console. */
export function hexToRgb(h: string): [number, number, number] {
  const s = h.replace("#", "");
  const n = s.length === 3 ? s.split("").map((c) => c + c).join("") : s;
  return [parseInt(n.slice(0, 2), 16), parseInt(n.slice(2, 4), 16), parseInt(n.slice(4, 6), 16)];
}

export function lerp(c1: string, c2: string, x: number): [number, number, number] {
  const a = hexToRgb(c1);
  const b = hexToRgb(c2);
  return [0, 1, 2].map((i) => Math.round(a[i] + (b[i] - a[i]) * x)) as [number, number, number];
}

/** Over-representation ratio -> blue (under) / grey (normal) / red (over); log2 scale, saturating at 4x. */
export function diverging(r: number, lo: string, mid: string, hi: string): [number, number, number] {
  const x = Math.max(-1, Math.min(1, Math.log2(Math.max(r, 1e-6)) / 2));
  return x >= 0 ? lerp(mid, hi, x) : lerp(mid, lo, -x);
}

export const rgb = (c: [number, number, number], a = 1) => `rgba(${c[0]},${c[1]},${c[2]},${a})`;
