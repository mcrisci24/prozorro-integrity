"use client";

import { motion } from "motion/react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";
import { Button, Field, Input } from "@/components/ui/primitives";
import { api, ApiError } from "@/lib/api";
import { usePrefs } from "@/lib/prefs";

export function AuthForm({ mode }: { mode: "login" | "signup" }) {
  const { t, locale, setLocale } = usePrefs();
  const router = useRouter();
  const sp = useSearchParams();
  const next = sp.get("next") || "/";
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [name, setName] = useState("");
  const [org, setOrg] = useState("");
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErr(null);
    setBusy(true);
    try {
      await api(`/auth/${mode}`, { method: "POST", json: mode === "login" ? { email, password } : { email, password, name, org_name: org } });
      router.replace(next.startsWith("/") ? next : "/");
    } catch (e2) {
      setErr(e2 instanceof ApiError ? e2.detail : String(e2));
    } finally {
      setBusy(false);
    }
  };

  const lines = [
    t("5,4 млн пропозицій на конкурентних лотах", "5.4M bids on contested lots"),
    t("спільний телефон: обидві фірми покарані АМКУ 20,4% проти 1,1%", "shared phone: both firms sanctioned by AMCU 20.4% vs 1.1%"),
    t("161 шаблон «посадовець → постачальник»", "161 officer → supplier patterns"),
    t("кожен сигнал перевірено на незалежних даних", "every signal checked against independent data"),
  ];

  return (
    <div className="grid min-h-dvh lg:grid-cols-[1.1fr_1fr]">
      <div className="relative hidden overflow-hidden bg-[#0d0d0d] p-12 text-[#f0efec] lg:flex lg:flex-col lg:justify-between">
        <span className="absolute inset-y-0 left-0 w-1.5" style={{ background: "linear-gradient(#0057b7 0 50%, #ffd500 50% 100%)" }} aria-hidden />
        <div className="grain absolute inset-0 opacity-40" aria-hidden />
        <div className="relative">
          <div className="text-[13px] font-semibold uppercase tracking-[0.16em] text-[#8f8e85]">Integrity Console</div>
          <h1 className="mt-6 max-w-lg font-serif text-[44px] font-semibold leading-[1.05] tracking-[-0.02em]">
            {t("Прозорість, під лупою.", "Transparency, under the lens.")}
          </h1>
          <p className="mt-4 max-w-md text-[15px] leading-relaxed text-[#c3c2b7]">
            {t(
              "Де конкуренцію може бути інсценовано, хто кого обирає і куди йдуть гроші, у публічних закупівлях України.",
              "Where competition may be staged, who keeps choosing whom, and where the money goes, in Ukrainian public procurement.",
            )}
          </p>
        </div>
        <ul className="relative space-y-3">
          {lines.map((l, i) => (
            <motion.li
              key={l}
              initial={{ opacity: 0, x: -12 }}
              animate={{ opacity: 1, x: 0 }}
              transition={{ delay: 0.25 + i * 0.12, duration: 0.5 }}
              className="flex items-center gap-3 font-mono text-[12.5px] text-[#c3c2b7]"
            >
              <span className="h-px w-8 bg-[#3987e5]" aria-hidden />
              {l}
            </motion.li>
          ))}
        </ul>
      </div>
      <div className="flex items-center justify-center p-6">
        <motion.form onSubmit={submit} initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} className="w-full max-w-sm space-y-4">
          <div className="flex justify-end">
            <button type="button" onClick={() => setLocale(locale === "uk" ? "en" : "uk")} className="rounded-md px-2 py-1 text-[12px] font-semibold text-muted hover:bg-surface-2 hover:text-ink">
              {locale === "uk" ? "ENG" : "УКР"}
            </button>
          </div>
          <div>
            <h2 className="font-serif text-[28px] font-semibold text-ink">{mode === "login" ? t("Вхід", "Sign in") : t("Новий обліковий запис", "Create an account")}</h2>
            <p className="mt-1 text-[13.5px] text-ink-2">
              {mode === "login" ? t("Робочий простір вашої команди.", "Your team's workspace.") : t("Перший обліковий запис на локальній установці стає власником.", "The first account on a local install becomes the owner.")}
            </p>
          </div>
          {mode === "signup" && (
            <>
              <Field label={t("Ім'я", "Name")}>
                <Input value={name} onChange={(e) => setName(e.target.value)} autoComplete="name" />
              </Field>
              <Field label={t("Організація", "Organisation")}>
                <Input value={org} onChange={(e) => setOrg(e.target.value)} autoComplete="organization" />
              </Field>
            </>
          )}
          <Field label="E-mail">
            <Input type="email" required value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="email" name="email" />
          </Field>
          <Field label={t("Пароль", "Password")} hint={mode === "signup" ? t("щонайменше 10 символів", "at least 10 characters") : undefined}>
            <Input type="password" required minLength={mode === "signup" ? 10 : 1} value={password} onChange={(e) => setPassword(e.target.value)} autoComplete={mode === "login" ? "current-password" : "new-password"} name="password" />
          </Field>
          {err && (
            <p role="alert" data-app-error className="text-[13px] text-crit-ink">
              {err}
            </p>
          )}
          <Button type="submit" variant="primary" size="lg" className="w-full" loading={busy}>
            {mode === "login" ? t("Увійти", "Sign in") : t("Створити", "Create account")}
          </Button>
          <p className="text-center text-[13px] text-muted">
            {mode === "login" ? (
              <>
                {t("Немає облікового запису?", "No account?")}{" "}
                <Link href={`/signup?next=${encodeURIComponent(next)}`} className="text-s1 hover:underline">
                  {t("Створити", "Create one")}
                </Link>
              </>
            ) : (
              <>
                {t("Уже маєте обліковий запис?", "Already have an account?")}{" "}
                <Link href={`/login?next=${encodeURIComponent(next)}`} className="text-s1 hover:underline">
                  {t("Увійти", "Sign in")}
                </Link>
              </>
            )}
          </p>
        </motion.form>
      </div>
    </div>
  );
}
