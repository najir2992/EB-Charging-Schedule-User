"""
friendly.py - plain-language helpers for industrial users.

PRESENTATION ONLY. Nothing here changes the optimisation: the schedules, costs and
rankings come unchanged from hybrid_core.py (Hybrid MILP-ACO) and fuzzy_core.py
(Fuzzy TOPSIS). This module only turns their results into words, clock times,
percentages and depot instructions.
"""

from __future__ import annotations

from datetime import datetime, time, timedelta

import numpy as np
import pandas as pd

# ---------------------------------------------------------------
# Plain-language names for the Fuzzy TOPSIS criteria and terms
# ---------------------------------------------------------------
GOALS = ["Low electricity cost", "Low battery wear", "Safe battery level",
         "Energy ready for tomorrow", "Smooth load on the grid"]
GOAL_HELP = [
    "C1 – money spent on electricity.",
    "C2 – battery degradation cost from charging.",
    "C3 – the lowest battery level any bus reaches during the day (higher is safer).",
    "C4 – average energy left at the end of the day above the normal target.",
    "C5 – how evenly chargers are used across the day (smoother is kinder to the grid).",
]
WORDS = {"VL": "Not important", "L": "Slightly important", "M": "Moderately important",
         "H": "Very important", "VH": "Extremely important"}
WORD_TO_CODE = {w: c for c, w in WORDS.items()}
WORD_LIST = list(WORDS.values())


# ---------------------------------------------------------------
# Time slots as clock times
# ---------------------------------------------------------------
def slot_labels(start: time, slot_hours: float, n: int) -> list[str]:
    t0 = datetime.combine(datetime.today(), start)
    step = timedelta(minutes=round(slot_hours * 60))
    return [f"{(t0 + k * step):%H:%M}–{(t0 + (k + 1) * step):%H:%M}" for k in range(n)]


# ---------------------------------------------------------------
# Data problems explained in plain words
# ---------------------------------------------------------------
def friendly_problems(d) -> list[str]:
    """Same checks as ProblemData.validate(), phrased with a suggested fix."""
    msgs = []
    B, T = d.num_buses, d.num_slots
    if (d.energy_consumption < 0).any():
        msgs.append("Some 'energy used on route' values are negative. Use 0 or more.")
    if not np.isin(d.bus_availability, [0, 1]).all():
        msgs.append("The 'at depot' timetable must contain only ticks or blanks.")
    for i in np.where(d.initial_energy > d.battery_capacity)[0]:
        msgs.append(f"**{d.bus_names[i]}** starts with {d.initial_energy[i]:g} kWh, more than "
                    f"the battery size ({d.battery_capacity:g} kWh). Lower the start-of-day "
                    f"battery or increase the battery size.")
    if msgs:
        return msgs
    req, avail = d.required_slots, d.bus_availability.sum(axis=1)
    for i in np.where(req > avail)[0]:
        msgs.append(f"**{d.bus_names[i]}** needs {req[i]} charging slot(s) to finish its routes "
                    f"and reach its end-of-day level, but is at the depot for only {avail[i]}. "
                    f"Give it more depot time, a higher start-of-day battery, or a lower "
                    f"end-of-day target.")
    if req.sum() > d.num_chargers * T:
        msgs.append(f"The fleet needs {req.sum()} charging slots in total, but "
                    f"{d.num_chargers} charger(s) × {T} slots give only {d.num_chargers * T}. "
                    f"Add chargers, add time slots, or reduce the energy needed.")
    if not msgs:  # anything else the engine reports
        msgs = d.validate()
    return msgs


# ---------------------------------------------------------------
# Plan quality in words
# ---------------------------------------------------------------
def plan_quality(cost: float, exact_best: float | None, lower_bound: float | None):
    """Returns (level, headline, detail). level: 'best' | 'good' | 'ok'."""
    if exact_best is not None and np.isfinite(exact_best):
        gap = (cost - exact_best) / exact_best * 100
        if gap < 1e-6:
            return ("best", "Best possible plan",
                    "An exact optimiser confirmed that no cheaper plan exists for these inputs.")
        return ("good" if gap < 1 else "ok", f"Within {gap:.2f}% of the best possible plan",
                f"The exact optimiser found a plan RM {cost - exact_best:.2f} cheaper. "
                f"Try 'Thorough' planning effort.")
    if lower_bound is not None and np.isfinite(lower_bound):
        gap = (cost - lower_bound) / cost * 100
        return ("good" if gap < 2 else "ok", f"At most {gap:.2f}% above the theoretical minimum",
                "The theoretical minimum is a lower limit that real plans usually cannot reach.")
    return ("ok", "Plan found", "")


