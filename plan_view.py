"""plan_view.py - shows one charging plan in operational, plain-language form."""

import io

import numpy as np
import pandas as pd
import streamlit as st

import charts
import ui_charts
from friendly import bus_plan, charge_on_arrival, charger_board, plan_quality


CHECK_WORDS = {
    "Minimum energy satisfied": "No bus drops below the safe battery level",
    "Maximum energy satisfied": "No battery is ever over-filled",
    "Final energy satisfied": "Every bus ends the day with its required battery level",
    "Charger capacity satisfied": "Never more buses charging than chargers available",
    "Bus availability satisfied": "Buses only charge while they are at the depot",
    "Required charging slots satisfied": "Every bus gets enough charging sessions",
}


def render_plan(sched, best, key, exact_best=None, safe_min=None, title=None,
                show_comparison=True):
    """sched: HybridScheduler used; best: its best run result dict."""
    d = sched.d
    safe_min = d.min_energy if safe_min is None else safe_min
    s, ep = best["schedule"], best["energy_profile"]
    if title:
        st.subheader(title)

    # ---- headline ----
    level, head, detail = plan_quality(best["objective"], exact_best, sched.LP_BOUND)
    icon = {"best": "🏆", "good": "✅", "ok": "ℹ️"}[level]
    k = st.columns(5)
    k[0].metric("Daily charging cost", f"RM {best['objective']:,.2f}")
    k[1].metric("Electricity", f"RM {best['charging_cost']:,.2f}")
    k[2].metric("Battery wear", f"RM {best['degradation_cost']:,.2f}")
    k[3].metric("Charging sessions", int(s.sum()))
    k[4].metric("Busiest time", d.slot_names[int(s.sum(axis=0).argmax())],
                f"{int(s.sum(axis=0).max())} of {d.num_chargers} chargers", delta_color="off")
    (st.success if level != "ok" else st.info)(f"{icon} **{head}.** {detail}")

    if show_comparison:
        base = charge_on_arrival(sched)
        if not base["feasible"]:
            n = len(base["unsafe_buses"])
            st.warning(
                f"**Why planning matters:** if every bus simply charged as soon as it arrived, "
                f"**{n} bus{'es' if n != 1 else ''}** ({', '.join(base['unsafe_buses'][:6])}"
                f"{'…' if n > 6 else ''}) would break a battery rule (fall below the safe "
                f"level, overfill, or miss the end-of-day target). This plan keeps every bus "
                f"within the rules.")
        elif base["cost"] > best["objective"] + 1e-6:
            save = base["cost"] - best["objective"]
            st.info(f"💰 **Saving:** RM {save:,.2f} per day ({save / base['cost']:.1%}) compared "
                    f"with charging each bus as soon as it arrives "
                    f"(≈ RM {save * 365:,.0f} per year).")

    board = charger_board(s, d.bus_names, d.slot_names, d.num_chargers)
    per_bus = bus_plan(s, ep, d, safe_min)

    t1, t2, t3, t4 = st.tabs(["📋 Depot instructions", "🗓️ Timeline", "🔋 Battery levels",
                              "⚡ Chargers & tariff"])
    with t1:
        st.markdown("**Which bus goes on which charger** (chargers are interchangeable).")
        st.dataframe(board)
        st.markdown("**Plan for each bus**")
        st.dataframe(per_bus.drop(columns=["Lowest (kWh)"]), hide_index=True, column_config={
            c: st.column_config.ProgressColumn(c, format="%.0f%%", min_value=0, max_value=100)
            for c in ["Start battery %", "Lowest battery %", "End-of-day battery %"]})
    with t2:
        st.plotly_chart(charts.schedule_heatmap(s, d.bus_availability, d.bus_names,
                                                d.slot_names, d.electricity_price),
                        key=f"{key}_heat")
    with t3:
        pick = st.multiselect("Highlight buses", d.bus_names, key=f"{key}_hl",
                              placeholder="All buses")
        st.plotly_chart(ui_charts.battery_percent_chart(ep, d.bus_names, d.slot_names,
                                                        d.battery_capacity, safe_min,
                                                        pick or None), key=f"{key}_bat")
        low = per_bus.nsmallest(3, "Lowest (kWh)")
        st.caption("Lowest battery moments: " + ", ".join(
            f"{r['Bus']} {r['Lowest (kWh)']:g} kWh ({r['Lowest battery %']:g}%)"
            for _, r in low.iterrows()) + f". Safe minimum: {safe_min:g} kWh.")
    with t4:
        st.plotly_chart(charts.charger_utilisation_chart(s, d.slot_names, d.electricity_price,
                                                         d.num_chargers), key=f"{key}_util")
        st.caption("Good plans charge mostly when electricity is cheap, without exceeding the "
                   "number of chargers.")

    with st.expander("✔️ Safety checks"):
        for name, ok in sched.feasibility_checks(s, ep).items():
            st.write(("✅ " if ok else "❌ ") + CHECK_WORDS.get(name, name))

    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as xw:
        board.to_excel(xw, sheet_name="Depot instructions")
        per_bus.to_excel(xw, sheet_name="Bus plan", index=False)
        pd.DataFrame(np.round(ep, 1), index=d.bus_names,
                     columns=["Start"] + d.slot_names).to_excel(xw, sheet_name="Battery kWh")
        pd.DataFrame(s, index=d.bus_names, columns=d.slot_names).to_excel(
            xw, sheet_name="Schedule (1=charge)")
        pd.DataFrame({"Item": ["Daily cost (RM)", "Electricity (RM)", "Battery wear (RM)",
                               "Plan quality"],
                      "Value": [round(best["objective"], 2), round(best["charging_cost"], 2),
                                round(best["degradation_cost"], 2), head]}).to_excel(
            xw, sheet_name="Summary", index=False)
    st.download_button("⬇️ Download plan for the depot (Excel)", buf.getvalue(),
                       f"charging_plan_{key}.xlsx", type="primary", key=f"{key}_dl")
