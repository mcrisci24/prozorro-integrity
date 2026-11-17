"use client";

import { cva, type VariantProps } from "class-variance-authority";
import { AlertTriangle, CheckCircle2, CircleDashed, Eye, Info, Loader2 } from "lucide-react";
import Link from "next/link";
import { forwardRef, type ButtonHTMLAttributes, type InputHTMLAttributes, type ReactNode, type SelectHTMLAttributes } from "react";
import { cn } from "@/lib/cn";

/* ------------------------------------------------------------------ Button */
const button = cva(
  "inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-lg text-sm font-medium transition-[background,box-shadow,color,transform] duration-150 disabled:pointer-events-none disabled:opacity-50 active:translate-y-px",
  {
    variants: {
      variant: {
        primary: "bg-accent text-accent-ink hover:brightness-110 shadow-1",
        secondary: "bg-surface text-ink hairline hover:bg-surface-2",
        ghost: "text-ink-2 hover:bg-surface-2 hover:text-ink",
        danger: "bg-crit text-white hover:brightness-110",
      },
      size: { sm: "h-8 px-3", md: "h-9 px-3.5", lg: "h-11 px-5 text-[15px]", icon: "h-9 w-9" },
    },
    defaultVariants: { variant: "secondary", size: "md" },
  },
);

export const Button = forwardRef<
  HTMLButtonElement,
  ButtonHTMLAttributes<HTMLButtonElement> & VariantProps<typeof button> & { loading?: boolean }
>(({ className, variant, size, loading, children, ...p }, ref) => (
  <button ref={ref} className={cn(button({ variant, size }), className)} {...p}>
    {loading && <Loader2 className="h-4 w-4 animate-spin" aria-hidden />}
    {children}
  </button>
));
Button.displayName = "Button";

export function ButtonLink({
  href,
  className,
  variant,
  size,
  children,
  external,
}: { href: string; children: ReactNode; className?: string; external?: boolean } & VariantProps<typeof button>) {
  if (external)
    return (
      <a href={href} target="_blank" rel="noreferrer noopener" className={cn(button({ variant, size }), className)}>
        {children}
      </a>
    );
  return (
    <Link href={href} className={cn(button({ variant, size }), className)}>
      {children}
    </Link>
  );
}

/* ------------------------------------------------------------------ Panel (card) */
export function Panel({
  title,
  subtitle,
  actions,
  children,
  className,
  bodyClassName,
  id,
}: {
  title?: ReactNode;
  subtitle?: ReactNode;
  actions?: ReactNode;
  children: ReactNode;
  className?: string;
  bodyClassName?: string;
  id?: string;
}) {
  return (
    <section id={id} className={cn("rounded-2xl bg-surface hairline shadow-1", className)}>
      {(title || actions) && (
        <header className="flex flex-wrap items-start justify-between gap-3 px-5 pt-4">
          <div className="min-w-0">
            {title && <h3 className="text-[15px] font-semibold tracking-[-0.01em] text-ink">{title}</h3>}
            {subtitle && <p className="mt-0.5 text-[13px] leading-snug text-muted">{subtitle}</p>}
          </div>
          {actions && <div className="flex shrink-0 flex-wrap items-center gap-2">{actions}</div>}
        </header>
      )}
      <div className={cn("p-5", title || actions ? "pt-3" : "", bodyClassName)}>{children}</div>
    </section>
  );
}

/* ------------------------------------------------------------------ Provenance: where a number comes from */
export type Source = "live" | "research" | "reported";
export function SourceTag({ source, title }: { source: Source; title?: string }) {
  const label = { live: "live", research: "research", reported: "reported" }[source];
  const tip =
    title ??
    {
      live: "Computed now from the live warehouse tables.",
      research: "From the validated research outputs (data/gold, write-ups C1-C19).",
      reported: "As reported by a co-author; not reproduced by this platform.",
    }[source];
  return (
    <span
      title={tip}
      className={cn(
        "inline-flex items-center gap-1 rounded-full px-1.5 py-px text-[10px] font-medium uppercase tracking-[0.08em]",
        source === "live" && "bg-[color-mix(in_oklab,var(--good)_14%,transparent)] text-good-ink",
        source === "research" && "bg-surface-3 text-ink-2",
        source === "reported" && "bg-[color-mix(in_oklab,var(--warn)_18%,transparent)] text-warn-ink",
      )}
    >
      {source === "live" && <span className="live-dot h-1.5 w-1.5 rounded-full bg-good" aria-hidden />}
      {label}
    </span>
  );
}

