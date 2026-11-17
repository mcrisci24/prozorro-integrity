"use client";

import { createContext, useCallback, useContext, useMemo, useSyncExternalStore, type ReactNode } from "react";

/** Viewer preferences that live in the browser: interface language, English data values, theme.
 *  Read through useSyncExternalStore so the server render (Ukrainian, dark) hydrates cleanly. */
type Locale = "uk" | "en";
type Theme = "light" | "dark";

const listeners = new Set<() => void>();
function emit() {
  listeners.forEach((l) => l());
}
function subscribe(l: () => void) {
  listeners.add(l);
  const onStorage = () => l();
  window.addEventListener("storage", onStorage);
  return () => {
    listeners.delete(l);
    window.removeEventListener("storage", onStorage);
  };
}
function read(key: string): string | null {
  try {
    return localStorage.getItem(key);
  } catch {
    return null;
  }
}
function write(key: string, v: string) {
  try {
    localStorage.setItem(key, v);
  } catch {
    /* private mode: keep it for this page only */
  }
  emit();
}

const SSR = "__ssr__";
const NONE = "__none__";

/** Server render and hydration see `server`; after hydration the stored value (or `fallback`) takes over. */
function useStored<T extends string>(key: string, fallback: T, server: T, valid: readonly T[]): T {
  const v = useSyncExternalStore(
    subscribe,
    () => read(key) ?? NONE,
    () => SSR,
  );
  if (v === SSR) return server;
  if (v === NONE) return fallback;
  return (valid as readonly string[]).includes(v) ? (v as T) : fallback;
}

/** A small persisted UI preference outside the main context (e.g. the collapsed sidebar). */
export function usePref(key: string, fallback: string): [string, (v: string) => void] {
  const v = useStored<string>(key, fallback, fallback, ["0", "1"]);
  return [v, (x: string) => write(key, x)];
}

function systemTheme(): "light" | "dark" {
  if (typeof window === "undefined") return "dark";
  const t = document.documentElement.dataset.theme;
  if (t === "light" || t === "dark") return t;
  return window.matchMedia?.("(prefers-color-scheme: dark)").matches ? "dark" : "light";
}

type Prefs = {
  locale: Locale;
  setLocale: (l: Locale) => void;
  dataEn: boolean;
  setDataEn: (v: boolean) => void;
  /** true when data values (names, regions) should come back in English */
  en: boolean;
  theme: Theme;
  setTheme: (t: Theme) => void;
  t: (uk: string, en: string) => string;
};

const Ctx = createContext<Prefs | null>(null);

export function PrefsProvider({ children }: { children: ReactNode }) {
  const locale = useStored<Locale>("pip-locale", "uk", "uk", ["uk", "en"] as const);
  const dataEnRaw = useStored<"1" | "0">("pip-data-en", "1", "1", ["1", "0"] as const);
  const theme = useStored<Theme>("pip-theme", systemTheme(), "dark", ["light", "dark"] as const);

  const setLocale = useCallback((l: Locale) => {
    document.documentElement.lang = l;
    write("pip-locale", l);
  }, []);
  const setDataEn = useCallback((v: boolean) => write("pip-data-en", v ? "1" : "0"), []);
  const setTheme = useCallback((t: Theme) => {
    document.documentElement.dataset.theme = t;
    write("pip-theme", t);
  }, []);

  const value = useMemo<Prefs>(() => {
    const dataEn = dataEnRaw === "1";
    return {
      locale,
      setLocale,
      dataEn,
      setDataEn,
      en: locale === "en" && dataEn,
      theme,
      setTheme,
      t: (uk: string, en: string) => (locale === "uk" ? uk : en),
    };
  }, [locale, dataEnRaw, theme, setLocale, setDataEn, setTheme]);
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function usePrefs(): Prefs {
  const v = useContext(Ctx);
  if (!v) throw new Error("usePrefs outside PrefsProvider");
  return v;
}

export function useT() {
  return usePrefs().t;
}
