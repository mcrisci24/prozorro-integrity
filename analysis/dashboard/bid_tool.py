# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Bid pricing tool (tab 11, For business): the chance of winning a lot at each price, from public history, and the
price with the best expected profit for the bidder's own cost, or a range, or an abstention, as the gates allow.

One engine for training, this page and the API (lib.bidintel). What may be shown is set by protocol B1 section 7;
see lib/bidintel/engine.py for the states. Probabilities are estimates from public Prozorro history, not the effect
of changing a price, and expected profits are simulated from the user's own cost, never realized results.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from lib.bidintel import engine as E
from lib.bidintel import history as H
from lib.bidintel import model as M

METHOD_NAMES = {"priceQuotation": ("Запит ціни пропозицій", "Price quotation"),
                "belowThreshold": ("Спрощена закупівля", "Simplified procurement"),
                "aboveThreshold": ("Відкриті торги з особливостями", "Open tender (wartime rules)"),
                "aboveThresholdUA": ("Відкриті торги", "Open tender"),
                "aboveThresholdEU": ("Відкриті торги з публікацією англійською", "Open tender, EU publication")}
STAGES = {"final": ("Остаточна ціна (після аукціону)", "Final price (after any auction)"),
          "initial": ("Початкова пропозиція", "Initial submission")}


def current_run(model_root: Path) -> dict:
    p = model_root / "current.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


@st.cache_resource(show_spinner=False)
def load_bundles(run_dir: str, stage: str):
    return M.load_run(run_dir, stage)


@st.cache_data(ttl=3600, show_spinner=False)
def live_context(_cursor_factory, firm, buyer, cpv2, method, budget):
    return H.context(_cursor_factory, firm, buyer, cpv2, method, budget)


@st.cache_data(ttl=3600, show_spinner=False)
def data_age(_cursor_factory):
    try:
        return H.data_age_days(_cursor_factory)
    except Exception:
        return None


def _pct(x):
    return "n/a" if x is None or not np.isfinite(x) else f"{x:.0%}"


