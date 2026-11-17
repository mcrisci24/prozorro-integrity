"use client";

import { ChevronsLeft, ChevronsRight, LogOut, Menu, Moon, Search, Sun, X } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";
import { api, useApi, useMe } from "@/lib/api";
import { cn } from "@/lib/cn";
import { date } from "@/lib/format";
import { usePrefs } from "@/lib/prefs";
import { CommandPalette } from "./command-palette";
import { NAV } from "./nav";

function Mark({ className }: { className?: string }) {
  // a lens over ledger lines
  return (
    <svg viewBox="0 0 32 32" className={className} aria-hidden>
      <rect x="1" y="1" width="30" height="30" rx="9" fill="var(--ink)" />
      <path d="M8 11h10M8 16h7M8 21h9" stroke="var(--page)" strokeWidth="2" strokeLinecap="round" opacity=".55" />
      <circle cx="19.5" cy="15.5" r="5.5" fill="none" stroke="var(--page)" strokeWidth="2.2" />
      <path d="M23.5 19.5l3.5 3.5" stroke="var(--page)" strokeWidth="2.4" strokeLinecap="round" />
    </svg>
  );
}

function SideNav({ collapsed, onNavigate }: { collapsed: boolean; onNavigate?: () => void }) {
  const path = usePathname();
  const { locale } = usePrefs();
  return (
    <nav aria-label="Sections" className="flex flex-col gap-5 px-3 pb-6">
      {NAV.map((g) => (
        <div key={g.en}>
          {!collapsed && (
            <div className="mb-1.5 px-2 text-[10.5px] font-semibold uppercase tracking-[0.14em] text-muted">{locale === "uk" ? g.uk : g.en}</div>
          )}
          <ul className="flex flex-col gap-0.5">
            {g.items.map((i) => {
              const on = i.href === "/" ? path === "/" : path.startsWith(i.href);
              const label = locale === "uk" ? i.uk : i.en;
              return (
                <li key={i.href}>
                  <Link
                    href={i.href}
                    onClick={onNavigate}
                    aria-current={on ? "page" : undefined}
                    title={collapsed ? label : undefined}
                    className={cn(
                      "group relative flex h-9 items-center gap-2.5 rounded-lg px-2 text-[13.5px] transition-colors",
                      on ? "bg-surface text-ink shadow-1 hairline" : "text-ink-2 hover:bg-surface-2 hover:text-ink",
                      collapsed && "justify-center px-0",
                    )}
                  >
                    {on && <motion.span layoutId="nav-on" className="absolute left-0 top-2 bottom-2 w-[3px] rounded-full bg-accent" />}
                    <i.icon className={cn("h-4 w-4 shrink-0", i.flagship && !on && "text-s1")} aria-hidden />
                    {!collapsed && <span className="truncate">{label}</span>}
                    {!collapsed && i.n !== undefined && (
                      <span className="ml-auto font-mono text-[10.5px] text-muted opacity-0 transition-opacity group-hover:opacity-100">{i.n}</span>
                    )}
                  </Link>
                </li>
              );
            })}
          </ul>
        </div>
      ))}
    </nav>
  );
}

