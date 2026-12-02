"""Home page."""

import streamlit as st

from fleet_setup import current_fleet

user = st.session_state.user
P = st.session_state["_pages"]

st.title("⚡ E-Bus Depot Charging Planner")
st.markdown(f"#### Welcome, {user['name']} 👋")
st.markdown("Plan **when each electric bus should charge** so that every bus completes its "
            "routes safely, chargers are never over-booked, and the electricity bill stays "
            "as low as possible.")

c1, c2, c3 = st.columns(3)
with c1.container(border=True, height=250):
    st.markdown("### 🗓️ Daily Charging Plan")
    st.markdown("Get today's **lowest-cost** charging plan, with clear instructions for the "
                "depot team: which bus, which charger, what time.")
    st.page_link(P["daily"], label="Plan today's charging →")
with c2.container(border=True, height=250):
    st.markdown("### 🏆 Compare Strategies")
    st.markdown("Compare safer strategies (bigger battery buffers, spare energy for tomorrow) "
                "and get a **recommendation** that matches your organisation's priorities.")
    st.page_link(P["compare"], label="Compare strategies →")
with c3.container(border=True, height=250):
    st.markdown("### ❓ Help")
    st.markdown("A short guide, a glossary of terms (kWh, SOC, tariff…) and answers to "
                "common questions.")
    st.page_link(P["help"], label="Open help →")

st.subheader("Your depot at a glance")
try:
    d = current_fleet()
    m = st.columns(5)
    m[0].metric("Buses", d.num_buses)
    m[1].metric("Chargers", d.num_chargers)
    m[2].metric("Planning day", f"{d.slot_names[0].split('–')[0]}–"
                                f"{d.slot_names[-1].split('–')[1]}")
    m[3].metric("Charging sessions needed", int(d.required_slots.sum()))
    m[4].metric("Tariff range (RM/kWh)",
                f"{d.electricity_price.min():.2f}–{d.electricity_price.max():.2f}")
except Exception:
    st.caption("Depot data is being edited.")

R = st.session_state.get("daily_results")
if R:
    ok = [r for r in R["results"] if r["schedule"] is not None]
    if ok:
        st.info(f"Latest daily plan: **RM {min(r['objective'] for r in ok):,.2f}** per day.")
if st.session_state.get("strat_best"):
    st.info(f"Latest recommended strategy: **{st.session_state.strat_best}**.")

with st.expander("How does the planner work?"):
    st.markdown("""
The planner combines two proven techniques:

- **Ant Colony Optimisation**: many virtual "ants" try different charging plans and learn
  from each other which time slots work best, much like ants finding the shortest path to food.
- **Mathematical optimisation (MILP)**: an exact solver guides the ants and improves their
  plans, and can confirm when a plan is the best possible.

For strategy comparison, a **Fuzzy TOPSIS** decision method turns everyday words such as
*"very important"* into a fair score, and finds the strategy closest to the ideal for
your priorities.
""")
    st.graphviz_chart("""
digraph { rankdir=LR; bgcolor="transparent";
  node [shape=box, style="rounded,filled", fillcolor="#e9f5f3", color="#2a9d8f",
        fontname="Helvetica", fontsize=11];
  a [label="Your depot data\\nbuses · routes · tariff"];
  b [label="Planner\\n(ants + exact solver)"];
  c [label="Lowest-cost plan\\n+ depot instructions", fillcolor="#2a9d8f", fontcolor="white"];
  d [label="Several safety\\nstrategies"];
  e [label="Your priorities\\n(in words)"];
  f [label="Recommended\\nstrategy", fillcolor="#2a9d8f", fontcolor="white"];
  a -> b -> c; a -> d -> b; c -> f [style=dashed]; e -> f;
}""")
