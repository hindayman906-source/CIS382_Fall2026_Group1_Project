import os
import importlib.util
from datetime import date, timedelta

import pandas as pd
import streamlit as st

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("leave_backend", os.path.join(BASE_DIR, "code.py"))
backend = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(backend)

MAX_DAYS = backend.MAX_ANNUAL_LEAVE_DAYS


@st.cache_resource
def _init_db_once():
    backend.init_database()
    return True


_init_db_once()

st.set_page_config(
    page_title="Leave Management System - Bank of Jordan",
    page_icon="🏦",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

    html, body, [class*="css"], .stMarkdown, p, h1, h2, h3, h4, input, textarea, button {
        font-family: 'Inter', sans-serif !important;
    }
    .stApp {
        background: linear-gradient(135deg, #0a1628 0%, #1a2f5e 50%, #0d2144 100%);
    }
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}

    .main-title { text-align:center; color:#fff; font-size:2.2rem; font-weight:800; margin-bottom:0.2rem; }
    .sub-title  { text-align:center; color:rgba(255,255,255,0.65); font-size:1rem; margin-bottom:1.5rem; }

    .stButton > button, .stFormSubmitButton > button, .stDownloadButton > button {
        background: linear-gradient(135deg, #1e88e5, #0d47a1) !important;
        color: white !important; border: none !important; border-radius: 10px !important;
        font-weight: 600 !important; box-shadow: 0 4px 14px rgba(30,136,229,0.35) !important;
    }
    .stButton > button:hover { transform: translateY(-1px); }

    [data-testid="stMetric"] {
        background: rgba(255,255,255,0.06); border: 1px solid rgba(255,255,255,0.12);
        border-radius: 14px; padding: 0.8rem 1rem;
    }
    [data-testid="stSidebar"] { background: #0b1a33; }

    .crumb { color: rgba(255,255,255,0.55); font-size: 0.85rem; margin-bottom: -0.4rem; }
    .req-card {
        background: rgba(255,255,255,0.05); border: 1px solid rgba(255,255,255,0.12);
        border-radius: 12px; padding: 0.8rem 1rem; margin: 0.4rem 0;
    }
</style>
""", unsafe_allow_html=True)

DEFAULTS = {
    "logged_in": False,
    "user_id": None,
    "user_name": None,
    "user_role": None,
    "nav": None,
    "flash": None,
}
for key, value in DEFAULTS.items():
    if key not in st.session_state:
        st.session_state[key] = value

EMPLOYEE_PAGES = ["🏠 Dashboard", "📝 New Leave Request", "📋 My Requests", "👤 My Profile"]
MANAGER_PAGES = ["🏠 Dashboard", "⏳ Pending Requests", "📚 All Requests", "👥 Employees", "👤 My Profile"]

STATUS_LABELS = {
    "pending": "⏳ Pending",
    "approved": "✅ Approved",
    "rejected": "❌ Rejected",
    "cancelled": "🚫 Cancelled",
}


def go_to(page: str):
    st.session_state.nav = page


def flash(kind: str, message: str):
    st.session_state.flash = (kind, message)


def show_flash():
    if st.session_state.flash:
        kind, message = st.session_state.flash
        getattr(st, kind)(message)
        st.session_state.flash = None


def logout():
    for key, value in DEFAULTS.items():
        st.session_state[key] = value
    flash("info", "You have been logged out.")


def page_header(title: str):
    col_title, col_btn = st.columns([5, 1])
    with col_title:
        role = "Manager" if st.session_state.user_role == "manager" else "Employee"
        st.markdown(f'<div class="crumb">Home › {role} › {title}</div>', unsafe_allow_html=True)
        st.subheader(title)
    with col_btn:
        st.button("🚪 Log out", key=f"top_logout_{title}", on_click=logout, use_container_width=True)
    show_flash()


def status_table(df: pd.DataFrame) -> pd.DataFrame:
    out = df.rename(columns={
        "id": "Request #",
        "employee_id": "Employee ID",
        "employee_name": "Employee Name",
        "reason": "Reason",
        "start_date": "Start Date",
        "end_date": "End Date",
        "days_count": "Days",
        "status": "Status",
        "resolution": "Manager Note",
        "submission_date": "Submitted On",
    })
    if "Manager Note" in out.columns:
        out["Manager Note"] = out["Manager Note"].fillna("—")
    if "Status" in out.columns:
        out["Status"] = out["Status"].map(STATUS_LABELS).fillna(out["Status"])
    return out


def show_login_page():
    _, col, _ = st.columns([1, 1.6, 1])
    with col:
        st.markdown("""
        <div style="text-align:center; margin-top: 1.5rem;">
            <div style="font-size: 4rem;">🏦</div>
            <div class="main-title">Bank of Jordan</div>
            <div class="sub-title">Cloud-based Employee Leave Management System</div>
        </div>
        """, unsafe_allow_html=True)

        show_flash()

        with st.container(border=True):
            st.markdown("#### 🔐 Sign in")
            with st.form("login_form", clear_on_submit=False):
                emp_id = st.text_input("Employee ID", placeholder="e.g. 1001")
                password = st.text_input("Password", type="password", placeholder="Enter your password")
                submitted = st.form_submit_button("Log in", use_container_width=True)

            if submitted:
                if not emp_id.strip() or not password.strip():
                    st.warning("⚠️ Please enter both your Employee ID and password.")
                else:
                    user = backend.authenticate_user(emp_id.strip(), password.strip())
                    if user:
                        st.session_state.logged_in = True
                        st.session_state.user_id = user["id"]
                        st.session_state.user_name = user["name"]
                        st.session_state.user_role = user["role"]
                        st.session_state.nav = "🏠 Dashboard"
                        flash("success", f"✅ Welcome, {user['name']}!")
                        st.rerun()
                    else:
                        st.error("❌ Incorrect Employee ID or password.")


def show_sidebar(pages):
    with st.sidebar:
        icon = "👨‍💼" if st.session_state.user_role == "manager" else "👤"
        role = "Manager" if st.session_state.user_role == "manager" else "Employee"
        st.markdown(f"""
        <div style="text-align:center; padding: 0.6rem 0;">
            <div style="font-size:2.4rem;">{icon}</div>
            <div style="color:white; font-weight:700; font-size:1.05rem;">{st.session_state.user_name}</div>
            <div style="color:rgba(255,255,255,0.55); font-size:0.85rem;">ID: {st.session_state.user_id} · {role}</div>
        </div>
        """, unsafe_allow_html=True)
        st.divider()

        if st.session_state.get("next_nav"):
            st.session_state.nav = st.session_state.pop("next_nav")
        if st.session_state.nav not in pages:
            st.session_state.nav = pages[0]
        st.radio("Navigation", pages, key="nav")

        st.divider()
        st.button("🚪 Log out", key="sidebar_logout", on_click=logout, use_container_width=True)


def employee_dashboard():
    page_header("Dashboard")
    bal = backend.get_leave_balance(st.session_state.user_id)

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Annual limit", f"{bal['limit']} days")
    c2.metric("Used (approved)", f"{bal['used']} days")
    c3.metric("Pending", f"{bal['pending']} days")
    c4.metric("Available to request", f"{bal['available']} days")

    st.progress(min(bal["used"] / MAX_DAYS, 1.0), text=f"{bal['used']} of {MAX_DAYS} days used")

    st.markdown("##### Quick actions")
    q1, q2, q3 = st.columns(3)
    q1.button("📝 Request leave", on_click=go_to, args=("📝 New Leave Request",), use_container_width=True)
    q2.button("📋 View my requests", on_click=go_to, args=("📋 My Requests",), use_container_width=True)
    q3.button("👤 My profile", on_click=go_to, args=("👤 My Profile",), use_container_width=True)

    st.markdown("##### Latest requests")
    reqs = backend.fetch_employee_requests(st.session_state.user_id)
    if reqs.empty:
        st.info("📭 You have not submitted any requests yet.")
    else:
        cols = ["id", "start_date", "end_date", "days_count", "status", "resolution"]
        st.dataframe(status_table(reqs[cols].head(5)), use_container_width=True, hide_index=True)


def employee_new_request():
    page_header("New Leave Request")
    bal = backend.get_leave_balance(st.session_state.user_id)

    if bal["used"] >= MAX_DAYS:
        st.error("❌ You have used the full annual leave limit (14 days) under the Jordanian Labour Law.")
        return
    if bal["available"] <= 0:
        st.warning("⚠️ Your remaining days are all reserved by pending requests. "
                   "Wait for a decision or cancel a pending request first.")
        st.button("📋 Go to My Requests", on_click=go_to, args=("📋 My Requests",))
        return

    col_form, col_info = st.columns([3, 2])

    with col_form:
        with st.container(border=True):
            st.markdown("#### 📝 Request details")
            reason = st.text_area("Reason for leave *", placeholder="Describe the reason for your leave...",
                                  height=110, max_chars=300)
            d1, d2 = st.columns(2)
            with d1:
                start_date = st.date_input("Start date *", min_value=date.today(), value=date.today())
            with d2:
                end_date = st.date_input("End date *", min_value=date.today(),
                                         value=date.today() + timedelta(days=1))

            days_count = (end_date - start_date).days + 1 if end_date >= start_date else 0
            st.info(f"⏱️ Requested duration: **{days_count} day(s)**")

            confirm = st.checkbox("I confirm the information above is correct.")

            if st.button("📤 Submit request", key="submit_request", use_container_width=True):
                if not reason.strip():
                    st.warning("⚠️ Please write a reason for the leave.")
                elif end_date < start_date:
                    st.error("❌ End date cannot be before the start date.")
                elif not confirm:
                    st.warning("⚠️ Please tick the confirmation box.")
                else:
                    ok, msg = backend.add_leave_request(
                        st.session_state.user_id, st.session_state.user_name,
                        reason.strip(), str(start_date), str(end_date), days_count,
                    )
                    if ok:
                        flash("success", f"✅ {msg}")
                        st.session_state.next_nav = "📋 My Requests"
                        st.rerun()
                    else:
                        st.error(f"❌ {msg}")

    with col_info:
        with st.container(border=True):
            st.markdown("#### 📊 Your balance")
            st.progress(min(bal["used"] / MAX_DAYS, 1.0))
            st.write(f"**Used:** {bal['used']} · **Pending:** {bal['pending']} · **Available:** {bal['available']}")
            st.caption("📌 Maximum annual leave: 14 days per year (Jordanian Labour Law). "
                       "Days in pending requests are reserved until the manager decides.")


def employee_my_requests():
    page_header("My Requests")
    reqs = backend.fetch_employee_requests(st.session_state.user_id)

    if reqs.empty:
        st.info("📭 No requests yet.")
        st.button("📝 Submit your first request", on_click=go_to, args=("📝 New Leave Request",))
        return

    choice = st.selectbox("Filter by status", ["All", "Pending", "Approved", "Rejected", "Cancelled"])
    if choice != "All":
        reqs = reqs[reqs["status"] == choice.lower()]

    if reqs.empty:
        st.info("No requests match this filter.")
        return

    for _, req in reqs.iterrows():
        with st.container(border=True):
            c_text, c_btn = st.columns([5, 1])
            with c_text:
                st.markdown(f"**Request #{req['id']}** · {STATUS_LABELS.get(req['status'], req['status'])}")
                st.write(f"📅 {req['start_date']} → {req['end_date']} · ⏱️ {req['days_count']} day(s) · "
                         f"Submitted {req['submission_date']}")
                st.write(f"**Reason:** {req['reason']}")
                if pd.notna(req["resolution"]) and str(req["resolution"]).strip():
                    st.caption(f"💬 Manager note: {req['resolution']}")
            with c_btn:
                if req["status"] == "pending":
                    if st.button("Cancel", key=f"cancel_{req['id']}", use_container_width=True):
                        ok, msg = backend.cancel_request(int(req["id"]), st.session_state.user_id)
                        flash("success" if ok else "error", msg)
                        st.rerun()


def profile_page():
    page_header("My Profile")
    emp = backend.get_employee(st.session_state.user_id)

    col_info, col_form = st.columns(2)
    with col_info:
        with st.container(border=True):
            st.markdown("#### 🪪 Account information")
            st.text_input("Employee ID", value=emp["id"], disabled=True)
            st.text_input("Full name", value=emp["name"], disabled=True)
            st.text_input("Email", value=emp["email"], disabled=True)
            st.text_input("Role", value=emp["role"].capitalize(), disabled=True)

    with col_form:
        with st.container(border=True):
            st.markdown("#### 🔑 Change password")
            with st.form("change_password_form", clear_on_submit=True):
                current = st.text_input("Current password", type="password")
                new = st.text_input("New password", type="password",
                                    help=f"At least {backend.MIN_PASSWORD_LENGTH} characters")
                confirm = st.text_input("Confirm new password", type="password")
                submitted = st.form_submit_button("Update password", use_container_width=True)
            if submitted:
                if not current or not new or not confirm:
                    st.warning("⚠️ Please fill in all three fields.")
                elif new != confirm:
                    st.error("❌ The new passwords do not match.")
                else:
                    ok, msg = backend.change_password(st.session_state.user_id, current, new)
                    (st.success if ok else st.error)(msg)


def manager_dashboard():
    page_header("Manager Dashboard")
    stats = backend.get_dashboard_statistics()

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("⏳ Pending", stats["pending"])
    c2.metric("✅ Approved", stats["approved"])
    c3.metric("❌ Rejected", stats["rejected"])
    c4.metric("👥 Employees", stats["total_employees"])

    st.markdown("##### Quick actions")
    q1, q2, q3 = st.columns(3)
    q1.button(f"⏳ Review pending ({stats['pending']})", on_click=go_to, args=("⏳ Pending Requests",),
              use_container_width=True)
    q2.button("📚 Request history", on_click=go_to, args=("📚 All Requests",), use_container_width=True)
    q3.button("👥 Employee directory", on_click=go_to, args=("👥 Employees",), use_container_width=True)

    st.markdown("##### Requests by status")
    chart = pd.DataFrame({
        "Status": ["Pending", "Approved", "Rejected", "Cancelled"],
        "Requests": [stats["pending"], stats["approved"], stats["rejected"], stats["cancelled"]],
    }).set_index("Status")
    st.bar_chart(chart, height=240)


def manager_pending():
    page_header("Pending Requests")
    pending = backend.fetch_pending_requests()

    if pending.empty:
        st.success("🎉 No pending requests right now.")
        return

    st.caption(f"{len(pending)} request(s) waiting for your decision (oldest first).")
    for _, req in pending.iterrows():
        bal = backend.get_leave_balance(req["employee_id"])
        remaining = bal["remaining"] if bal else 0
        with st.container(border=True):
            st.markdown(f"**#{req['id']} · {req['employee_name']}** (ID {req['employee_id']}) · "
                        f"submitted {req['submission_date']}")
            st.write(f"📅 {req['start_date']} → {req['end_date']} · ⏱️ **{req['days_count']} day(s)** · "
                     f"Employee's remaining balance: **{remaining} day(s)**")
            st.write(f"**Reason:** {req['reason']}")
            if req["days_count"] > remaining:
                st.warning("⚠️ Approving this request would exceed the 14-day limit; it will be auto-rejected.")

            note = st.text_input("Note to employee (optional)", key=f"note_{req['id']}",
                                 placeholder="Add a note...")
            b1, b2 = st.columns(2)
            if b1.button("✅ Approve", key=f"approve_{req['id']}", use_container_width=True):
                ok, msg = backend.decide_request(int(req["id"]), "approved", note)
                flash("success" if ok else "error", msg)
                st.rerun()
            if b2.button("❌ Reject", key=f"reject_{req['id']}", use_container_width=True):
                ok, msg = backend.decide_request(int(req["id"]), "rejected", note)
                flash("info" if ok else "error", msg)
                st.rerun()


def manager_all_requests():
    page_header("All Requests")
    all_req = backend.fetch_all_requests()

    if all_req.empty:
        st.info("No requests yet.")
        return

    f1, f2 = st.columns([1, 2])
    status = f1.selectbox("Status", ["All", "Pending", "Approved", "Rejected", "Cancelled"])
    search = f2.text_input("Search by employee name or ID", placeholder="e.g. Basel or 1002")

    df = all_req
    if status != "All":
        df = df[df["status"] == status.lower()]
    if search.strip():
        s = search.strip().lower()
        df = df[df["employee_name"].str.lower().str.contains(s, regex=False) |
                df["employee_id"].astype(str).str.contains(s, regex=False)]

    st.caption(f"Showing {len(df)} of {len(all_req)} request(s).")
    st.dataframe(status_table(df), use_container_width=True, hide_index=True)
    st.download_button("⬇️ Download as CSV", df.to_csv(index=False).encode("utf-8"),
                       file_name="leave_requests.csv", mime="text/csv")


def manager_employees():
    page_header("Employee Directory")
    emps = backend.fetch_all_employees()

    f1, f2 = st.columns([2, 1])
    search = f1.text_input("Search by name or ID", placeholder="e.g. Sara or 1006")
    role = f2.selectbox("Role", ["All", "Employee", "Manager"])

    df = emps
    if search.strip():
        s = search.strip().lower()
        df = df[df["name"].str.lower().str.contains(s, regex=False) |
                df["id"].astype(str).str.contains(s, regex=False)]
    if role != "All":
        df = df[df["role"] == role.lower()]

    st.caption(f"{len(df)} employee(s)")
    st.dataframe(
        df.rename(columns={
            "id": "ID", "name": "Name", "email": "Email", "role": "Role",
            "days_used": "Days Used", "pending_days": "Pending Days", "remaining_days": "Remaining Days",
        }),
        use_container_width=True, hide_index=True,
        column_config={
            "Days Used": st.column_config.ProgressColumn("Days Used", min_value=0, max_value=MAX_DAYS, format="%d"),
        },
    )


if not st.session_state.logged_in:
    show_login_page()
elif st.session_state.user_role == "manager":
    show_sidebar(MANAGER_PAGES)
    {
        "🏠 Dashboard": manager_dashboard,
        "⏳ Pending Requests": manager_pending,
        "📚 All Requests": manager_all_requests,
        "👥 Employees": manager_employees,
        "👤 My Profile": profile_page,
    }[st.session_state.nav]()
else:
    show_sidebar(EMPLOYEE_PAGES)
    {
        "🏠 Dashboard": employee_dashboard,
        "📝 New Leave Request": employee_new_request,
        "📋 My Requests": employee_my_requests,
        "👤 My Profile": profile_page,
    }[st.session_state.nav]()
