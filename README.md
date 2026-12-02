# E-Bus Depot Charging Planner — industrial edition

A user-friendly version of the Hybrid MILP–ACO and Hybrid MILP–ACO + Fuzzy TOPSIS system,
for depot managers and planners who are not optimisation experts.

## Run
```bash
pip install -r requirements.txt
streamlit run Fullapp.py
```
Default login: **admin / admin123**. Change it in **My account** straight away.

## What is unchanged
`hybrid_core.py` and `fuzzy_core.py` (the mathematics) are identical to the research
version. You can check this with `MATH_CHECKSUMS.txt` (`md5sum -c MATH_CHECKSUMS.txt`).
With the example depot the system gives the thesis results: RM 692.10 (best possible
plan), strategies A1–A8 = RM 692.10 … 795.60, and A4 recommended (CC 0.5892).

## What is new for industrial users
| Research version                 | Industrial edition                                        |
|----------------------------------|-----------------------------------------------------------|
| Normal Schedule                  | **Daily Charging Plan**                                   |
| Advanced Schedule (Fuzzy)        | **Compare Strategies**                                    |
| t1…t8                            | Real clock times (start time + slot length)               |
| kWh per slot                     | Charger power (kW) × slot length (h)                      |
| ACO/MILP parameters in sidebar   | "Planning effort: Fast / Balanced / Thorough"; expert settings hidden |
| Objective, LP gap                | "Best possible plan" / "within x % of the best"            |
| 0/1 schedule matrix              | **Depot instructions**: which bus on which charger, when  |
| SOC in kWh                       | Battery % with the safe level shaded                       |
| Policies, min SOC, reserve       | Strategies, safety buffer, spare energy                   |
| C1–C5 criteria                   | Plain goals: low electricity cost, low battery wear, safe battery level, energy ready for tomorrow, smooth grid load |
| VL, L, M, H, VH                  | "Not important" … "Extremely important"                    |
| Closeness coefficient            | Match score 0–100 + a written explanation of the choice    |
| Sensitivity table                | "Stable / depends on priorities" verdict                   |
| manage_users.py only             | **My account** page: change password; admins add/remove users |
| Technical error messages         | Plain messages with a suggested fix                        |
| Technical tables                 | Still available under "Technical details (for analysts)"   |

"Why planning matters" compares the plan with charging each bus as soon as it arrives,
using the same cost and feasibility function as the optimiser (presentation only).

## Files
```
Fullapp.py                    entry point: login + navigation
views/home.py                 welcome page and depot summary
views/daily_plan.py           Daily Charging Plan (Hybrid MILP-ACO)
views/compare_strategies.py   Compare Strategies (Hybrid MILP-ACO + Fuzzy TOPSIS)
views/help.py                 guide, glossary, FAQ
views/account.py              password change, user management
fleet_setup.py                step-by-step depot/fleet data entry
plan_view.py                  plan display: depot instructions, timeline, battery %, Excel
friendly.py                   plain-language wording, clock times, explanations
ui_charts.py                  extra charts (battery %, match score, goal weights)
hybrid_core.py, fuzzy_core.py MATHEMATICS (unchanged)
charts.py, state.py, data_input.py, auth.py, manage_users.py, users.json  (as before)
```
Excel templates are compatible with the research version.
