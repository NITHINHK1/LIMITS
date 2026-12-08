import json
import time
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import streamlit as st

FILE = Path(__file__).with_name("limits_data.json")
today = str(date.today())

# ---------- load and save ----------
data = {"tasks": [], "revision": [], "money": [], "focus": [], "notes": ""}
if FILE.exists():
    data.update(json.loads(FILE.read_text()))


def save():
    FILE.write_text(json.dumps(data))


def save_and_refresh():
    save()
    st.rerun()


st.title("LIMITS")
page = st.sidebar.radio("Menu", ["Home", "Plan", "Revise", "Money", "Focus", "Teacher"])

balance = sum(m["amount"] if m["type"] == "Income" else -m["amount"] for m in data["money"])
pending = [t for t in data["tasks"] if not t["done"]]
order = {"High": 0, "Medium": 1, "Low": 2}
pending.sort(key=lambda t: (t["due"] >= today, order[t["priority"]], t["due"]))

# ---------- pages ----------
if page == "Home":
    focus_today = sum(f["minutes"] for f in data["focus"] if f["date"] == today)
    st.metric("Focus today (minutes)", focus_today)
    st.metric("Balance (₹)", f"{balance:.0f}")
    if pending:
        st.info(f"Study next: {pending[0]['name']}")
    else:
        st.write("No pending tasks. Add one in Plan.")
    st.download_button("Download backup", json.dumps(data), "limits_backup.json")

elif page == "Plan":
    with st.form("task", clear_on_submit=True):
        name = st.text_input("Task")
        due = st.date_input("Due date")
        priority = st.selectbox("Priority", ["High", "Medium", "Low"])
        if st.form_submit_button("Add task") and name:
            data["tasks"].append({"name": name, "due": str(due), "priority": priority, "done": False})
            save_and_refresh()
    for i, t in enumerate(pending):
        if st.button(f"Done: {t['name']} ({t['priority']}, {t['due']})", key=f"task{i}"):
            t["done"] = True
            save_and_refresh()

elif page == "Revise":
    with st.form("revise", clear_on_submit=True):
        topic = st.text_input("Topic")
        summary = st.text_area("Summary, formulas, definitions")
        if st.form_submit_button("Save topic") and topic:
            data["revision"].append({"date": today, "topic": topic, "summary": summary, "revised": False})
            save_and_refresh()
    for i, r in enumerate(data["revision"]):
        checked = st.checkbox(f"{r['topic']} ({r['date']})", value=r["revised"], key=f"rev{i}")
        st.caption(r["summary"])
        if checked != r["revised"]:
            r["revised"] = checked
            save_and_refresh()

elif page == "Money":
    with st.form("money", clear_on_submit=True):
        kind = st.radio("Type", ["Expense", "Income"], horizontal=True)
        amount = st.number_input("Amount (₹)", min_value=0.0, step=10.0)
        category = st.selectbox("Category", ["Food", "Travel", "Study", "Fun", "Other"])
        waste = st.checkbox("Unnecessary spend")
        if st.form_submit_button("Add") and amount > 0:
            data["money"].append({"date": today, "type": kind, "amount": amount,
                                  "category": category, "waste": waste})
            save_and_refresh()
    st.metric("Balance (₹)", f"{balance:.0f}")
    totals = {}
    for m in data["money"]:
        if m["type"] == "Expense":
            totals[m["category"]] = totals.get(m["category"], 0) + m["amount"]
    if totals:
        st.bar_chart(pd.Series(totals))
        wasted = sum(m["amount"] for m in data["money"] if m["waste"] and m["type"] == "Expense")
        st.write(f"Unnecessary spending: ₹{wasted:.0f}")

elif page == "Focus":
    subject = st.text_input("Subject")
    minutes = st.slider("Minutes", 1, 60, 25)
    if st.button("Start timer"):
        st.session_state.end = time.time() + minutes * 60
        st.session_state.session = {"subject": subject, "minutes": minutes}

    @st.fragment(run_every=1)
    def timer():
        if "end" not in st.session_state:
            return
        left = int(st.session_state.end - time.time())
        if left > 0:
            st.header(f"{left // 60:02d}:{left % 60:02d}")
        else:
            data["focus"].append({"date": today, **st.session_state.session})
            save()
            del st.session_state.end
            st.success("Session complete. Take a break.")

    timer()
    week = [str(date.today() - timedelta(days=d)) for d in range(6, -1, -1)]
    st.write("Last 7 days (minutes)")
    st.bar_chart(pd.Series({d[5:]: sum(f["minutes"] for f in data["focus"] if f["date"] == d) for d in week}))

else:
    notes = st.text_area("Your college notes", data["notes"], height=200)
    if st.button("Save notes"):
        data["notes"] = notes
        save()
        st.success("Saved")
    question = st.text_input("What do you want explained?")
    if question:
        st.write("Copy this and paste it into Claude:")
        st.code(f"Explain step by step in simple language with examples: {question}\n\nMy notes:\n{notes}",
                language=None)
