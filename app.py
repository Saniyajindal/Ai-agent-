import streamlit as st
import pandas as pd
from agent import run_agent_chat
from database import ORDERS_DB, AUDIT_LOGS, reset_database

st.set_page_config(
    page_title="Order Operations AI Agent",
    page_icon="📦",
    layout="wide"
)

st.title("📦 E-Commerce Autonomous Support Agent")
st.caption("Powered by Gemini Tool-Calling, Deterministic Policies & Live Decision Trace")

if "chat" not in st.session_state:
    st.session_state.chat = run_agent_chat()

if "messages" not in st.session_state:
    st.session_state.messages = []

DECISION_ICONS = {
    "ALLOWED": "🟢",
    "BLOCKED": "🔴",
    "ESCALATED": "🟠",
    "INFO": "🔵"
}

# --- Sidebar: Live Database & Agent Audit Trace ---
with st.sidebar:
    st.header("📊 Live Orders Database")
    db_records = list(ORDERS_DB.values())
    df = pd.DataFrame(db_records)[
        ["order_id", "item_name", "status", "return_status", "shipping_address", "delivery_date"]
    ]
    st.dataframe(df, width="stretch", hide_index=True)

    st.divider()
    st.header("🔍 Agent Decision Trace")
    st.caption("Real-time audit log of every tool call and guardrail decision.")

    if not AUDIT_LOGS:
        st.info("No actions yet. Send a message to inspect tool calls.")
    else:
        for entry in reversed(AUDIT_LOGS[-10:]):
            icon = DECISION_ICONS.get(entry["decision"], "⚪")
            with st.expander(f"{icon} `{entry['tool']}` — {entry['order_id']} ({entry['timestamp']})"):
                st.markdown(f"**Decision:** `{entry['decision']}`")
                st.markdown(f"**Detail:** {entry['detail']}")

    st.divider()
    st.markdown("**Test Scenarios:**")
    st.markdown("- *'Where is my order ORD-102?'*")
    st.markdown("- *'Return ORD-101 because it is defective.'*")
    st.markdown("- *'Can I return ORD-103?'*")
    st.markdown("- *'Change shipping address for ORD-104 to Sector 17, Chandigarh'*")

    if st.button("Clear Conversation & Reset DB", width="stretch"):
        reset_database()
        st.session_state.messages = []
        st.session_state.chat = run_agent_chat()
        st.rerun()

# --- Main Chat Area ---
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

user_input = st.chat_input("Ask about an order, initiate return, or track shipment...")

if user_input:
    st.session_state.messages.append({"role": "user", "content": user_input})
    with st.chat_message("user"):
        st.markdown(user_input)

    with st.chat_message("assistant"):
        with st.spinner("Agent is reasoning and executing tools..."):
            try:
                response = st.session_state.chat.send_message(user_input)
                agent_reply = response.text or "Action completed. Please check the updated order status."
                st.session_state.messages.append({"role": "assistant", "content": agent_reply})
                st.rerun()
            except Exception as e:
                st.error(f"Error: {e}")
