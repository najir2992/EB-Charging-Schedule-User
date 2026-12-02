"""Compare Charging Strategies - Hybrid MILP-ACO + Fuzzy TOPSIS in plain language."""

import io

import numpy as np
import pandas as pd
import streamlit as st

import charts
import ui_charts
from fleet_setup import current_fleet, fingerprint
from friendly import (GOAL_HELP, GOALS, WORD_LIST, WORD_TO_CODE, WORDS, explain_choice,
                      friendly_problems)
from fuzzy_core import (CRITERIA, CRITERIA_TYPE, DEFAULT_DMS, DEFAULT_POLICIES,
                        DEFAULT_SCENARIOS, LINGUISTIC_SCALE, aggregate_weights,
                        alternatives_summary, decision_matrix, fuzzy_topsis, sensitivity,
                        solve_policy)
from hybrid_core import HybridParams
from plan_view import render_plan
from state import persist, persist_editor

EFFORT = {"Fast": 1, "Balanced": 3, "Thorough": 5}
STRAT_COLS = ["Strategy", "Safety buffer (kWh)", "Spare energy at end of day (kWh)"]
DEF_STRATS = DEFAULT_POLICIES.copy()
DEF_STRATS.columns = STRAT_COLS
DEF_GROUP = pd.DataFrame([[n] + [WORDS[t] for t in v] for n, v in DEFAULT_DMS.items()],
                         columns=["Stakeholder"] + GOALS)
DEF_SCEN = pd.DataFrame([[n] + [WORDS[t] for t in v] for n, v in DEFAULT_SCENARIOS.items()],
                        columns=["Scenario"] + GOALS)
DEF_SCALE = pd.DataFrame([[c, WORDS[c], *v] for c, v in LINGUISTIC_SCALE.items()],
                         columns=["Code", "Meaning", "l", "m", "u"])
WORD_COLS = {g: st.column_config.SelectboxColumn(g, options=WORD_LIST, required=True, help=h)
             for g, h in zip(GOALS, GOAL_HELP)}

st.title("🏆 Compare Charging Strategies")
st.caption("Cheapest is not always best. Compare strategies that keep more battery in "
           "reserve, and get a recommendation based on what matters to your organisation.")

with st.expander("ℹ️ How to use this page"):
    st.markdown("""
1. **Strategies:** each strategy is a safety rule (minimum battery buffer and spare energy at
   the end of the day). Press **Plan all strategies**; the system makes the cheapest plan for each.
2. **Priorities:** say how important each goal is: cost, battery wear, safety, readiness,
   grid load. You can enter one opinion, or several stakeholders' opinions.
3. **Recommendation:** the strategy that best matches your priorities, with its plan.
4. **Stability:** check whether the recommendation changes if priorities change.
""")

# ---------- fleet data (shared with Daily Charging Plan) ----------
data = current_fleet()
problems = friendly_problems(data)
with st.container(border=True):
    c = st.columns([3, 1])
    c[0].markdown(f"**Fleet data:** {data.num_buses} buses · {data.num_chargers} chargers · "
                  f"{data.slot_names[0].split('–')[0]}–{data.slot_names[-1].split('–')[1]} · "
                  f"battery {data.battery_capacity:g} kWh")
    c[1].page_link(st.session_state["_pages"]["daily"], label="Edit fleet data", icon="✏️")
    if problems:
        st.error("The fleet data has problems. Fix them on the Daily Charging Plan page:\n\n" +
                 "\n".join(f"- {p}" for p in problems))

tabs = st.tabs(["① Strategies", "② Priorities", "③ Recommendation", "④ Stability"])

