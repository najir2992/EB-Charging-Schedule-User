"""
fleet_setup.py - step-by-step, plain-language data entry for depot staff.

Builds exactly the same ProblemData as before (so the optimiser is unchanged), but asks
for it in everyday terms: bus IDs, clock times, charger power in kW, battery in kWh/%.
Energy per charging slot = charger power (kW) x slot length (h).
"""

from datetime import time

import pandas as pd
import streamlit as st

from data_input import excel_to_data, fingerprint, frames_to_data, frames_to_excel, resize
from friendly import friendly_problems, slot_labels
from hybrid_core import ProblemData, default_data
from state import get_table, get_value, persist, persist_editor, set_table, set_value

TABLES = ["buses", "prices", "consumption", "availability"]
DEFAULT_START, DEFAULT_SLOT_H = time(6, 0), 2.0


# ---------------- loading / reading ----------------
def _relabel(frames, bus_names, labels):
    f = {k: v.copy() for k, v in frames.items()}
    f["buses"]["Bus"] = bus_names
    f["prices"]["Slot"] = labels
    for k in ("consumption", "availability"):
        f[k].index, f[k].columns = list(bus_names), list(labels)
    return f


def load_fleet(d: ProblemData, keep_clock=True):
    """Put a ProblemData into the setup tables (example data or an uploaded file)."""
    start = get_value("start_time", DEFAULT_START) if keep_clock else DEFAULT_START
    hours = get_value("slot_hours", DEFAULT_SLOT_H) if keep_clock else DEFAULT_SLOT_H
    labels = slot_labels(start, hours, d.num_slots)
    frames = {
        "buses": pd.DataFrame({"Bus": d.bus_names,
                               "Initial Energy (kWh)": d.initial_energy,
                               "Target Energy (kWh)": d.target_energy}),
        "prices": pd.DataFrame({"Slot": labels, "Price (RM/kWh)": d.electricity_price}),
        "consumption": pd.DataFrame(d.energy_consumption, index=d.bus_names, columns=labels),
        "availability": pd.DataFrame(d.bus_availability.astype(bool), index=d.bus_names,
                                     columns=labels),
    }
    for k, v in frames.items():
        set_table(k, v)
    set_value("start_time", start)
    set_value("slot_hours", float(hours))
    set_value("n_buses", d.num_buses)
    set_value("n_slots", d.num_slots)
    set_value("num_chargers", int(d.num_chargers))
    set_value("charger_kw", float(d.charger_power) / float(hours))
    set_value("battery_capacity", float(d.battery_capacity))
    set_value("min_energy", float(d.min_energy))
    set_value("degradation_cost_per_kWh", float(d.degradation_cost_per_kWh))


def ensure_fleet():
    if get_table("buses") is None:
        load_fleet(default_data(), keep_clock=False)


def system_values() -> dict:
    return {"num_chargers": int(get_value("num_chargers")),
            "charger_power": float(get_value("charger_kw")) * float(get_value("slot_hours")),
            "battery_capacity": float(get_value("battery_capacity")),
            "min_energy": float(get_value("min_energy")),
            "degradation_cost_per_kWh": float(get_value("degradation_cost_per_kWh"))}


def current_fleet() -> ProblemData:
    """The fleet data as last entered (usable on any page)."""
    ensure_fleet()
    return frames_to_data({k: get_table(k) for k in TABLES}, system_values())


