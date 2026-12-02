"""My account - change password; admins can manage users."""

import pandas as pd
import streamlit as st

from auth import hash_password, load_users, save_users, verify_password

user = st.session_state.user
st.title("👤 My account")
st.markdown(f"**{user['name']}** · username `{user['username']}` · role **{user['role']}**")

with st.container(border=True):
    st.markdown("#### Change my password")
    with st.form("pw", clear_on_submit=True):
        old = st.text_input("Current password", type="password")
        new1 = st.text_input("New password (at least 8 characters)", type="password")
        new2 = st.text_input("Repeat new password", type="password")
        ok = st.form_submit_button("Change password", type="primary")
    if ok:
        users = load_users()
        me = users.get(user["username"])
        if not me or not verify_password(old, me["password"]):
            st.error("The current password is not correct.")
        elif len(new1) < 8:
            st.error("The new password must have at least 8 characters.")
        elif new1 != new2:
            st.error("The two new passwords do not match.")
        else:
            me["password"] = hash_password(new1)
            save_users(users)
            st.success("Password changed.")

if user["role"] == "admin":
    st.markdown("#### 🛠️ User management (admin)")
    users = load_users()
    st.dataframe(pd.DataFrame([{"Username": u, "Name": d.get("name", ""),
                                "Role": d.get("role", "user")} for u, d in users.items()]),
                 hide_index=True)
    c1, c2 = st.columns(2)
    with c1.container(border=True):
        st.markdown("**Add a user**")
        with st.form("add", clear_on_submit=True):
            un = st.text_input("Username").strip().lower()
            nm = st.text_input("Full name")
            rl = st.selectbox("Role", ["user", "admin"])
            pw = st.text_input("Temporary password (at least 8 characters)", type="password")
            add = st.form_submit_button("Add user")
        if add:
            if not un or un in users:
                st.error("Choose a new, non-empty username.")
            elif len(pw) < 8:
                st.error("Password must have at least 8 characters.")
            else:
                users[un] = {"name": nm or un, "role": rl, "password": hash_password(pw)}
                save_users(users)
                st.success(f"User '{un}' added. Ask them to change the password after "
                           "logging in.")
                st.rerun()
    with c2.container(border=True):
        st.markdown("**Reset password or remove a user**")
        others = [u for u in users if u != user["username"]]
        if not others:
            st.caption("No other users yet.")
        else:
            with st.form("manage"):
                who = st.selectbox("User", others)
                action = st.radio("Action", ["Reset password", "Remove user"], horizontal=True)
                pw = st.text_input("New password (for reset)", type="password")
                go = st.form_submit_button("Apply")
            if go:
                if action == "Remove user":
                    users.pop(who)
                    save_users(users)
                    st.success(f"User '{who}' removed.")
                    st.rerun()
                elif len(pw) < 8:
                    st.error("Password must have at least 8 characters.")
                else:
                    users[who]["password"] = hash_password(pw)
                    save_users(users)
                    st.success(f"Password of '{who}' reset.")
    st.caption("Note: on Streamlit Community Cloud, changes to users are lost when the app "
               "restarts or is redeployed. For permanent changes, run "
               "`python manage_users.py` on your computer and upload the new `users.json`.")
