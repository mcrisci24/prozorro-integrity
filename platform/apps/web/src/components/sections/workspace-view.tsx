"use client";

import { useQueryClient } from "@tanstack/react-query";
import { Bell, Briefcase, Eye, History, KeyRound, Trash2, Users } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { DataTable } from "@/components/data/data-table";
import { Reveal, Stagger } from "@/components/motion/reveal";
import { Badge, Button, Empty, ErrorState, Field, Input, Kpi, PageHeader, Panel, Segmented, Select } from "@/components/ui/primitives";
import { hrefFor } from "@/components/shell/command-palette";
import { api, ApiError, useApi, useMe } from "@/lib/api";
import { date, num } from "@/lib/format";
import { usePrefs } from "@/lib/prefs";

type Inv = { id: number; kind: string; ref: string; title: string; status: string; notes: string; updated_at: string };
type WL = { id: number; name: string; items: { id: number; kind: string; ref: string; label: string; added_at: string; last_state: Record<string, unknown> | null }[] };
type Alerts = { rules: { id: number; watchlist_id: number; name: string; trigger: string; active: boolean }[]; events: { id: number; message: string; created_at: string }[] };
type Team = { org: { id: number; name: string; plan: string; plan_detail: Record<string, string | number | boolean> }; members: { user_id: number; email: string; name: string; role: string }[] };
type Usage = { plan: string; limits: Record<string, string | number | boolean>; last_24h: Record<string, number>; billing: string };

type Tab = "cases" | "watch" | "alerts" | "team" | "keys" | "history";

