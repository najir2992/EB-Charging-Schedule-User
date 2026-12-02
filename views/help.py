"""Help page - quick guide, glossary, FAQ."""

import streamlit as st

st.title("❓ Help")

t1, t2, t3 = st.tabs(["Quick guide", "Glossary", "Questions"])

with t1:
    st.markdown("""
### Daily Charging Plan
1. Open **Daily Charging Plan → ① Set up depot & fleet**.
2. **Depot and batteries:** number of buses and chargers, charger power, when the day starts,
   slot length, battery size and the safe minimum battery level.
3. **Buses:** rename them to your fleet numbers; enter the battery level at the start of the day
   and the level required at the end of the day.
4. **Daily routes:** tick when each bus is at the depot; enter the energy used while driving.
5. **Tariff:** the electricity price in each time slot.
6. Go to **② Create & view plan** and press **Create charging plan**.
7. Download the **depot instructions** (Excel) for the shift team.

### Compare Strategies
1. Uses the same depot data. Edit the list of strategies if needed and press
   **Plan all strategies**.
2. In **Priorities**, choose how important each goal is.
3. **Recommendation** shows the best-matching strategy and its plan.
4. **Stability** shows whether the choice holds when priorities change.

### Saving your data
Use **Download as Excel template** in the setup page to save your depot data, and
**Import** to load it next time.
""")

with t2:
    st.markdown("""
| Term | Meaning |
|---|---|
| **kWh** | Kilowatt-hour, the amount of energy in a battery (like litres of fuel). |
| **kW** | Kilowatt, how fast a charger delivers energy. 30 kW for 2 hours = 60 kWh. |
| **Battery %, SOC** | State of charge: how full the battery is (kWh ÷ battery size). |
| **Time slot** | A block of time (e.g. 06:00–08:00). A bus charges for a whole slot or not at all. |
| **Charging session** | One bus on one charger for one time slot. |
| **Safe minimum battery** | No bus may go below this level at any time. |
| **Tariff** | Electricity price per kWh, which can differ by time of day. |
| **Battery wear cost** | Estimated cost of battery ageing caused by charging. |
| **Safety buffer** | A strategy's minimum battery level (higher = safer, but costs more). |
| **Spare energy** | Extra energy each bus keeps at the end of the day for tomorrow. |
| **Grid load variation** | How unevenly chargers are used through the day (lower = smoother). |
| **Match score** | 0–100, how close a strategy is to the ideal for your priorities. |
| **Exact optimiser** | A solver that can prove whether a plan is the cheapest possible. |
""")

with t3:
    with st.expander("Why does the plan not charge every bus as soon as it arrives?"):
        st.markdown("Charging on arrival often uses expensive time slots, and can over-book "
                    "chargers later in the day. The planner moves charging to cheaper slots "
                    "while keeping every bus above the safe level.")
    with st.expander("What does 'Best possible plan' mean?"):
        st.markdown("The exact optimiser checked every possibility and confirmed that no "
                    "cheaper plan exists for your inputs.")
    with st.expander("The page says a bus 'needs more charging slots than it is at the depot'."):
        st.markdown("That bus cannot get enough energy in the time it is parked. Give it more "
                    "depot time, start the day with more battery, or lower its end-of-day "
                    "target.")
    with st.expander("Which planning effort should I choose?"):
        st.markdown("**Balanced** suits most depots. Use **Fast** for quick what-if checks, "
                    "and **Thorough** for final plans or large fleets.")
    with st.expander("Why is the recommended strategy not the cheapest?"):
        st.markdown("Because your priorities also value safety, battery life, readiness for "
                    "tomorrow or a smooth grid load. The recommendation explains what you get "
                    "for the extra cost.")
    with st.expander("Is my data saved?"):
        st.markdown("Data stays while you are logged in. Download it as Excel to keep it, and "
                    "import it next time.")