export function AppShell({ children }: { children: ReactNode }) {
  const { t, locale, setLocale, dataEn, setDataEn, theme, setTheme } = usePrefs();
  const me = useMe();
  const meta = useApi<{ anchor: string; fresh: string; personal_data: boolean }>(me.data ? "/meta" : null);
  const [collapsed, setCollapsed] = useState(false);
  const [mobile, setMobile] = useState(false);
  const [palette, setPalette] = useState(false);
  const router = useRouter();

  useEffect(() => {
    const k = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setPalette((p) => !p);
      } else if (e.key === "/" && !(e.target instanceof HTMLInputElement || e.target instanceof HTMLTextAreaElement)) {
        e.preventDefault();
        setPalette(true);
      }
    };
    window.addEventListener("keydown", k);
    return () => window.removeEventListener("keydown", k);
  }, []);

  useEffect(() => {
    try {
      setCollapsed(localStorage.getItem("pip-nav") === "1");
    } catch {
      /* ignore */
    }
  }, []);
  const toggle = () => {
    setCollapsed((c) => {
      try {
        localStorage.setItem("pip-nav", c ? "0" : "1");
      } catch {
        /* ignore */
      }
      return !c;
    });
  };

  const logout = async () => {
    await api("/auth/logout", { method: "POST" });
    router.push("/login");
  };

  return (
    <div className="flex min-h-dvh">
      <a href="#main" className="sr-only focus:not-sr-only focus:fixed focus:left-3 focus:top-3 focus:z-50 focus:rounded-lg focus:bg-surface focus:px-3 focus:py-2">
        {t("До змісту", "Skip to content")}
      </a>
      {/* desktop sidebar */}
      <aside
        className={cn(
          "sticky top-0 hidden h-dvh shrink-0 flex-col border-r border-line bg-page transition-[width] duration-300 lg:flex",
          collapsed ? "w-[68px]" : "w-[248px]",
        )}
      >
        <div className={cn("flex h-16 items-center gap-2.5 px-4", collapsed && "justify-center px-0")}>
          <Mark className="h-8 w-8 shrink-0" />
          {!collapsed && (
            <div className="min-w-0 leading-tight">
              <div className="truncate text-[14px] font-semibold tracking-[-0.01em] text-ink">Integrity Console</div>
              <div className="truncate text-[11px] text-muted">{t("Публічні закупівлі України", "Ukrainian public procurement")}</div>
            </div>
          )}
        </div>
        <div className="flex-1 overflow-y-auto pt-2">
          <SideNav collapsed={collapsed} />
        </div>
        <button
          onClick={toggle}
          className="m-3 flex h-8 items-center justify-center gap-2 rounded-lg text-[12px] text-muted hover:bg-surface-2 hover:text-ink"
          aria-label={collapsed ? t("Розгорнути меню", "Expand menu") : t("Згорнути меню", "Collapse menu")}
        >
          {collapsed ? <ChevronsRight className="h-4 w-4" /> : <><ChevronsLeft className="h-4 w-4" /> {t("Згорнути", "Collapse")}</>}
        </button>
      </aside>

      {/* mobile drawer */}
      <AnimatePresence>
        {mobile && (
          <>
            <motion.div className="fixed inset-0 z-40 bg-black/40 lg:hidden" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} onClick={() => setMobile(false)} />
            <motion.aside
              className="fixed inset-y-0 left-0 z-50 w-[280px] overflow-y-auto bg-page shadow-2 lg:hidden"
              initial={{ x: -300 }}
              animate={{ x: 0 }}
              exit={{ x: -300 }}
              transition={{ type: "spring", damping: 30, stiffness: 300 }}
            >
              <div className="flex h-16 items-center justify-between px-4">
                <div className="flex items-center gap-2.5">
                  <Mark className="h-8 w-8" />
                  <span className="text-[14px] font-semibold text-ink">Integrity Console</span>
                </div>
                <button onClick={() => setMobile(false)} aria-label={t("Закрити меню", "Close menu")} className="rounded-md p-2 hover:bg-surface-2">
                  <X className="h-4 w-4" />
                </button>
              </div>
              <SideNav collapsed={false} onNavigate={() => setMobile(false)} />
            </motion.aside>
          </>
        )}
      </AnimatePresence>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-16 items-center gap-2 border-b border-line bg-[color-mix(in_oklab,var(--page)_86%,transparent)] px-4 backdrop-blur-md sm:gap-3 sm:px-6">
          <button className="rounded-md p-2 hover:bg-surface-2 lg:hidden" onClick={() => setMobile(true)} aria-label={t("Меню", "Menu")}>
            <Menu className="h-5 w-5" />
          </button>
          <button
            onClick={() => setPalette(true)}
            className="flex h-9 min-w-0 flex-1 items-center gap-2.5 rounded-xl bg-surface px-3 text-left text-[13.5px] text-muted hairline transition-shadow hover:shadow-1 sm:max-w-md"
            aria-label={t("Пошук", "Search")}
          >
            <Search className="h-4 w-4 shrink-0" aria-hidden />
            <span className="truncate">{t("Тендер, компанія, замовник або особа…", "Tender, company, buyer or person…")}</span>
            <kbd className="ml-auto hidden rounded-md bg-surface-2 px-1.5 py-0.5 font-mono text-[10.5px] text-muted hairline sm:block">Ctrl K</kbd>
          </button>
          <div className="ml-auto flex items-center gap-1 sm:gap-2">
            {meta.data && (
              <span className="hidden items-center gap-2 rounded-full px-2.5 py-1 text-[11.5px] text-ink-2 xl:inline-flex" title={t("Оновлення каналу Prozorro", "Prozorro feed refresh")}>
                <span className="live-dot h-2 w-2 rounded-full bg-good" aria-hidden />
                {t("Дані до", "Data to")} {date(meta.data.anchor, locale)}
              </span>
            )}
            <div role="group" aria-label={t("Мова", "Language")} className="flex rounded-lg bg-surface-2 p-0.5 hairline">
              {(["uk", "en"] as const).map((l) => (
                <button
                  key={l}
                  onClick={() => setLocale(l)}
                  aria-pressed={locale === l}
                  className={cn("h-7 rounded-md px-2 text-[12px] font-semibold", locale === l ? "bg-surface text-ink shadow-1" : "text-muted hover:text-ink")}
                >
                  {l === "uk" ? "УКР" : "ENG"}
                </button>
              ))}
            </div>
            {locale === "en" && (
              <button
                onClick={() => setDataEn(!dataEn)}
                aria-pressed={dataEn}
                title="People's names in Latin letters (official transliteration); organisations from the translation cache."
                className={cn("hidden h-8 rounded-lg px-2.5 text-[12px] font-medium sm:block", dataEn ? "bg-[color-mix(in_oklab,var(--s1)_14%,transparent)] text-s1" : "text-muted hover:bg-surface-2")}
              >
                {dataEn ? "Data in English" : "Data in Ukrainian"}
              </button>
            )}
            <button
              onClick={() => setTheme(theme === "dark" ? "light" : "dark")}
              className="grid h-8 w-8 place-items-center rounded-lg text-ink-2 hover:bg-surface-2 hover:text-ink"
              aria-label={theme === "dark" ? t("Світла тема", "Light theme") : t("Темна тема", "Dark theme")}
            >
              {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>
            {me.data && (
              <div className="flex items-center gap-2 pl-1">
                <div className="hidden text-right leading-tight md:block">
                  <div className="max-w-40 truncate text-[12.5px] font-medium text-ink">{me.data.name || me.data.email}</div>
                  <div className="text-[11px] text-muted">
                    {me.data.org?.name} · {me.data.plan?.name}
                  </div>
                </div>
                <button onClick={logout} aria-label={t("Вийти", "Sign out")} className="grid h-8 w-8 place-items-center rounded-lg text-ink-2 hover:bg-surface-2 hover:text-ink">
                  <LogOut className="h-4 w-4" />
                </button>
              </div>
            )}
          </div>
        </header>

        <main id="main" className="mx-auto w-full max-w-[1440px] flex-1 px-4 py-6 sm:px-6 lg:px-8 lg:py-8">
          {children}
        </main>

        <footer className="mx-auto w-full max-w-[1440px] px-4 pb-8 pt-2 text-[11.5px] leading-relaxed text-muted sm:px-6 lg:px-8">
          <div className="border-t border-line pt-4">
            {t(
              "Кожен сигнал це привід придивитися, а не доказ вини і не ймовірність корупції. Незалежний інструмент; не пов'язаний із Prozorro, АМКУ, ДАСУ чи НАЗК. Публічні дані Prozorro, ЄДР, АМКУ, ДАСУ, НАЗК і судового реєстру залишаються під власними умовами. © 2026 Mark Crisci. Конфіденційно.",
              "Every flag is a reason to look closer, not proof of guilt and not a probability of corruption. Independent tool; not affiliated with Prozorro, AMCU, DASU or NAZK. Public data from Prozorro, the EDR, AMCU, DASU, NAZK and the court register remains under its own terms. © 2026 Mark Crisci. Confidential.",
            )}
          </div>
        </footer>
      </div>
      <CommandPalette open={palette} onOpenChange={setPalette} />
    </div>
  );
}
