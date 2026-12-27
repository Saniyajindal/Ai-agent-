import time
import streamlit as st
import pandas as pd
from agent import run_agent_chat
from database import ORDERS_DB, AUDIT_LOGS, reset_database

st.set_page_config(
    page_title="OrderOps — Autonomous Support Agent",
    page_icon="📦",
    layout="wide",
    initial_sidebar_state="expanded"
)

# --- Custom SaaS Styling ---
st.markdown("""
<style>
    .block-container {
        padding-top: 1.4rem;
        padding-bottom: 2rem;
        max-width: 1180px;
    }
    .hero-card {
        background: linear-gradient(135deg, #111827 0%, #1e293b 60%, #0f172a 100%);
        border: 1px solid #334155;
        border-radius: 16px;
        padding: 1.35rem 1.75rem;
        margin-bottom: 1.15rem;
    }
    .hero-badge {
        display: inline-block;
        background: rgba(56, 189, 248, 0.14);
        color: #7dd3fc;
        border: 1px solid rgba(56, 189, 248, 0.35);
        font-size: 0.72rem;
        font-weight: 600;
        letter-spacing: 0.04em;
        padding: 0.2rem 0.65rem;
        border-radius: 999px;
        margin-bottom: 0.55rem;
    }
    .hero-title {
        font-size: 1.65rem;
        font-weight: 700;
        color: #f8fafc;
        margin: 0;
        line-height: 1.2;
    }
    .hero-sub {
        color: #94a3b8;
        font-size: 0.92rem;
        margin: 0.35rem 0 0 0;
    }
    .kpi-card {
        background: #111827;
        border: 1px solid #1f2937;
        border-radius: 12px;
        padding: 0.85rem 1rem;
        text-align: left;
    }
    .kpi-label {
        color: #94a3b8;
        font-size: 0.76rem;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.04em;
    }
    .kpi-value {
        color: #f8fafc;
        font-size: 1.45rem;
        font-weight: 700;
        margin-top: 0.15rem;
    }
    .trace-card {
        background: #0f172a;
        border: 1px solid #1e293b;
        border-radius: 10px;
        padding: 0.75rem 1rem;
        margin-bottom: 0.55rem;
    }
    .trace-ALLOWED { border-left: 4px solid #10b981; }
    .trace-BLOCKED { border-left: 4px solid #ef4444; }
    .trace-ESCALATED { border-left: 4px solid #f59e0b; }
    .trace-INFO { border-left: 4px solid #38bdf8; }
    .trace-head {
        display: flex;
        justify-content: space-between;
        align-items: center;
        font-size: 0.86rem;
        font-weight: 600;
        color: #e2e8f0;
    }
    .trace-detail {
        color: #94a3b8;
        font-size: 0.82rem;
        margin-top: 0.25rem;
    }
    .badge {
        font-size: 0.68rem;
        font-weight: 700;
        padding: 0.15rem 0.5rem;
        border-radius: 999px;
    }
    .badge-ALLOWED { background: rgba(16,185,129,0.16); color: #6ee7b7; }
    .badge-BLOCKED { background: rgba(239,68,68,0.16); color: #fca5a5; }
    .badge-ESCALATED { background: rgba(245,158,11,0.16); color: #fcd34d; }
    .badge-INFO { background: rgba(56,189,248,0.16); color: #7dd3fc; }
    div[data-testid="stSidebar"] {
        border-right: 1px solid #1f2937;
    }
</style>
""", unsafe_allow_html=True)

# --- Session State Init ---
if "chat" not in st.session_state:
    st.session_state.chat = run_agent_chat()
if "messages" not in st.session_state:
    st.session_state.messages = []
if "pending_prompt" not in st.session_state:
    st.session_state.pending_prompt = None

def process_user_message(prompt_text: str):
    st.session_state.messages.append({"role": "user", "content": prompt_text})
    start = time.perf_counter()
    try:
        response = st.session_state.chat.send_message(prompt_text)
        elapsed = round(time.perf_counter() - start, 2)
        reply = response.text or "Action completed. Check Live Orders and Decision Trace tabs."
        st.session_state.messages.append({
            "role": "assistant",
            "content": reply,
            "latency": f"{elapsed}s"
        })
    except Exception as e:
        st.session_state.messages.append({
            "role": "assistant",
            "content": f"⚠️ Request failed: {e}",
            "latency": None
        })

# --- Compute Live Metrics ---
orders_list = list(ORDERS_DB.values())
total_orders = len(orders_list)
processing_count = sum(1 for o in orders_list if o["status"] == "PROCESSING")
returns_repl_count = sum(
    1 for o in orders_list if o["return_status"] in ["RETURN_REQUESTED", "REPLACEMENT_REQUESTED"]
)
blocked_count = sum(1 for log in AUDIT_LOGS if log["decision"] == "BLOCKED")
escalated_count = sum(1 for log in AUDIT_LOGS if log["decision"] == "ESCALATED")