/* ------------------------------------------------------------------ KPI tile */
export function Kpi({
  value,
  label,
  sub,
  source,
  compare,
  className,
}: {
  value: ReactNode;
  label: ReactNode;
  sub?: ReactNode;
  source?: Source;
  compare?: ReactNode;
  className?: string;
}) {
  return (
    <div
      className={cn(
        "group relative flex h-full flex-col rounded-2xl bg-surface p-4 hairline shadow-1 transition-[transform,box-shadow] duration-200 hover:-translate-y-0.5 hover:shadow-2",
        className,
      )}
    >
      <div className="flex items-start justify-between gap-2">
        <div className="num text-[28px] font-semibold leading-none tracking-[-0.03em] text-ink sm:text-[32px]">
          {value}
          {compare && <span className="ml-1.5 text-[15px] font-medium tracking-normal text-muted">{compare}</span>}
        </div>
        {source && <SourceTag source={source} />}
      </div>
      <div className="mt-2 text-[13.5px] leading-snug text-ink-2">{label}</div>
      {sub && <div className="mt-auto pt-2 text-[12px] leading-snug text-muted">{sub}</div>}
    </div>
  );
}

/* ------------------------------------------------------------------ Why: the method sentence under a figure */
export function Why({ children, className }: { children: ReactNode; className?: string }) {
  return <p className={cn("why rounded-r-lg px-3.5 py-2.5 text-[13.5px] leading-relaxed", className)}>{children}</p>;
}

/* ------------------------------------------------------------------ status badge (always icon + word) */
export type State = "raised" | "watch" | "clear" | "none";
export const STATE_STYLE: Record<State, { bar: string; ink: string; Icon: typeof AlertTriangle }> = {
  raised: { bar: "var(--crit)", ink: "text-crit-ink", Icon: AlertTriangle },
  watch: { bar: "var(--warn)", ink: "text-warn-ink", Icon: Eye },
  clear: { bar: "var(--good)", ink: "text-good-ink", Icon: CheckCircle2 },
  none: { bar: "var(--line-strong)", ink: "text-muted", Icon: CircleDashed },
};

export function Badge({ children, tone = "neutral", className }: { children: ReactNode; tone?: "neutral" | "crit" | "warn" | "good" | "info"; className?: string }) {
  return (
    <span
      className={cn(
        "inline-flex max-w-full items-center gap-1 truncate rounded-full px-2.5 py-0.5 text-[12px] font-medium",
        tone === "neutral" && "bg-surface-2 text-ink-2 hairline",
        tone === "crit" && "bg-[color-mix(in_oklab,var(--crit)_12%,transparent)] text-crit-ink",
        tone === "warn" && "bg-[color-mix(in_oklab,var(--warn)_16%,transparent)] text-warn-ink",
        tone === "good" && "bg-[color-mix(in_oklab,var(--good)_12%,transparent)] text-good-ink",
        tone === "info" && "bg-[color-mix(in_oklab,var(--s1)_12%,transparent)] text-s1",
        className,
      )}
    >
      {children}
    </span>
  );
}

/* ------------------------------------------------------------------ form controls */
export const Input = forwardRef<HTMLInputElement, InputHTMLAttributes<HTMLInputElement>>(({ className, ...p }, ref) => (
  <input
    ref={ref}
    className={cn(
      "h-9 w-full rounded-lg bg-surface px-3 text-sm text-ink hairline placeholder:text-muted focus-visible:outline-2",
      className,
    )}
    {...p}
  />
));
Input.displayName = "Input";

export function Field({ label, children, hint, className }: { label: ReactNode; children: ReactNode; hint?: ReactNode; className?: string }) {
  return (
    <label className={cn("flex min-w-0 flex-col gap-1.5", className)}>
      <span className="text-[12px] font-medium uppercase tracking-[0.06em] text-muted">{label}</span>
      {children}
      {hint && <span className="text-[12px] text-muted">{hint}</span>}
    </label>
  );
}

export function Select({ className, ...p }: SelectHTMLAttributes<HTMLSelectElement>) {
  return (
    <select
      className={cn("h-9 w-full rounded-lg bg-surface px-2.5 text-sm text-ink hairline focus-visible:outline-2", className)}
      {...p}
    />
  );
}

/** Segmented control for a handful of discrete options (windows, levels, versions). */
export function Segmented<T extends string | number>({
  value,
  options,
  onChange,
  label,
  className,
}: {
  value: T;
  options: { value: T; label: ReactNode }[];
  onChange: (v: T) => void;
  label: string;
  className?: string;
}) {
  return (
    <div role="radiogroup" aria-label={label} className={cn("inline-flex flex-wrap rounded-lg bg-surface-2 p-0.5 hairline", className)}>
      {options.map((o) => {
        const on = o.value === value;
        return (
          <button
            key={String(o.value)}
            role="radio"
            aria-checked={on}
            onClick={() => onChange(o.value)}
            className={cn(
              "h-8 rounded-md px-3 text-[13px] font-medium transition-colors",
              on ? "bg-surface text-ink shadow-1 hairline" : "text-ink-2 hover:text-ink",
            )}
          >
            {o.label}
          </button>
        );
      })}
    </div>
  );
}