def render(t, kpi, why, fig_base, cursor_factory, model_root: Path, palette: dict) -> None:
    S1, S2, MUTED = palette.get("S1", "#3987e5"), palette.get("S2", "#e58a39"), palette.get("MUTED", "#888")
    st.caption(t("Для учасників торгів: шанс виграти цей лот за кожної ціни, з публічної історії, і ціна з найкращим "
                 "очікуваним прибутком за вашої собівартості.",
                 "For bidders: the chance of winning this lot at each price, from public history, and the price with "
                 "the best expected profit for your own cost."))
    cur = current_run(model_root)
    if not cur:
        st.info(t("Модель ще не перевірена: немає жодного запуску валідації.", "No validated model yet: no validation run exists."))
        return
    stages = [s for s in ("final", "initial") if s in cur]
    with st.form("bid_price_form"):
        a, b, c = st.columns(3)
        firm = a.text_input(t("ЄДРПОУ вашої компанії", "Your company EDRPOU"), key="bp_firm").strip()
        buyer = a.text_input(t("ЄДРПОУ замовника", "Buyer EDRPOU"), key="bp_buyer").strip()
        cpv = b.text_input(t("Код CPV (8 цифр) або розділ (2 цифри)", "CPV code (8 digits) or division (2)"), key="bp_cpv").strip()
        method = b.selectbox(t("Процедура", "Procedure"), list(METHOD_NAMES), key="bp_method",
                             format_func=lambda m: t(*METHOD_NAMES[m]))
        budget = c.number_input(t("Очікувана вартість лоту, ₴", "Lot budget, UAH"), min_value=0.0, step=10_000.0, key="bp_budget")
        stage = c.radio(t("Яку ціну оцінюємо", "Which price"), stages, key="bp_stage", format_func=lambda s: t(*STAGES[s]),
                        horizontal=True) if len(stages) > 1 else stages[0]
        d, e, f, g = st.columns(4)
        cost = d.number_input(t("Ваша собівартість, ₴ (необов'язково)", "Your cost, UAH (optional)"), min_value=0.0, step=10_000.0, key="bp_cost")
        prep = e.number_input(t("Витрати на підготовку пропозиції, ₴", "Bid preparation cost, UAH"), min_value=0.0, step=1_000.0, key="bp_prep")
        min_margin = f.number_input(t("Мінімальна маржа, %", "Minimum margin, %"), min_value=0.0, max_value=90.0, value=0.0, key="bp_margin")
        min_p = g.number_input(t("Мінімальний шанс виграти, %", "Minimum chance of winning, %"), min_value=0.0, max_value=99.0, value=0.0, key="bp_minp")
        go_ = st.form_submit_button(t("Оцінити ціну", "Price this lot"))
    if not go_:
        why(t("Інструмент показує, як за минулі роки вигравали пропозиції, схожі на вашу, за кожної ціни. Це оцінка з "
              "публічних даних, а не гарантія, і не ефект зміни ціни: фірми обирають ціни стратегічно.",
              "The tool shows how bids like yours have fared at each price in past years. It is an estimate from public "
              "data, not a guarantee, and not the effect of changing your price: firms choose their prices strategically."))
        return
    cpv2 = cpv[:2]
    if not (H.valid_code(firm) and H.valid_code(buyer)):
        st.warning(t("Потрібні два 8-значні коди ЄДРПОУ.", "Two 8-digit EDRPOU codes are needed."))
        return
    if not cpv2.isdigit() or len(cpv2) != 2 or budget <= 0:
        st.warning(t("Потрібні код CPV і бюджет лоту.", "A CPV code and the lot budget are needed."))
        return

    run_dir = model_root / cur[stage]["run"]
    primary, alts = load_bundles(str(run_dir), stage)
    age = data_age(cursor_factory)
    if age is not None and age > 14:
        st.warning(t(f"Історичні дані оновлено {age:.0f} днів тому (понад 14): результати можуть бути застарілими.",
                     f"The history was built {age:.0f} days ago (more than 14): results may be out of date."))
    with st.spinner(t("Рахуємо історію фірми, замовника і ринку...", "Counting the firm's, buyer's and market's history...")):
        live = live_context(cursor_factory, firm, buyer, cpv2, method, float(budget))
    ctx = live["context"]
    res = E.recommend(primary, ctx, cost=cost or None, prep_cost=prep, min_margin=(min_margin / 100) or None,
                      min_p=(min_p / 100) or None, alternatives=alts)
    state = res["state"]

    # context summary
    fb, fbids = ctx.get("fb_bids") or 0, ctx.get("f_bids") or 0
    k1, k2, k3, k4 = st.columns(4)
    kpi(k1, f"{int(fbids):,}", t("ваших попередніх пропозицій", "your earlier bids"),
        t(f"виграно {_pct((ctx.get('f_wins') or 0) / fbids)}", f"won {_pct((ctx.get('f_wins') or 0) / fbids)}") if fbids else t("нова фірма", "new firm"))
    kpi(k2, f"{int(fb):,}", t("з цим замовником", "with this buyer"),
        t("ви нова фірма для замовника", "this buyer has never seen you") if not fb else
        t(f"виграно {int(ctx.get('fb_wins') or 0)}", f"won {int(ctx.get('fb_wins') or 0)}"))
    kpi(k3, f"{(ctx.get('b_mean_bidders') or float('nan')):.1f}", t("учасників на лот у замовника", "bidders per lot at this buyer"),
        t(f"{int(ctx.get('b_lots') or 0):,} лотів у минулому", f"{int(ctx.get('b_lots') or 0):,} earlier lots"))
    kpi(k4, _pct(ctx.get("mk_win_ratio")), t("медіанна ціна переможця минулого року", "last year's median winning price"),
        t("частка бюджету, цей розділ CPV і процедура", "share of budget, this CPV division and procedure"))

    sup = res["support"]
    grid = res["grid"]
    x = grid * 100
    fig = go.Figure()
    if sup.get("q") is not None:
        q = sup["q"]
        fig.add_vrect(x0=q[E.QUANTILES.index(5)] * 100, x1=q[E.QUANTILES.index(95)] * 100, fillcolor=MUTED, opacity=0.12, line_width=0,
                      annotation_text=t("типові ціни (5-95%)", "typical prices (5th-95th)"), annotation_position="top left")
    lines = [f"# Bid pricing: buyer {buyer}, CPV {cpv2}, {method}", "",
             f"Budget {budget:,.0f} UAH. Price stage: {STAGES[stage][1].lower()}. Model run {cur[stage]['run']}.", "",
             "Estimates from public Prozorro history; not a guarantee and not the effect of changing a price. "
             "Expected profits are simulated from the cost entered here.", ""]

    if state == "benchmarks_only":
        bm = res["benchmarks"]
        st.info(t("Модель не пройшла перевірку якості ранжування, тож показуємо лише історичні орієнтири.",
                  "The model did not pass the ranking check, so only historical benchmarks are shown."))
        kpi(st.columns(3)[0], _pct(bm["b0b"]), t("орієнтир: 1 / (1 + очікувані суперники)", "benchmark: 1 / (1 + expected rivals)"),
            t(f"очікувано {bm['expected_rivals']:.1f} суперників", f"{bm['expected_rivals']:.1f} rivals expected"))
        if "b0c" in bm:
            fig.add_trace(go.Scatter(x=x, y=bm["b0c"], name=t("історичний відсоток перемог", "historical win rate"), line=dict(color=S1)))
        lines += [f"State: benchmarks only. Benchmark 1/(1+rivals): {bm['b0b']:.1%}."]
    elif state == "relative_only":
        st.info(t("Ймовірності приховано: модель не пройшла перевірку калібрування. Показуємо, де ваша ціна серед схожих пропозицій.",
                  "Probabilities are withheld: the model did not pass the calibration check. Shown: where a price sits among comparable bids."))
        if res["percentile"] is not None:
            fig.add_trace(go.Scatter(x=x, y=res["percentile"] / 100, name=t("частка схожих пропозицій, дешевших за цю ціну",
                                                                             "share of comparable bids cheaper than this price"), line=dict(color=S1)))
        lines += ["State: relative only (calibration gate failed)."]
    else:
        fig.add_trace(go.Scatter(x=x, y=res["p"], name=t("шанс виграти", "chance of winning"), line=dict(color=S1, width=3)))
        for k, nm in (("x0.5", t("удвічі менше конкуренції", "half the competition")), ("x2", t("удвічі більше конкуренції", "twice the competition"))):
            fig.add_trace(go.Scatter(x=x, y=res["scenarios"][k], name=nm, line=dict(color=S1, dash="dot", width=1)))
        if state == "extrapolation":
            st.warning(t(f"Мало схожих пропозицій ({sup['n']:,} при мінімумі {E.MIN_SUPPORT}) у цьому розділі CPV, процедурі й діапазоні бюджету: "
                         "рекомендації немає, крива лише орієнтовна.",
                         f"Too few comparable bids ({sup['n']:,}, minimum {E.MIN_SUPPORT}) in this CPV division, procedure and budget band: "
                         "no recommendation, and the curve is only indicative."))
            lines += [f"State: extrapolation ({sup['n']} comparable bids)."]
        opt = res.get("optimum")
        if opt is not None and "expected_profit" in opt:
            fig.add_trace(go.Scatter(x=x, y=opt["expected_profit"], name=t("очікуваний прибуток, ₴ (симуляція)", "expected profit, UAH (simulated)"),
                                     yaxis="y2", line=dict(color=S2)))
            fig.update_layout(yaxis2=dict(overlaying="y", side="right", title=t("₴", "UAH"), showgrid=False))
        a1, a2, a3, a4 = st.columns(4)
        if state == "explore":
            st.info(t("Вкажіть собівартість, щоб отримати рекомендовану ціну.", "Enter your cost to get a recommended price."))
            lines += ["State: explore (no cost entered)."]
        elif state == "no_bid":
            kpi(a1, t("Не подавати", "No bid"), t("рекомендація", "recommendation"), opt["reason"])
            lines += [f"State: no bid. {opt['reason']}."]
        elif opt is not None and opt.get("best") is not None:
            stab = res.get("stability") or {}
            if state == "recommend":
                kpi(a1, f"{opt['best_ratio']:.1%}", t("рекомендована ціна, частка бюджету", "recommended price, share of budget"),
                    f"{opt['best_bid']:,.0f} ₴")
            else:
                lo_, hi_ = stab.get("min", opt["best_ratio"]), stab.get("max", opt["best_ratio"])
                kpi(a1, f"{lo_:.1%}-{hi_:.1%}", t("діапазон цін (моделі розходяться)", "price range (models disagree)"),
                    t("рекомендації однієї ціни немає", "no single-price recommendation") if state == "range"
                    else t("розбіжність завелика: утримуємось", "spread too wide: abstaining"))
            kpi(a2, f"{opt['best_p']:.0%}", t("шанс виграти за цієї ціни", "chance of winning at that price"), t("оцінка", "estimate"))
            kpi(a3, f"{opt['best_expected_profit']:,.0f} ₴", t("очікуваний прибуток (симуляція)", "expected profit (simulated)"),
                t("якщо ваша собівартість правильна", "if your cost is right"))
            sp = stab.get("spread_pp")
            kpi(a4, "n/a" if sp is None else f"±{sp / 2:.1f}", t("стабільність між моделями, пункти", "stability across models, points"),
                t("менше 1 пункту: надійно", "under 1 point: reliable") if sp is not None and sp <= E.STABLE_PP else t("перевірте діапазон", "check the range"))
            fig.add_vline(x=opt["best_ratio"] * 100, line_dash="dash", line_color=S2)
            lines += [f"State: {state}. Best price {opt['best_ratio']:.1%} of budget ({opt['best_bid']:,.0f} UAH), "
                      f"estimated chance {opt['best_p']:.0%}, simulated expected profit {opt['best_expected_profit']:,.0f} UAH.",
                      f"Spread across alternative models: {sp if sp is None else round(sp, 1)} points."]
            sens = res.get("sensitivity", {})
            if sens:
                rows = [{t("сценарій", "scenario"): t("собівартість ", "cost ") + k, t("найкраща ціна", "best price"): _pct(v)} for k, v in sens["cost"].items()]
                rows += [{t("сценарій", "scenario"): t("конкуренція ", "competition ") + k, t("найкраща ціна", "best price"): _pct(v)}
                         for k, v in sens["competition"].items()]
                with st.expander(t("Чутливість: інша собівартість і конкуренція", "Sensitivity: other costs and competition")):
                    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
                lines += ["", "Sensitivity (best price): " + ", ".join(f"cost {k}: {_pct(v)}" for k, v in sens["cost"].items()) + "; " +
                          ", ".join(f"competition {k}: {_pct(v)}" for k, v in sens["competition"].items())]
    fig.update_xaxes(title=t("ціна, % бюджету", "price, % of budget"))
    fig.update_yaxes(title=t("частка", "share"), tickformat=".0%", rangemode="tozero")
    st.plotly_chart(fig_base(fig, 340), width="stretch")

    hs = primary.get("holdout_summary", {})
    gt = primary.get("gates", {})
    why(t(f"Модель {primary.get('name')} ({primary.get('calibration', {}).get('kind')}), навчена на {primary.get('trained_window')}. "
          f"Перевірка на окремому році: ROC AUC {hs.get('roc_auc', float('nan')):.3f}, прогноз/факт {hs.get('pred_to_obs', float('nan')):.2f}. "
          f"Ранжування {'пройдено' if gt.get('ranking') else 'не пройдено'}, калібрування {'пройдено' if gt.get('calibration') else 'не пройдено'}.",
          f"Model {primary.get('name')} ({primary.get('calibration', {}).get('kind')} calibration), trained on {primary.get('trained_window')}. "
          f"Held-out year: ROC AUC {hs.get('roc_auc', float('nan')):.3f}, predicted/observed {hs.get('pred_to_obs', float('nan')):.2f}. "
          f"Ranking check {'passed' if gt.get('ranking') else 'failed'}, calibration check {'passed' if gt.get('calibration') else 'failed'}."))
    lines += ["", f"Context: {int(fbids)} earlier bids by the firm, {int(fb)} with this buyer; buyer mean bidders "
                  f"{ctx.get('b_mean_bidders')}; last year's median winning price {_pct(ctx.get('mk_win_ratio'))}.",
              f"Comparable bids in this CPV division, procedure and budget band: {sup.get('n', 0):,}.",
              f"History as of {live['meta']['asof']} (query {live['meta']['qid']})."]
    st.download_button(t("Завантажити звіт (Markdown)", "Download the report (Markdown)"), "\n".join(lines),
                       file_name=f"bid_pricing_{buyer}_{cpv2}.md", mime="text/markdown", key="bp_dl")