# ---------------- the setup screen ----------------
def render_fleet_setup(prefix: str):
    """Draws the 4 setup steps. Returns (ProblemData or None, list of plain-language problems)."""
    ensure_fleet()

    with st.expander("📂 Load example data · import / export Excel", expanded=False):
        c1, c2 = st.columns([1, 2])
        if c1.button("Load example depot (15 buses)", key=f"{prefix}_example"):
            load_fleet(default_data())
            st.rerun()
        up = c2.file_uploader("Import an Excel file (use the template from 'Download')",
                              type=["xlsx"], key=f"{prefix}_upload")
        if up is not None and st.session_state.get("last_upload") != up.file_id:
            try:
                load_fleet(excel_to_data(up))
                st.session_state.last_upload = up.file_id
                st.rerun()
            except Exception as e:
                st.error(f"Could not read this file. Please use the downloaded template. ({e})")
        export_slot = c1.empty()

    # ---- Step 1 ----
    with st.container(border=True):
        st.markdown("#### ① Depot and batteries")
        c = st.columns(4)
        with c[0]:
            n_buses = persist(st.number_input, "Number of buses", "n_buses", 15, 1, 200,
                              help="How many electric buses are planned today.")
            num_ch = persist(st.number_input, "Number of chargers", "num_chargers", 6, 1, 200,
                             help="Chargers that can be used at the same time.")
        with c[1]:
            kw = persist(st.number_input, "Charger power (kW)", "charger_kw", 15.0, 1.0, 1000.0,
                         step=5.0, help="Power delivered by one charger to one bus.")
            cap = persist(st.number_input, "Battery size (kWh)", "battery_capacity", 120.0,
                          10.0, 2000.0, step=10.0, help="Usable battery capacity of one bus.")
        with c[2]:
            start = persist(st.time_input, "Day starts at", "start_time", DEFAULT_START,
                            step=900, help="Start time of the first time slot.")
            hours = persist(st.number_input, "Length of each time slot (hours)", "slot_hours",
                            DEFAULT_SLOT_H, 0.25, 12.0, step=0.25,
                            help="The day is divided into equal slots. A bus either charges "
                                 "for a whole slot or not at all.")
        with c[3]:
            n_slots = persist(st.number_input, "Number of time slots", "n_slots", 8, 2, 96,
                              help="How many slots make up the planning day.")
            safe = persist(st.number_input, "Safe minimum battery (kWh)", "min_energy", 20.0,
                           0.0, 2000.0, step=1.0,
                           help="No bus may drop below this level at any time.")
        wear = persist(st.number_input, "Battery wear cost (RM per kWh charged)",
                       "degradation_cost_per_kWh", 0.05, 0.0, 5.0, step=0.01,
                       help="Estimated battery ageing cost for every kWh charged.")
        labels = slot_labels(start, hours, n_slots)
        st.info(f"Each charging slot gives a bus **{kw * hours:g} kWh** "
                f"({kw:g} kW × {hours:g} h). Planning day: **{labels[0].split('–')[0]} → "
                f"{labels[-1].split('–')[1]}**. Safe minimum = "
                f"**{safe / cap * 100:.0f}%** of the battery.")

    # ---- Step 2 ----
    with st.container(border=True):
        st.markdown("#### ② Buses")
        st.caption("Rename buses to your own fleet numbers. Enter battery energy in kWh; the "
                   "percentage is shown on the right.")
        left, right = st.columns([3, 2])
        with left:
            buses = persist_editor(
                "buses", get_table("buses"), hide_index=True,
                column_config={
                    "Bus": st.column_config.TextColumn("Bus ID", required=True),
                    "Initial Energy (kWh)": st.column_config.NumberColumn(
                        "Battery at start of day (kWh)", min_value=0.0, format="%.1f"),
                    "Target Energy (kWh)": st.column_config.NumberColumn(
                        "Required at end of day (kWh)", min_value=0.0, format="%.1f")})
        with right:
            view = pd.DataFrame({
                "Bus ID": buses["Bus"],
                "Start %": buses["Initial Energy (kWh)"] / cap * 100,
                "End target %": buses["Target Energy (kWh)"] / cap * 100})
            st.dataframe(view, hide_index=True, column_config={
                "Start %": st.column_config.ProgressColumn(format="%.0f%%", min_value=0,
                                                           max_value=100),
                "End target %": st.column_config.ProgressColumn(format="%.0f%%", min_value=0,
                                                                max_value=100)})

    # ---- Step 3 ----
    with st.container(border=True):
        st.markdown("#### ③ Daily routes")
        st.caption("Tip: you can copy cells from Excel and paste them here (Ctrl+V).")
        st.markdown("**When is each bus at the depot?** Ticked = parked at the depot and "
                    "able to charge.")
        availability = persist_editor("availability", get_table("availability"))
        st.markdown("**Energy used on route in each time slot (kWh).** Use 0 when the bus is "
                    "not driving.")
        consumption = persist_editor("consumption", get_table("consumption"))

    # ---- Step 4 ----
    with st.container(border=True):
        st.markdown("#### ④ Electricity tariff")
        left, right = st.columns([2, 3])
        with left:
            prices = persist_editor(
                "prices", get_table("prices"), hide_index=True, disabled=["Slot"],
                column_config={"Slot": st.column_config.TextColumn("Time"),
                               "Price (RM/kWh)": st.column_config.NumberColumn(
                                   "Price (RM per kWh)", min_value=0.0, format="%.3f")})
        with right:
            st.bar_chart(prices.set_index("Slot")["Price (RM/kWh)"], height=230,
                         x_label="Time", y_label="RM per kWh", color="#2a9d8f")

    # ---- keep tables consistent with the settings above ----
    edited = {"buses": buses, "prices": prices, "consumption": consumption,
              "availability": availability}
    names = buses["Bus"].astype(str).str.strip()
    if names.eq("").any() or names.duplicated().any() or buses["Bus"].isna().any():
        return None, ["Every bus needs a unique, non-empty Bus ID."]
    if n_buses != len(buses) or n_slots != len(prices):
        resized = resize(edited, n_buses, n_slots)
        resized = _relabel(resized, resized["buses"]["Bus"].astype(str).tolist(), labels)
        for k, v in resized.items():
            set_table(k, v)
        st.rerun()
    if (prices["Slot"].tolist() != labels or list(consumption.columns) != labels
            or list(consumption.index) != names.tolist()
            or list(availability.index) != names.tolist()):
        for k, v in _relabel(edited, names.tolist(), labels).items():
            set_table(k, v)
        st.rerun()
    if buses.isna().any().any() or prices.isna().any().any() or consumption.isna().any().any():
        return None, ["Some cells are empty. Please fill in every value."]

    data = frames_to_data(edited, system_values())
    export_slot.download_button("⬇️ Download as Excel template",
                                frames_to_excel(edited, system_values()),
                                "depot_input.xlsx", key=f"{prefix}_export")
    return data, friendly_problems(data)


def show_readiness(data, problems):
    """Green/red box summarising whether the data can be planned."""
    if problems:
        st.error("**Please fix the following before planning:**\n\n" +
                 "\n".join(f"- {p}" for p in problems))
        return False
    req = int(data.required_slots.sum())
    capacity = data.num_chargers * data.num_slots
    st.success(f"✅ **Ready to plan.** The fleet needs **{req}** charging sessions; the depot "
               f"can provide up to **{capacity}** ({req / capacity:.0%} of charger capacity "
               f"will be used).")
    return True


__all__ = ["render_fleet_setup", "show_readiness", "current_fleet", "ensure_fleet",
           "fingerprint"]
