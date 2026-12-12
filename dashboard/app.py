"""Streamlit monitoring dashboard. Run:  streamlit run dashboard/app.py
It reads the same SQLite database as the API and can also run demo actions itself."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pandas as pd
import streamlit as st

from backend.canonicalizer import CanonicalizationError
from backend.digest_generator import fingerprint
from backend.proxy import CloudFenceProxy
from database import database

st.set_page_config(page_title="CloudFence AI", layout="wide")


@st.cache_resource
def get_proxy():
    return CloudFenceProxy(os.environ.get("CLOUDFENCE_DB"))


px = get_proxy()
st.title("CloudFence AI - Monitoring Dashboard")
st.caption("Schema-driven deterministic transaction verification and rollback protection (v1.0.0)")

# ---------- sidebar: demo controls ----------
with st.sidebar:
    st.header("Try it")
    agent_id = st.text_input("Agent ID", "agent-1")
    project = st.text_input("Project", "A")
    region = st.selectbox("Region", ["Mumbai", "Ireland", "Singapore", "Virginia"])
    request_id = st.text_input("Request ID", "REQ101")
    mode = st.selectbox("Mock cloud behaviour", ["normal", "lose_response", "fail_before"])
    if st.button("Submit transaction", type="primary"):
        px.cloud.fail_mode = None if mode == "normal" else mode
        req = {"operation": "create_storage_bucket", "request_id": request_id, "account_id": "acc-001",
               "project_id": project, "resource_type": "Storage Bucket", "region": region}
        try:
            token = px.authorize(agent_id, req)
            st.session_state["last"] = px.execute(agent_id, req, token, px.get_epoch(agent_id))
        except CanonicalizationError as e:
            st.session_state["last"] = {"decision": "REJECTED_INVALID", "reason": e.message}
    if st.button("Simulate checkpoint restore"):
        st.success(f"{agent_id} is now in epoch {px.restore_agent(agent_id)}")
    if st.button("Run recovery / reconcile UNKNOWN"):
        st.session_state["rec"] = px.recover(0)
    if st.button("Reset database"):
        database.reset_db(px.db_path)
        st.success("Database reset")
    st.caption("Tip: submit the same project/region with a different Request ID to see a duplicate blocked.")

if "last" in st.session_state:
    last = st.session_state["last"]
    verdict = last.get("final_decision") or last.get("decision")
    (st.success if verdict == "EXECUTED" else st.warning)(f"Result: {verdict}")
    st.json({k: v for k, v in last.items() if k != "canonical_json"})
if "rec" in st.session_state:
    st.info(st.session_state["rec"])

# ---------- metrics ----------
s = px.stats()
cols = st.columns(6)
for col, (label, key) in zip(cols, [("Transactions", "transactions"), ("Confirmed", "confirmed"),
                                    ("Blocked", "blocked"), ("Rejected", "rejected"),
                                    ("UNKNOWN", "unknown"), ("Duplicate cloud executions",
                                                             "duplicate_cloud_executions")]):
    col.metric(label, s[key])

tabs = st.tabs(["Transactions", "Digests", "Epochs", "Authorizations", "Blocked / Rejected",
                "History", "Receipts"])


def frame(name):
    return pd.DataFrame(px.table(name))


with tabs[0]:
    df = frame("transactions")
    st.dataframe(df.drop(columns=["canonical_json"], errors="ignore") if not df.empty else df,
                 use_container_width=True)
with tabs[1]:
    df = frame("transactions")
    if not df.empty:
        st.dataframe(df[["id", "agent_id", "digest", "canonical_json", "status"]], use_container_width=True)
    st.caption("Same effect = same digest, whatever the request ID.")
with tabs[2]:
    st.dataframe(frame("epochs"), use_container_width=True)
    st.dataframe(frame("epoch_events"), use_container_width=True)
with tabs[3]:
    st.dataframe(frame("authorizations"), use_container_width=True)
with tabs[4]:
    df = frame("attempts")
    if not df.empty:
        st.dataframe(df[df["decision"].str.startswith(("BLOCKED", "REJECTED"))], use_container_width=True)
with tabs[5]:
    st.dataframe(frame("attempts"), use_container_width=True)
with tabs[6]:
    st.dataframe(frame("receipts"), use_container_width=True)
