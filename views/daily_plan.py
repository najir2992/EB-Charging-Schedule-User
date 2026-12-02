"""Daily Charging Plan - Hybrid MILP-ACO in plain language."""

import numpy as np
import pandas as pd
import streamlit as st

import charts
from fleet_setup import fingerprint, render_fleet_setup, show_readiness
from hybrid_core import HybridParams, HybridScheduler
from plan_view import render_plan
from state import get_value, persist

EFFORT = {"Fast": 1, "Balanced": 3, "Thorough": 5}

st.title("🗓️ Daily Charging Plan")
st.caption("Find the lowest-cost charging plan that keeps every bus safely charged.")

with st.expander("ℹ️ How to use this page"):
    st.markdown("""
1. **Set up** your depot, buses, routes and tariff in tab ①. The example depot is pre-loaded.
2. Go to tab ② and press **Create charging plan**.
3. Read the **depot instructions** and download them as Excel for the shift team.
""")

tab_setup, tab_plan = st.tabs(["① Set up depot & fleet", "② Create & view plan"])

with tab_setup:
    data, problems = render_fleet_setup("daily")

with tab_plan:
    ready = data is not None and show_readiness(data, problems)

    c1, c2 = st.columns([2, 3])
    with c1:
        effort = persist(st.segmented_control, "Planning effort", "d_effort", "Balanced",
                         list(EFFORT), help="More effort = more independent search attempts. "
                         "Balanced is enough for most depots.")
        effort = effort or "Balanced"
        verify = persist(st.toggle, "Double-check with the exact optimiser (recommended)",
                         "d_verify", True,
                         help="Confirms whether the plan is the best possible. Adds a few "
                              "seconds for normal fleet sizes.")
    with c2:
        with st.expander("🔧 Expert settings (optional)"):
            st.caption("Settings of the Hybrid MILP-ACO method. The defaults are the values "
                       "used and validated in the research study. You normally do not need "
                       "to change them.")
            e = st.columns(3)
            with e[0]:
                ants = persist(st.number_input, "Ants per iteration", "d_ants", 30, 5, 200)
                iters = persist(st.number_input, "Max iterations", "d_iters", 100, 10, 1000)
                patience = persist(st.number_input, "Stop after N iterations without "
                                   "improvement", "d_pat", 20, 1, 500)
            with e[1]:
                alpha = persist(st.number_input, "α pheromone weight", "d_alpha", 1.0, 0.0, 5.0,
                                step=0.1)
                beta = persist(st.number_input, "β price weight", "d_beta", 2.0, 0.0, 5.0,
                               step=0.1)
                rho = persist(st.number_input, "ρ evaporation", "d_rho", 0.3, 0.01, 0.99,
                              step=0.05)
            with e[2]:
                use_lp = persist(st.checkbox, "H1 LP-guided start", "d_h1", True)
                use_lns = persist(st.checkbox, "H2 MILP local improvement", "d_h2", True)
                seed = persist(st.number_input, "Random seed", "d_seed", 100, 0, 100000)

    params = HybridParams(num_ants=int(ants), num_iterations=int(iters), alpha=alpha, beta=beta,
                          rho=rho, patience=int(patience), use_lp_init=use_lp,
                          use_milp_lns=use_lns)
    go = st.button("🚀 Create charging plan", type="primary", disabled=not ready)

    if go:
        sched = HybridScheduler(data, params)
        n = EFFORT[effort]
        with st.status("Creating the charging plan…", expanded=True) as status:
            st.write("Estimating the lowest possible cost…")
            sched.solve_lp_bound()
            bar, info = st.progress(0.0), st.empty()
            results = []
            for r in range(n):
                def cb(it, total, best_obj, gap, r=r):
                    bar.progress(min(1.0, (r + it / total) / n))
                    txt = f"best so far RM {best_obj:,.2f}" if np.isfinite(best_obj) else \
                        "looking for a first valid plan"
                    info.write(f"Search attempt {r + 1} of {n} · {txt}")
                results.append(sched.run(int(seed) + r, progress_callback=cb))
            exact = None
            if verify:
                st.write("Double-checking with the exact optimiser…")
                exact = sched.solve_full_milp()
            bar.progress(1.0)
            status.update(label="Charging plan ready", state="complete", expanded=False)
        st.session_state.daily_results = dict(sched=sched, results=results, exact=exact,
                                              fp=fingerprint(data))

    R = st.session_state.get("daily_results")
    if R is not None:
        if data is not None and R["fp"] != fingerprint(data):
            st.warning("⚠️ The depot data has changed since this plan was made. Press "
                       "**Create charging plan** again to update it.")
        sched, results = R["sched"], R["results"]
        ok = [r for r in results if r["schedule"] is not None]
        if not ok:
            st.error("No valid plan was found. Try **Thorough** planning effort, or check "
                     "that buses have enough time at the depot.")
        else:
            best = min(ok, key=lambda r: r["objective"])
            exact_best = R["exact"][1] if R["exact"] else None
            st.divider()
            render_plan(sched, best, key="daily", exact_best=exact_best,
                        title="Your charging plan")

            with st.expander("🔬 Technical details (for analysts)"):
                df = pd.DataFrame([{
                    "Attempt": i + 1, "Seed": r["seed"], "Cost RM": r["objective"],
                    "Gap to LP bound %": r["lb_gap"], "Iterations": r["iterations_used"],
                    "Sub-MILPs": r["sub_milps"], "Time s": r["computation_time"]}
                    for i, r in enumerate(results)])
                st.dataframe(df.round(4), hide_index=True)
                bi = int(np.nanargmin([r["objective"] for r in results]))
                st.plotly_chart(charts.convergence_chart(results, bi, exact_best,
                                                         sched.LP_BOUND), key="daily_conv")
                st.caption(f"Method: {params.mode} · LP lower bound RM {sched.LP_BOUND:.2f}"
                           + (f" · exact MILP RM {exact_best:.2f} in {R['exact'][3]:.2f} s"
                              if R["exact"] else ""))