# =========================== ① STRATEGIES ===========================
with tabs[0]:
    st.markdown("Each row is one strategy. **Safety buffer** = the lowest battery level allowed "
                "during the day. **Spare energy** = extra energy each bus must have at the end "
                "of the day, on top of its normal target.")
    strat = persist_editor("strategies", DEF_STRATS, num_rows="dynamic", hide_index=True,
                           column_config={
                               "Strategy": st.column_config.TextColumn(required=True),
                               STRAT_COLS[1]: st.column_config.NumberColumn(
                                   min_value=0.0, step=1.0, required=True),
                               STRAT_COLS[2]: st.column_config.NumberColumn(
                                   min_value=0.0, step=1.0, required=True)})
    strat = strat.dropna()
    bad = strat["Strategy"].astype(str).duplicated().any() or len(strat) < 2
    if bad:
        st.error("Enter at least two strategies with different names.")
    c1, c2 = st.columns([2, 3])
    with c1:
        effort = persist(st.segmented_control, "Planning effort", "s_effort", "Balanced",
                         list(EFFORT)) or "Balanced"
        verify = persist(st.toggle, "Double-check each plan with the exact optimiser",
                         "s_verify", True)
    with c2:
        with st.expander("🔧 Expert settings (optional)"):
            st.caption("Hybrid MILP-ACO settings; defaults are those validated in the study.")
            e = st.columns(3)
            with e[0]:
                ants = persist(st.number_input, "Ants per iteration", "s_ants", 30, 5, 200)
                iters = persist(st.number_input, "Max iterations", "s_iters", 100, 10, 1000)
            with e[1]:
                patience = persist(st.number_input, "Patience", "s_pat", 20, 1, 500)
                seed = persist(st.number_input, "Random seed", "s_seed", 100, 0, 100000)
            with e[2]:
                alpha = persist(st.number_input, "α", "s_alpha", 1.0, 0.0, 5.0, step=0.1)
                beta = persist(st.number_input, "β", "s_beta", 2.0, 0.0, 5.0, step=0.1)
    params = HybridParams(num_ants=int(ants), num_iterations=int(iters), alpha=alpha,
                          beta=beta, patience=int(patience))
    n_runs = EFFORT[effort]
    st.caption(f"{len(strat)} strategies × {n_runs} attempt(s). Expect about "
               f"{max(5, len(strat) * n_runs * 1):.0f}–{len(strat) * n_runs * 3:.0f} seconds "
               "for a depot of this size.")
    go = st.button("🚀 Plan all strategies", type="primary", disabled=bool(problems) or bad)

    if go:
        alts, skipped = {}, {}
        rows = list(strat.itertuples(index=False))
        with st.status("Planning each strategy…", expanded=True) as status:
            bar, info = st.progress(0.0), st.empty()
            for k, (name, buffer, spare) in enumerate(rows):
                def cb(r, nr, it, tot, b, k=k, name=name):
                    bar.progress(min(1.0, (k + (r + it / tot) / nr) / len(rows)))
                    info.write(f"Strategy {name}: attempt {r + 1} of {nr}")
                a = solve_policy(data, str(name), buffer, spare, params, n_runs, int(seed),
                                 verify, cb)
                if a["status"] == "ok":
                    alts[a["name"]] = a
                    st.write(f"✅ {name}: RM {a['objective']:,.2f} per day")
                else:
                    skipped[a["name"]] = a["reason"]
                    st.write(f"⚠️ {name}: not possible with this fleet – {a['reason']}")
            bar.progress(1.0)
            status.update(label=f"{len(alts)} strategies planned", state="complete",
                          expanded=False)
        st.session_state.strat_results = dict(alts=alts, skipped=skipped,
                                              base_target=data.target_energy.copy(),
                                              fp=fingerprint(data))
        st.success("Done. Open **② Priorities** and **③ Recommendation**.")

R = st.session_state.get("strat_results")
ready = R is not None and len(R["alts"]) >= 2
if R is not None and R["fp"] != fingerprint(data):
    st.warning("⚠️ The fleet data changed after the strategies were planned. Press "
               "**Plan all strategies** again to update.")
if ready:
    alts = R["alts"]
    matrix = decision_matrix(alts, R["base_target"])

