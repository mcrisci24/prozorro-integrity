"use client";

import { useReducedMotion } from "motion/react";
import { useEffect, useRef, useState } from "react";
import { usePrefs } from "@/lib/prefs";

/** A pinned, scroll-driven explainer of what the console looks for, in four steps.
 *  GSAP ScrollTrigger scrubs the step; with reduced motion (or no JS) the steps simply stack. */
export function ScrollStory() {
  const { t } = usePrefs();
  const reduce = useReducedMotion();
  const wrap = useRef<HTMLDivElement>(null);
  const [step, setStep] = useState(0);
  const [progress, setProgress] = useState(0);

  const steps = [
    {
      k: t("Крок 1", "Step 1"),
      h: t("Дві фірми подаються на один лот", "Two firms bid on the same lot"),
      p: t("Відкриті торги виглядають як конкуренція: є кілька пропозицій, є переможець.", "An open tender looks competitive: several bids, one winner."),
    },
    {
      k: t("Крок 2", "Step 2"),
      h: t("Але в них спільний телефон або власник", "But they share a phone or an owner"),
      p: t("Контакти з пропозицій і ЄДР показують, що «суперники» можуть бути однією стороною. Агентів із 6+ клієнтами не враховано.", "Contacts in the bids and the business register show the 'rivals' may be one party. Agents with 6+ clients are ignored."),
    },
    {
      k: t("Крок 3", "Step 3"),
      h: t("Дешевша пропозиція програє", "The cheaper bid loses"),
      p: t("Найдешевший новачок програє приблизно кожен третій раз; найдешевший знайомий: лише 5-7%.", "The cheapest newcomer loses about one time in three; the cheapest familiar firm only 5-7%."),
    },
    {
      k: t("Крок 4", "Step 4"),
      h: t("Пізніше обидві карає АМКУ", "Later, AMCU sanctions both"),
      p: t("Пари зі спільним телефоном на 3+ лотах: обидві покарані у 20,4% випадків проти 1,1%. Це перевірка, а не вирок.", "Pairs sharing a phone on 3+ lots: both sanctioned in 20.4% of cases vs 1.1%. A validation, not a verdict."),
    },
  ];

  useEffect(() => {
    if (reduce || !wrap.current) return;
    let ctx: { revert: () => void } | undefined;
    let dead = false;
    (async () => {
      const { gsap } = await import("gsap");
      const { ScrollTrigger } = await import("gsap/ScrollTrigger");
      if (dead || !wrap.current) return;
      gsap.registerPlugin(ScrollTrigger);
      ctx = gsap.context(() => {
        ScrollTrigger.create({
          trigger: wrap.current,
          start: "top top+=64",
          end: "+=1100",
          pin: true,
          scrub: 0.4,
          onUpdate: (s) => {
            setProgress(s.progress);
            setStep(Math.min(3, Math.floor(s.progress * 4)));
          },
        });
      }, wrap);
    })();
    return () => {
      dead = true;
      ctx?.revert();
    };
  }, [reduce]);

  if (reduce) {
    return (
      <div className="grid gap-4 md:grid-cols-2">
        {steps.map((s, i) => (
          <div key={i} className="rounded-2xl bg-surface p-5 hairline">
            <div className="text-[11px] font-semibold uppercase tracking-[0.12em] text-muted">{s.k}</div>
            <div className="mt-1 font-serif text-[20px] font-semibold text-ink">{s.h}</div>
            <p className="mt-1 text-[14px] text-ink-2">{s.p}</p>
          </div>
        ))}
      </div>
    );
  }

  const on = (i: number) => (step >= i ? 1 : 0);
  return (
    <div ref={wrap} className="relative">
      <div className="grid min-h-[calc(100dvh-128px)] items-center gap-8 rounded-3xl bg-surface p-6 hairline shadow-1 md:grid-cols-[1fr_1.1fr] md:p-10">
        <div>
          <div className="mb-6 h-1 w-full overflow-hidden rounded-full bg-surface-3">
            <div className="h-full rounded-full bg-accent" style={{ width: `${Math.round(progress * 100)}%` }} />
          </div>
          <ol className="space-y-6">
            {steps.map((s, i) => (
              <li key={i} className="transition-opacity duration-500" style={{ opacity: step === i ? 1 : 0.28 }}>
                <div className="text-[11px] font-semibold uppercase tracking-[0.12em] text-muted">{s.k}</div>
                <div className="mt-1 font-serif text-[22px] font-semibold leading-tight text-ink sm:text-[26px]">{s.h}</div>
                <p className="mt-1.5 max-w-md text-[14.5px] leading-relaxed text-ink-2">{s.p}</p>
              </li>
            ))}
          </ol>
        </div>
        <svg viewBox="0 0 420 320" className="h-auto w-full" role="img" aria-label={steps[step].h}>
          {/* the lot */}
          <rect x="150" y="18" width="120" height="44" rx="12" fill="var(--surface-2)" stroke="var(--line-strong)" />
          <text x="210" y="45" textAnchor="middle" fontSize="13" fill="var(--ink-2)" fontFamily="var(--font-inter)">
            {t("лот", "lot")} · 1 248 000 ₴
          </text>
          {/* firms */}
          {[
            { x: 90, label: "A", price: "1 248 000", win: true },
            { x: 330, label: "B", price: "1 190 000", win: false },
          ].map((f) => (
            <g key={f.label}>
              <line x1="210" y1="62" x2={f.x} y2="150" stroke="var(--line-strong)" strokeWidth="2" />
              <circle cx={f.x} cy="172" r="26" fill="var(--ink)" stroke={step >= 3 ? "var(--crit)" : "var(--surface)"} strokeWidth={step >= 3 ? 5 : 3} style={{ transition: "stroke .5s" }} />
              <text x={f.x} y="178" textAnchor="middle" fontSize="16" fontWeight="700" fill="var(--page)" fontFamily="var(--font-inter)">
                {f.label}
              </text>
              {/* bid bars */}
              <rect
                x={f.x - 40}
                y="214"
                height="12"
                rx="4"
                width={f.win ? 80 : 76}
                fill={f.win ? "var(--s1)" : step >= 2 ? "var(--s2)" : "var(--line-strong)"}
                style={{ transition: "fill .5s" }}
              />
              <text x={f.x} y="244" textAnchor="middle" fontSize="12" fill="var(--ink-2)" fontFamily="var(--font-jbm)">
                {f.price} ₴
              </text>
              <text x={f.x} y="262" textAnchor="middle" fontSize="11" fill={f.win ? "var(--s1)" : "var(--s2)"} opacity={on(2)} style={{ transition: "opacity .5s" }} fontFamily="var(--font-inter)">
                {f.win ? t("переміг", "won") : t("найдешевша, програла", "cheapest, lost")}
              </text>
            </g>
          ))}
          {/* the hidden tie */}
          <path d="M116 172 Q210 112 304 172" fill="none" stroke="var(--s2)" strokeWidth="3" strokeDasharray="300" strokeDashoffset={step >= 1 ? 0 : 300} style={{ transition: "stroke-dashoffset .9s ease" }} />
          <g opacity={on(1)} style={{ transition: "opacity .6s" }}>
            <rect x="160" y="118" width="100" height="24" rx="12" fill="var(--surface)" stroke="var(--s2)" />
            <text x="210" y="134" textAnchor="middle" fontSize="11.5" fill="var(--ink)" fontFamily="var(--font-inter)">
              ☎ {t("той самий номер", "same phone")}
            </text>
          </g>
          <g opacity={on(3)} style={{ transition: "opacity .6s" }}>
            <rect x="110" y="282" width="200" height="28" rx="14" fill="color-mix(in oklab, var(--crit) 14%, transparent)" />
            <text x="210" y="300" textAnchor="middle" fontSize="12" fontWeight="600" fill="var(--crit-ink)" fontFamily="var(--font-inter)">
              {t("АМКУ: обидві покарані · 20,4% проти 1,1%", "AMCU: both sanctioned · 20.4% vs 1.1%")}
            </text>
          </g>
        </svg>
      </div>
    </div>
  );
}