export function Switch({ checked, onChange, label }: { checked: boolean; onChange: (v: boolean) => void; label: ReactNode }) {
  return (
    <button
      role="switch"
      aria-checked={checked}
      onClick={() => onChange(!checked)}
      className="inline-flex items-center gap-2 text-[13px] text-ink-2 hover:text-ink"
    >
      <span className={cn("relative h-5 w-9 rounded-full transition-colors", checked ? "bg-accent" : "bg-surface-3 hairline")}>
        <span
          className={cn(
            "absolute top-0.5 h-4 w-4 rounded-full bg-white shadow transition-[left] duration-200",
            checked ? "left-[18px]" : "left-0.5",
          )}
        />
      </span>
      {label}
    </button>
  );
}

export function Range({
  value,
  min,
  max,
  step = 1,
  onChange,
  label,
  format,
}: {
  value: number;
  min: number;
  max: number;
  step?: number;
  onChange: (v: number) => void;
  label: string;
  format?: (v: number) => string;
}) {
  return (
    <div className="flex items-center gap-3">
      <input
        type="range"
        aria-label={label}
        min={min}
        max={max}
        step={step}
        value={value}
        onChange={(e) => onChange(Number(e.target.value))}
        className="h-1.5 w-full cursor-pointer accent-[var(--accent)]"
      />
      <span className="num min-w-14 text-right text-sm font-medium text-ink">{format ? format(value) : value}</span>
    </div>
  );
}

/* ------------------------------------------------------------------ loading, empty, error */
export function Skeleton({ className }: { className?: string }) {
  return <div className={cn("skeleton rounded-xl", className)} aria-hidden />;
}

export function Loading({ label, className }: { label: string; className?: string }) {
  return (
    <div role="status" className={cn("flex min-h-40 flex-col items-center justify-center gap-3 text-sm text-muted", className)}>
      <span className="relative flex h-8 w-8 items-center justify-center">
        <span className="absolute inset-0 animate-ping rounded-full bg-[color-mix(in_oklab,var(--s1)_25%,transparent)]" />
        <Loader2 className="h-5 w-5 animate-spin text-s1" aria-hidden />
      </span>
      {label}
    </div>
  );
}

export function ErrorState({ error, className }: { error: { status?: number; detail?: string; message?: string; remedy?: string } | null; className?: string }) {
  if (!error) return null;
  return (
    <div role="alert" data-app-error className={cn("flex items-start gap-3 rounded-xl bg-[color-mix(in_oklab,var(--crit)_8%,transparent)] p-4 text-sm", className)}>
      <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-crit-ink" aria-hidden />
      <div className="min-w-0">
        <div className="font-medium text-ink">
          {error.status ? `${error.status} · ` : ""}
          {error.detail ?? error.message}
        </div>
        {error.remedy && <div className="mt-1 text-ink-2">{error.remedy}</div>}
      </div>
    </div>
  );
}

export function Empty({ children, icon = "info" }: { children: ReactNode; icon?: "info" | "ok" }) {
  const I = icon === "ok" ? CheckCircle2 : Info;
  return (
    <div className="flex items-center gap-2.5 rounded-xl bg-surface-2 px-4 py-3 text-sm text-ink-2">
      <I className={cn("h-4 w-4 shrink-0", icon === "ok" ? "text-good-ink" : "text-muted")} aria-hidden />
      {children}
    </div>
  );
}

/* ------------------------------------------------------------------ page header */
export function PageHeader({
  eyebrow,
  title,
  lede,
  actions,
}: {
  eyebrow?: ReactNode;
  title: ReactNode;
  lede?: ReactNode;
  actions?: ReactNode;
}) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
      <div className="min-w-0 max-w-3xl">
        {eyebrow && <div className="mb-2 text-[12px] font-medium uppercase tracking-[0.14em] text-muted">{eyebrow}</div>}
        <h1 className="font-serif text-[30px] font-semibold leading-[1.1] tracking-[-0.015em] text-ink sm:text-[38px]">{title}</h1>
        {lede && <p className="mt-3 text-[15px] leading-relaxed text-ink-2">{lede}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  );
}

export function Toolbar({ children, className }: { children: ReactNode; className?: string }) {
  return <div className={cn("mb-5 flex flex-wrap items-end gap-3 rounded-2xl bg-surface p-3 hairline", className)}>{children}</div>;
}