# --- Compact Sidebar ---
with st.sidebar:
    st.markdown("### 📦 OrderOps Console")
    st.caption("Autonomous AI Support Agent")
    st.divider()

    st.markdown("**Active Model**")
    st.code("gemini-3.5-flash-lite", language=None)

    st.markdown("**Registered Tools (7)**")
    st.markdown(
        "- `get_order_details`\n"
        "- `check_return_eligibility`\n"
        "- `initiate_return`\n"
        "- `create_replacement` *(New)*\n"
        "- `cancel_order`\n"
        "- `update_shipping_address`\n"
        "- `escalate_to_human`"
    )

    st.divider()
    st.metric("Tool Calls Logged", len(AUDIT_LOGS))
    st.metric("Escalated Tickets", escalated_count)
    st.divider()

    if st.button("🔄 Reset Chat & Database", width="stretch"):
        reset_database()
        st.session_state.messages = []
        st.session_state.pending_prompt = None
        st.session_state.chat = run_agent_chat()
        st.rerun()

# --- Hero Header ---
st.markdown("""
<div class="hero-card">
    <div class="hero-badge">● LIVE · TOOL-CALLING AGENT + GUARDRAILS</div>
    <p class="hero-title">OrderOps: Autonomous E-Commerce Support Agent</p>
    <p class="hero-sub">Natural-language order operations backed by deterministic Python policies, dynamic replacement creation, and a live explainable audit trace.</p>
</div>
""", unsafe_allow_html=True)

# --- Live KPI Bar ---
k1, k2, k3, k4 = st.columns(4)
with k1:
    st.markdown(f'<div class="kpi-card"><div class="kpi-label">Total Orders</div><div class="kpi-value">{total_orders}</div></div>', unsafe_allow_html=True)
with k2:
    st.markdown(f'<div class="kpi-card"><div class="kpi-label">Processing</div><div class="kpi-value">{processing_count}</div></div>', unsafe_allow_html=True)
with k3:
    st.markdown(f'<div class="kpi-card"><div class="kpi-label">Returns / Exchanges</div><div class="kpi-value">{returns_repl_count}</div></div>', unsafe_allow_html=True)
with k4:
    st.markdown(f'<div class="kpi-card"><div class="kpi-label">Guardrails Blocked</div><div class="kpi-value">{blocked_count}</div></div>', unsafe_allow_html=True)

st.write("")

# --- Main Workspace Tabs ---
tab_chat, tab_orders, tab_trace = st.tabs([
    "💬 Support Chat",
    f"📊 Live Orders ({total_orders})",
    f"🔍 Decision Trace ({len(AUDIT_LOGS)})"
])

with tab_chat:
    st.caption("Quick demo actions:")
    q1, q2, q3, q4 = st.columns(4)
    if q1.button("Track ORD-102", width="stretch"):
        st.session_state.pending_prompt = "Where is my order ORD-102?"
    if q2.button("Replace ORD-101", width="stretch"):
        st.session_state.pending_prompt = "Replace ORD-101 because the headphones are defective."
    if q3.button("Try Expired ORD-103", width="stretch"):
        st.session_state.pending_prompt = "Can I return ORD-103?"
    if q4.button("Change Addr ORD-104", width="stretch"):
        st.session_state.pending_prompt = "Change shipping address for ORD-104 to Sector 17, Chandigarh"

    st.divider()

    if not st.session_state.messages:
        st.info("Try one of the quick buttons above or type any order request below.")

    for msg in st.session_state.messages:
        avatar = "🧑‍💻" if msg["role"] == "user" else "🤖"
        with st.chat_message(msg["role"], avatar=avatar):
            st.markdown(msg["content"])
            if msg.get("latency"):
                st.caption(f"⏱️ Responded in {msg['latency']}")

with tab_orders:
    df = pd.DataFrame(orders_list)[
        ["order_id", "customer_id", "item_name", "status", "return_status", "shipping_address", "delivery_date"]
    ]
    st.dataframe(df, width="stretch", hide_index=True)
    st.caption("Updates in real time whenever the agent returns, replaces, cancels, or updates an order.")

with tab_trace:
    filter_choice = st.radio(
        "Filter decisions:",
        ["ALL", "ALLOWED", "BLOCKED", "ESCALATED", "INFO"],
        horizontal=True,
        label_visibility="collapsed"
    )
    filtered = [
        log for log in reversed(AUDIT_LOGS)
        if filter_choice == "ALL" or log["decision"] == filter_choice
    ]
    if not filtered:
        st.info("No tool calls match this filter yet. Run a prompt in Support Chat to inspect agent reasoning.")
    else:
        for entry in filtered:
            d = entry["decision"]
            st.markdown(
                f"""
                <div class="trace-card trace-{d}">
                    <div class="trace-head">
                        <span><code>{entry['tool']}</code> · {entry['order_id']}</span>
                        <span><span class="badge badge-{d}">{d}</span> &nbsp; <small style="color:#64748b">{entry['timestamp']}</small></span>
                    </div>
                    <div class="trace-detail">{entry['detail']}</div>
                </div>
                """,
                unsafe_allow_html=True
            )

# --- Root-Level Chat Input ---
typed_prompt = st.chat_input("Ask about an order, request a replacement, cancel, or update address...")
active_prompt = typed_prompt or st.session_state.pending_prompt

if active_prompt:
    st.session_state.pending_prompt = None
    with st.spinner("OrderOps agent is verifying policies and executing tools..."):
        process_user_message(active_prompt)
    st.rerun()