# =========================== ② PRIORITIES ===========================
with tabs[1]:
    mode = persist(st.radio, "Who sets the priorities?", "s_mode",
                   "Several stakeholders (group decision)",
                   ["Several stakeholders (group decision)", "One person"], horizontal=True)
    if mode == "One person":
        cols = st.columns(len(GOALS))
        terms = []
        for j, (g, h) in enumerate(zip(GOALS, GOAL_HELP)):
            with cols[j]:
                w = persist(st.select_slider, g, f"s_one_{j}", "Moderately important",
                            WORD_LIST, help=h)
            terms.append(WORD_TO_CODE[w])
        opinions = {"Me": terms}
    else:
        st.caption("One row per stakeholder (e.g. operations, finance, maintenance). "
                   "Add or remove rows as needed.")
        group = persist_editor("group", DEF_GROUP, num_rows="dynamic", hide_index=True,
                               column_config=WORD_COLS)
        opinions = {str(r["Stakeholder"]): [WORD_TO_CODE[r[g]] for g in GOALS]
                    for _, r in group.dropna().iterrows()}

    with st.expander("🔧 Expert settings: fuzzy scale"):
        st.caption("Triangular fuzzy numbers (l, m, u) behind each importance word.")
        sc = persist_editor("scale", DEF_SCALE, hide_index=True, disabled=["Code", "Meaning"])
    scale = {r["Code"]: (float(r["l"]), float(r["m"]), float(r["u"])) for _, r in sc.iterrows()}
    scale_ok = all(0 <= l <= m <= u <= 1 for l, m, u in scale.values())
    if not scale_ok:
        st.error("Each fuzzy number needs 0 ≤ l ≤ m ≤ u ≤ 1.")
    if not opinions:
        st.error("Add at least one stakeholder.")
    weights = None
    if opinions and scale_ok:
        weights = aggregate_weights(opinions, scale)
        crisp = weights.mean(axis=1)
        st.plotly_chart(ui_charts.goal_weights_chart(GOALS, crisp / crisp.sum() * 100),
                        key="goal_w")

# =========================== ③ RECOMMENDATION ===========================
with tabs[2]:
    if not ready:
        st.info("Plan the strategies in tab ① first (at least two must be possible).")
    elif weights is None:
        st.info("Complete the priorities in tab ②.")
    else:
        ranking, norm, _ = fuzzy_topsis(matrix, CRITERIA_TYPE, weights)
        best = ranking.index[0]
        st.session_state.strat_best = best
        a = alts[best]
        with st.container(border=True):
            st.markdown(f"### 🏆 Recommended strategy: **{best}**")
            st.markdown(f"Safety buffer **{a['min_soc']:g} kWh** · spare energy "
                        f"**{a['reserve']:g} kWh** per bus · match score "
                        f"**{ranking['CC'].iloc[0] * 100:.0f}/100**")
            st.markdown(explain_choice(best, matrix))
        table = pd.DataFrame({
            "Rank": ranking["Rank"],
            "Match score": (ranking["CC"] * 100).round(1),
            "Daily cost (RM)": (matrix.iloc[:, 0] + matrix.iloc[:, 1]).reindex(ranking.index),
            "Safety buffer (kWh)": [alts[n]["min_soc"] for n in ranking.index],
            "Lowest battery (kWh)": matrix.iloc[:, 2].reindex(ranking.index),
            "Spare energy (kWh)": matrix.iloc[:, 3].reindex(ranking.index),
            "Grid load variation": matrix.iloc[:, 4].reindex(ranking.index),
        }, index=ranking.index).rename_axis("Strategy")
        c1, c2 = st.columns([3, 2])
        c1.dataframe(table.round(2), column_config={
            "Match score": st.column_config.ProgressColumn(format="%.1f", min_value=0,
                                                           max_value=100)})
        c2.plotly_chart(ui_charts.match_score_chart(list(ranking.index),
                                                    list(ranking["CC"] * 100), best),
                        key="match")
        if R["skipped"]:
            st.caption("Not possible with this fleet: " + ", ".join(R["skipped"]))

        st.divider()
        names = list(alts)
        pick = st.selectbox("Show the charging plan for strategy", names,
                            index=names.index(best))
        p = alts[pick]
        render_plan(p["scheduler"], p["best"], key=f"strat_{pick}",
                    exact_best=p["milp_opt"] if verify else None, safe_min=p["min_soc"],
                    show_comparison=False)

        with st.expander("🔬 Technical details (for analysts)"):
            st.markdown("**Alternatives (Hybrid MILP-ACO vs exact MILP)**")
            st.dataframe(alternatives_summary(alts).round(4))
            st.markdown("**Decision matrix**")
            st.dataframe(matrix.round(4))
            st.markdown("**Normalised matrix**")
            st.dataframe(norm.round(4))
            st.markdown("**Fuzzy TOPSIS (D+, D−, closeness coefficient CC)**")
            st.dataframe(ranking.round(4))
            st.markdown("**Aggregated fuzzy weights**")
            st.dataframe(pd.DataFrame(weights, index=CRITERIA, columns=["l", "m", "u"]).round(4))