export function WorkspaceView() {
  const { t, locale } = usePrefs();
  const qc = useQueryClient();
  const me = useMe();
  const [tab, setTab] = useState<Tab>("cases");
  const [err, setErr] = useState<ApiError | null>(null);
  const inv = useApi<Inv[]>("/workspace/investigations");
  const wl = useApi<WL[]>("/workspace/watchlists");
  const al = useApi<Alerts>(tab === "alerts" ? "/workspace/alerts" : null);
  const team = useApi<Team>(tab === "team" ? "/workspace/team" : null);
  const usage = useApi<Usage>("/workspace/usage");
  const keys = useApi<{ id: number; name: string; prefix: string; role: string; created_at: string; last_used_at: string | null; revoked: boolean }[]>(tab === "keys" ? "/workspace/api-keys" : null);
  const hist = useApi<{ actions: { action: string; target: string; ts: string }[]; views: { kind: string; ref: string; ts: string }[] }>(tab === "history" ? "/workspace/history" : null);
  const refresh = (...k: string[]) => k.forEach((x) => qc.invalidateQueries({ queryKey: [x] }));
  const act = async (fn: () => Promise<unknown>, ...k: string[]) => {
    setErr(null);
    try {
      await fn();
      refresh(...k);
    } catch (e) {
      setErr(e as ApiError);
    }
  };

  const [newList, setNewList] = useState("");
  const [item, setItem] = useState({ wl: "", kind: "company", ref: "" });
  const [rule, setRule] = useState({ wl: "", name: "", trigger: "any_new_signal" });
  const [runMsg, setRunMsg] = useState("");
  const [member, setMember] = useState({ email: "", name: "", role: "analyst", temp_password: "" });
  const [keyName, setKeyName] = useState("");
  const [newKey, setNewKey] = useState<string | null>(null);

  const STATUS = { open: t("відкрита", "open"), escalated: t("передано", "escalated"), closed: t("закрита", "closed") } as Record<string, string>;

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow={t("Робочий простір", "Workspace")}
        title={t("Справи та моніторинг", "Cases & monitoring")}
        lede={t("Збережені розслідування, списки спостереження, сповіщення, команда та доступ до API вашої організації.", "Your organisation's saved investigations, watchlists, alerts, team and API access.")}
      />
      {usage.data && (
        <Stagger className="grid grid-cols-2 gap-3 xl:grid-cols-4">
          <Kpi value={String(usage.data.limits.name)} label={t("план", "plan")} sub={t("оплата не підключена", "billing not connected")} />
          <Kpi value={num(usage.data.last_24h.xray ?? 0, locale)} compare={`/ ${num(Number(usage.data.limits.investigations_per_day), locale)}`} label={t("рентгенів за 24 год", "X-rays in 24 h")} />
          <Kpi value={num(inv.data?.length ?? 0, locale)} label={t("збережених справ", "saved cases")} />
          <Kpi value={num(wl.data?.reduce((a, w) => a + w.items.length, 0) ?? 0, locale)} compare={`/ ${num(Number(usage.data.limits.watchlist_items), locale)}`} label={t("під спостереженням", "being watched")} />
        </Stagger>
      )}
      <Segmented
        label="workspace section"
        value={tab}
        onChange={setTab}
        options={[
          { value: "cases", label: <span className="inline-flex items-center gap-1.5"><Briefcase className="h-3.5 w-3.5" />{t("Справи", "Cases")}</span> },
          { value: "watch", label: <span className="inline-flex items-center gap-1.5"><Eye className="h-3.5 w-3.5" />{t("Спостереження", "Watchlists")}</span> },
          { value: "alerts", label: <span className="inline-flex items-center gap-1.5"><Bell className="h-3.5 w-3.5" />{t("Сповіщення", "Alerts")}</span> },
          { value: "team", label: <span className="inline-flex items-center gap-1.5"><Users className="h-3.5 w-3.5" />{t("Команда", "Team")}</span> },
          { value: "keys", label: <span className="inline-flex items-center gap-1.5"><KeyRound className="h-3.5 w-3.5" />API</span> },
          { value: "history", label: <span className="inline-flex items-center gap-1.5"><History className="h-3.5 w-3.5" />{t("Історія", "History")}</span> },
        ]}
      />
      {err && <ErrorState error={err} />}

      {tab === "cases" && (
        <Reveal>
          <Panel title={t("Збережені розслідування", "Saved investigations")}>
            {inv.data?.length ? (
              <ul className="divide-y divide-line">
                {inv.data.map((i) => (
                  <li key={i.id} className="flex flex-wrap items-center gap-3 py-3">
                    <Badge>{i.kind}</Badge>
                    <Link href={hrefFor({ kind: i.kind, ref: i.kind === "pair" ? i.ref : i.ref })} className="min-w-0 flex-1 truncate text-[14px] text-ink hover:underline">
                      {i.title}
                    </Link>
                    <span className="text-[12px] text-muted">{date(i.updated_at, locale)}</span>
                    <Select aria-label="status" value={i.status} className="h-8 w-36" onChange={(e) => act(() => api(`/workspace/investigations/${i.id}`, { method: "PATCH", json: { status: e.target.value } }), "/workspace/investigations")}>
                      {Object.entries(STATUS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
                    </Select>
                    <Button size="icon" variant="ghost" aria-label={t("Видалити", "Delete")} onClick={() => act(() => api(`/workspace/investigations/${i.id}`, { method: "DELETE" }), "/workspace/investigations")}>
                      <Trash2 className="h-4 w-4" />
                    </Button>
                  </li>
                ))}
              </ul>
            ) : (
              <Empty>{t("Ще немає збережених справ. Відкрийте рентген тендера і натисніть «Зберегти справу».", "No saved cases yet. Open a Tender X-ray and press 'Save case'.")}</Empty>
            )}
          </Panel>
        </Reveal>
      )}

      {tab === "watch" && (
        <div className="space-y-4">
          <Panel title={t("Новий список", "New watchlist")}>
            <div className="flex gap-2">
              <Input value={newList} onChange={(e) => setNewList(e.target.value)} placeholder={t("Назва списку", "List name")} />
              <Button variant="primary" onClick={() => newList && act(() => api("/workspace/watchlists", { method: "POST", json: { name: newList } }).then(() => setNewList("")), "/workspace/watchlists")}>{t("Створити", "Create")}</Button>
            </div>
          </Panel>
          {wl.data?.map((w) => (
            <Panel key={w.id} title={w.name} actions={<Button size="sm" variant="ghost" onClick={() => act(() => api(`/workspace/watchlists/${w.id}`, { method: "DELETE" }), "/workspace/watchlists")}><Trash2 className="h-3.5 w-3.5" /></Button>}>
              <div className="mb-3 grid grid-cols-1 gap-2 sm:grid-cols-[10rem_1fr_auto]">
                <Select aria-label="kind" value={item.wl === String(w.id) ? item.kind : "company"} onChange={(e) => setItem({ wl: String(w.id), kind: e.target.value, ref: item.wl === String(w.id) ? item.ref : "" })}>
                  <option value="tender">{t("тендер", "tender")}</option>
                  <option value="company">{t("компанія", "company")}</option>
                  <option value="buyer">{t("замовник", "buyer")}</option>
                  <option value="pair">{t("пара (A-B)", "pair (A-B)")}</option>
                </Select>
                <Input value={item.wl === String(w.id) ? item.ref : ""} onChange={(e) => setItem({ wl: String(w.id), kind: item.wl === String(w.id) ? item.kind : "company", ref: e.target.value })} placeholder={t("ID тендера, ЄДРПОУ або A-B", "Tender id, EDRPOU or A-B")} className="font-mono" />
                <Button onClick={() => item.wl === String(w.id) && item.ref && act(() => api(`/workspace/watchlists/${w.id}/items`, { method: "POST", json: { kind: item.kind, ref: item.ref.trim() } }).then(() => setItem({ ...item, ref: "" })), "/workspace/watchlists")}>{t("Додати", "Add")}</Button>
              </div>
              {w.items.length ? (
                <ul className="divide-y divide-line text-[13.5px]">
                  {w.items.map((i) => (
                    <li key={i.id} className="flex items-center gap-3 py-2">
                      <Badge>{i.kind}</Badge>
                      <Link className="min-w-0 flex-1 truncate text-ink hover:underline" href={i.kind === "pair" ? `/pair/${i.ref.replace("-", "/")}` : hrefFor(i)}>{i.label || i.ref}</Link>
                      {i.last_state && <span className="hidden font-mono text-[11px] text-muted md:inline">{JSON.stringify(i.last_state).slice(0, 60)}</span>}
                      <Button size="icon" variant="ghost" aria-label={t("Прибрати", "Remove")} onClick={() => act(() => api(`/workspace/watchlists/${w.id}/items/${i.id}`, { method: "DELETE" }), "/workspace/watchlists")}><Trash2 className="h-3.5 w-3.5" /></Button>
                    </li>
                  ))}
                </ul>
              ) : (
                <Empty>{t("Порожньо. Додайте тут або кнопкою «Стежити» на сторінці справи.", "Empty. Add here, or with 'Watch' on any case page.")}</Empty>
              )}
            </Panel>
          ))}
        </div>
      )}

      {tab === "alerts" && (
        <div className="space-y-4">
          <Panel title={t("Нове правило", "New rule")} subtitle={t("Перевіряє кожен елемент списку і записує, що змінилося. Перший запуск задає базу.", "Re-checks every item on a watchlist and records what changed. The first run sets the baseline.")}>
            <div className="grid grid-cols-1 gap-2 md:grid-cols-[1fr_1fr_1fr_auto]">
              <Select aria-label="watchlist" value={rule.wl} onChange={(e) => setRule({ ...rule, wl: e.target.value })}>
                <option value="">{t("Список…", "Watchlist…")}</option>
                {wl.data?.map((w) => <option key={w.id} value={w.id}>{w.name}</option>)}
              </Select>
              <Input value={rule.name} onChange={(e) => setRule({ ...rule, name: e.target.value })} placeholder={t("Назва", "Name")} />
              <Select aria-label="trigger" value={rule.trigger} onChange={(e) => setRule({ ...rule, trigger: e.target.value })}>
                <option value="any_new_signal">{t("будь-який новий сигнал", "any new signal")}</option>
                <option value="new_tender">{t("новий тендер", "new tender")}</option>
                <option value="new_amcu_decision">{t("нове рішення АМКУ", "new AMCU decision")}</option>
              </Select>
              <Button variant="primary" onClick={() => rule.wl && rule.name && act(() => api("/workspace/alerts", { method: "POST", json: { watchlist_id: Number(rule.wl), name: rule.name, trigger: rule.trigger } }), "/workspace/alerts")}>{t("Створити", "Create")}</Button>
            </div>
          </Panel>
          <Panel title={t("Правила", "Rules")} actions={<Button onClick={() => act(async () => { const r = await api<{ evaluated: number; events: number }>("/workspace/alerts/run", { method: "POST" }); setRunMsg(t(`Перевірено ${r.evaluated}, нових подій ${r.events}`, `Checked ${r.evaluated}, ${r.events} new event(s)`)); }, "/workspace/alerts", "/workspace/watchlists")}>{t("Перевірити зараз", "Run now")}</Button>}>
            {runMsg && <p className="mb-2 text-[13px] text-ink-2">{runMsg}</p>}
            {al.data?.rules.length ? <DataTable rows={al.data.rules} searchable={false} cols={[{ key: "name", label: t("Назва", "Name") }, { key: "trigger", label: t("Тригер", "Trigger") }, { key: "watchlist_id", label: t("Список", "List"), render: (r) => wl.data?.find((w) => w.id === r.watchlist_id)?.name ?? r.watchlist_id }]} /> : <Empty>{t("Правил немає.", "No rules yet.")}</Empty>}
          </Panel>
          <Panel title={t("Події", "Events")}>
            {al.data?.events.length ? <DataTable rows={al.data.events} cols={[{ key: "created_at", label: t("Коли", "When"), render: (r) => date(r.created_at, locale) }, { key: "message", label: t("Що змінилося", "What changed") }]} /> : <Empty>{t("Подій ще немає.", "No events yet.")}</Empty>}
          </Panel>
        </div>
      )}

      {tab === "team" && team.data && (
        <div className="space-y-4">
          <Panel title={`${team.data.org.name} · ${String(team.data.org.plan_detail.name)}`}>
            <DataTable rows={team.data.members} searchable={false} cols={[{ key: "name", label: t("Ім'я", "Name") }, { key: "email", label: "E-mail" }, { key: "role", label: t("Роль", "Role"), render: (r) => (me.data && ["owner", "admin"].includes(me.data.role) && r.user_id !== me.data.id ? (
              <Select aria-label="role" className="h-8 w-32" value={r.role} onChange={(e) => act(() => api(`/workspace/team/${r.user_id}`, { method: "PATCH", json: { role: e.target.value } }), "/workspace/team")}>
                {["owner", "admin", "analyst", "viewer"].map((x) => <option key={x}>{x}</option>)}
              </Select>
            ) : r.role) }]} />
          </Panel>
          <Panel title={t("Додати колегу", "Add a colleague")} subtitle={t("Лист не надсилається: передайте тимчасовий пароль окремим каналом.", "No e-mail is sent: share the temporary password through a separate channel.")}>
            <div className="grid grid-cols-1 gap-2 md:grid-cols-[1fr_1fr_8rem_1fr_auto]">
              <Input value={member.email} onChange={(e) => setMember({ ...member, email: e.target.value })} placeholder="E-mail" type="email" />
              <Input value={member.name} onChange={(e) => setMember({ ...member, name: e.target.value })} placeholder={t("Ім'я", "Name")} />
              <Select aria-label="role" value={member.role} onChange={(e) => setMember({ ...member, role: e.target.value })}>{["admin", "analyst", "viewer"].map((x) => <option key={x}>{x}</option>)}</Select>
              <Input value={member.temp_password} onChange={(e) => setMember({ ...member, temp_password: e.target.value })} placeholder={t("Тимчасовий пароль (10+)", "Temporary password (10+)")} type="password" autoComplete="new-password" />
              <Button variant="primary" onClick={() => act(() => api("/workspace/team", { method: "POST", json: member }).then(() => setMember({ email: "", name: "", role: "analyst", temp_password: "" })), "/workspace/team")}>{t("Додати", "Add")}</Button>
            </div>
          </Panel>
        </div>
      )}

      {tab === "keys" && (
        <Panel title={t("Ключі API", "API keys")} subtitle={t("Для майбутніх API-клієнтів: заголовок X-API-Key. Ключ показується один раз.", "For API customers: send it as the X-API-Key header. A key is shown once.")}>
          <div className="mb-3 flex gap-2">
            <Input value={keyName} onChange={(e) => setKeyName(e.target.value)} placeholder={t("Назва ключа", "Key name")} />
            <Button variant="primary" onClick={() => keyName && act(async () => { const r = await api<{ key: string }>("/workspace/api-keys", { method: "POST", json: { name: keyName } }); setNewKey(r.key); setKeyName(""); }, "/workspace/api-keys")}>{t("Створити", "Create")}</Button>
          </div>
          {newKey && <div className="mb-3 rounded-xl bg-[color-mix(in_oklab,var(--warn)_14%,transparent)] p-3 text-[13px]"><div className="mb-1 font-medium text-ink">{t("Скопіюйте зараз: більше не показується.", "Copy it now: it will not be shown again.")}</div><code className="break-all font-mono text-[12px]">{newKey}</code></div>}
          {keys.data?.length ? <DataTable rows={keys.data} searchable={false} cols={[{ key: "name", label: t("Назва", "Name") }, { key: "prefix", label: t("Префікс", "Prefix"), render: (r) => <code className="font-mono">pip_{r.prefix}_…</code> }, { key: "role", label: t("Роль", "Role") }, { key: "last_used_at", label: t("Використано", "Last used"), render: (r) => date(r.last_used_at, locale) }, { key: "revoked", label: "", render: (r) => (r.revoked ? <Badge tone="crit">{t("відкликано", "revoked")}</Badge> : <Button size="sm" variant="ghost" onClick={() => act(() => api(`/workspace/api-keys/${r.id}`, { method: "DELETE" }), "/workspace/api-keys")}>{t("Відкликати", "Revoke")}</Button>) }]} /> : keys.error ? <ErrorState error={keys.error} /> : <Empty>{t("Ключів немає.", "No keys.")}</Empty>}
        </Panel>
      )}

      {tab === "history" && hist.data && (
        <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
          <Panel title={t("Дії", "Actions")}><DataTable rows={hist.data.actions} cols={[{ key: "ts", label: t("Коли", "When"), render: (r) => date(r.ts, locale) }, { key: "action", label: t("Дія", "Action") }, { key: "target", label: t("Об'єкт", "Target") }]} /></Panel>
          <Panel title={t("Перегляди", "Views")}><DataTable rows={hist.data.views} cols={[{ key: "ts", label: t("Коли", "When"), render: (r) => date(r.ts, locale) }, { key: "kind", label: t("Тип", "Kind") }, { key: "ref", label: t("Шлях", "Path") }]} /></Panel>
        </div>
      )}
      <Field label="">
        <span className="text-[12px] text-muted">{usage.data?.billing}</span>
      </Field>
    </div>
  );
}
