"""
Fullapp.py - E-Bus Depot Charging Planner (industrial, user-friendly edition).

    streamlit run Fullapp.py

The mathematics is unchanged: hybrid_core.py (Hybrid MILP-ACO) and fuzzy_core.py
(Fuzzy TOPSIS) are identical to the research version. Only the interface is simplified.
"""

from pathlib import Path

import streamlit as st

import auth

st.set_page_config(page_title="E-Bus Depot Charging Planner", page_icon="⚡", layout="wide")

BASE = Path(__file__).resolve().parent
PAGE_FILES = {
    "home": BASE / "views" / "home.py",
    "daily": BASE / "views" / "daily_plan.py",
    "compare": BASE / "views" / "compare_strategies.py",
    "help": BASE / "views" / "help.py",
    "account": BASE / "views" / "account.py",
}


def missing_files_page():
    st.error("Some files of the system are missing, so the pages cannot be opened.")
    st.markdown("**Missing:**\n" + "\n".join(
        f"- `{p.relative_to(BASE).as_posix()}`" for p in PAGE_FILES.values() if not p.exists()))
    st.markdown("All page files must be in a folder named **`views`** next to this main file.")


user = auth.current_user()

if user is None:
    pg = st.navigation([st.Page(auth.login_form, title="Log in", icon="🔒")],
                       position="hidden")
elif not all(p.exists() for p in PAGE_FILES.values()):
    pg = st.navigation([st.Page(missing_files_page, title="Setup problem", icon="⚠️")],
                       position="hidden")
else:
    pages = {
        "home": st.Page(PAGE_FILES["home"], title="Home", icon="🏠", default=True),
        "daily": st.Page(PAGE_FILES["daily"], title="Daily Charging Plan", icon="🗓️"),
        "compare": st.Page(PAGE_FILES["compare"], title="Compare Strategies", icon="🏆"),
        "help": st.Page(PAGE_FILES["help"], title="Help", icon="❓"),
        "account": st.Page(PAGE_FILES["account"], title="My account", icon="👤"),
    }
    st.session_state["_pages"] = pages
    pg = st.navigation(list(pages.values()), position="top")
    with st.sidebar:
        st.markdown(f"👤 **{user['name']}**  \n{user['role']}")
        if st.button("Log out", icon="🚪"):
            auth.logout()

pg.run()