# ---------------------------------------------------------------
# Depot instructions
# ---------------------------------------------------------------
def charger_board(schedule, bus_names, slot_names, num_chargers) -> pd.DataFrame:
    """Who plugs into which charger in every time slot.
    (Chargers are identical, so buses are simply numbered onto chargers 1..N.)"""
    rows = []
    for t, slot in enumerate(slot_names):
        buses = [bus_names[i] for i in np.where(schedule[:, t] == 1)[0]]
        rows.append([slot] + buses + ["—"] * (num_chargers - len(buses)))
    return pd.DataFrame(rows, columns=["Time"] + [f"Charger {k+1}" for k in range(num_chargers)]
                        ).set_index("Time")


def bus_plan(schedule, energy_profile, d, safe_min) -> pd.DataFrame:
    """One line per bus: when to plug in and how its battery behaves."""
    cap = d.battery_capacity
    lowest = energy_profile[:, 1:].min(axis=1)
    rows = []
    for i, name in enumerate(d.bus_names):
        slots = [d.slot_names[t] for t in np.where(schedule[i] == 1)[0]]
        margin = lowest[i] - safe_min
        status = "✅ OK" if margin >= 10 else ("🟡 Close to safe limit" if margin >= 0
                                               else "🔴 Below safe limit")
        rows.append({
            "Bus": name, "Plug in during": ", ".join(slots) or "No charging needed",
            "Charging sessions": len(slots),
            "Start battery %": round(energy_profile[i, 0] / cap * 100, 1),
            "Lowest battery %": round(lowest[i] / cap * 100, 1),
            "End-of-day battery %": round(energy_profile[i, -1] / cap * 100, 1),
            "Lowest (kWh)": round(lowest[i], 1), "Status": status})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------
# "Why planning matters": charge-on-arrival comparison
# ---------------------------------------------------------------
def charge_on_arrival(sched):
    """Simple rule many depots use: each bus takes the earliest free charger slots.
    Evaluated with the SAME cost/feasibility function as the optimiser."""
    d = sched.d
    x = np.zeros((d.num_buses, d.num_slots), dtype=int)
    used = np.zeros(d.num_slots, dtype=int)
    for i in range(d.num_buses):
        need = int(sched.required_slots[i])
        for t in range(d.num_slots):
            if need and d.bus_availability[i, t] and used[t] < d.num_chargers:
                x[i, t] = 1
                used[t] += 1
                need -= 1
    _, _, _, cost, _, _, _, feasible = sched.evaluate(x)
    unsafe = [d.bus_names[i] for i in range(d.num_buses) if not sched.bus_is_feasible(x, i)]
    return {"cost": cost, "feasible": feasible, "unsafe_buses": unsafe}


# ---------------------------------------------------------------
# Strategy comparison in words
# ---------------------------------------------------------------
def explain_choice(best: str, matrix: pd.DataFrame) -> str:
    """One-paragraph explanation of the recommended strategy vs the cheapest one."""
    cost = matrix.iloc[:, 0] + matrix.iloc[:, 1]
    cheapest = cost.idxmin()
    b = matrix.loc[best]
    parts = [f"Daily cost **RM {cost[best]:,.2f}**"]
    if best == cheapest:
        parts.append("the **cheapest** of all strategies")
    else:
        extra = cost[best] - cost[cheapest]
        parts.append(f"RM {extra:,.2f} more per day than the cheapest strategy "
                     f"({cheapest}, RM {cost[cheapest]:,.2f})")
    reasons = []
    c = matrix.loc[cheapest]
    if b.iloc[2] > c.iloc[2] + 1e-9:
        reasons.append(f"keeps every bus above **{b.iloc[2]:.1f} kWh** "
                       f"(vs {c.iloc[2]:.1f} kWh)")
    if b.iloc[3] > c.iloc[3] + 1e-9:
        reasons.append(f"leaves **{b.iloc[3]:.1f} kWh** extra per bus for tomorrow "
                       f"(vs {c.iloc[3]:.1f} kWh)")
    if b.iloc[4] < c.iloc[4] - 1e-9:
        reasons.append("spreads charger use more evenly over the day")
    text = ", ".join(parts) + "."
    if reasons and best != cheapest:
        text += " In return it " + "; ".join(reasons) + "."
    return text
