"use client";

import { STATE_STYLE } from "@/components/ui/primitives";
import { cn } from "@/lib/cn";
import { usePrefs } from "@/lib/prefs";
import { checkText, type Check } from "@/lib/xray";

/** One check: coloured top rule, state word with icon (never colour alone), detail, and the evidence line. */
export function CheckTile({ c, className }: { c: Check; className?: string }) {
  const { locale } = usePrefs();
  const s = STATE_STYLE[c.state];
  const txt = checkText(c, locale);
  return (
    <article
      data-state={c.state}
      className={cn("relative flex h-full flex-col overflow-hidden rounded-2xl bg-surface p-4 pt-5 hairline shadow-1 transition-transform duration-200 hover:-translate-y-0.5", className)}
    >
      <span className="absolute inset-x-0 top-0 h-[3px]" style={{ background: s.bar }} aria-hidden />
      <h4 className="text-[11.5px] font-semibold uppercase tracking-[0.08em] text-ink-2">{txt.title}</h4>
      <div className={cn("mt-1.5 flex items-center gap-1.5 text-[17px] font-semibold", s.ink)}>
        <s.Icon className="h-4 w-4" aria-hidden />
        {txt.word}
      </div>
      <p className="mt-1 min-h-[2.6em] text-[13.5px] leading-snug text-ink">{txt.detail}</p>
      <p className="mt-auto border-t border-dashed border-line pt-2 text-[11.5px] leading-snug text-muted">{txt.evidence}</p>
    </article>
  );
}