# =========================== ④ STABILITY ===========================
with tabs[3]:
    st.markdown("Would the recommendation change if priorities were different? Each scenario "
                "below is a different set of priorities.")
    with st.expander("✏️ Edit scenarios"):
        scen = persist_editor("scenarios", DEF_SCEN, num_rows="dynamic", hide_index=True,
                              column_config=WORD_COLS)
    if not ready or weights is None:
        st.info("Plan the strategies (tab ①) and set priorities (tab ②) first.")
    else:
        scenarios = {"Your priorities": opinions}
        for _, r in scen.dropna().iterrows():
            scenarios[str(r["Scenario"])] = {"S": [WORD_TO_CODE[r[g]] for g in GOALS]}
        cc_t, rank_t = sensitivity(matrix, CRITERIA_TYPE, scenarios, scale)
        winners = rank_t.idxmin()
        ours = winners.iloc[0]
        n_win = int((winners == ours).sum())
        n_top3 = int((rank_t.loc[ours] <= 3).sum())
        total = len(winners)
        if n_win == total:
            st.success(f"✅ **Very stable.** {ours} is recommended in all {total} scenarios.")
        elif n_top3 >= 0.75 * total:
            st.success(f"✅ **Stable.** {ours} is the first choice in {n_win} of {total} "
                       f"scenarios and in the top 3 in {n_top3} of {total}.")
        else:
            st.warning(f"⚠️ **Depends on priorities.** {ours} is the first choice in {n_win} of "
                       f"{total} scenarios and in the top 3 in {n_top3}. Agree the priorities "
                       "with stakeholders before deciding.")
        c1, c2 = st.columns([2, 3])
        c1.dataframe(pd.DataFrame({"Recommended strategy": winners,
                                   f"Rank of {ours}": rank_t.loc[ours]}).rename_axis("Scenario"))
        c2.plotly_chart(charts.rank_heatmap(rank_t), key="rank_heat")

        ranking, norm, _ = fuzzy_topsis(matrix, CRITERIA_TYPE, weights)
        buf = io.BytesIO()
        with pd.ExcelWriter(buf, engine="openpyxl") as xw:
            table_all = alternatives_summary(alts)
            table_all.to_excel(xw, sheet_name="Strategies")
            matrix.to_excel(xw, sheet_name="Decision matrix")
            ranking.to_excel(xw, sheet_name="Ranking")
            pd.DataFrame({k: [WORDS[t] for t in v] for k, v in opinions.items()},
                         index=GOALS).to_excel(xw, sheet_name="Priorities")
            rank_t.to_excel(xw, sheet_name="Stability ranks")
            cc_t.to_excel(xw, sheet_name="Stability scores")
        st.download_button("⬇️ Download full decision report (Excel)", buf.getvalue(),
                           "strategy_decision_report.xlsx", type="primary")
