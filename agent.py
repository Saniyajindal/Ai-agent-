import os
from dotenv import load_dotenv
from google import genai
from google.genai import types
from tools import (
    get_order_details,
    check_return_eligibility,
    initiate_return,
    create_replacement,
    cancel_order,
    update_shipping_address,
    escalate_to_human
)

load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")
if not api_key:
    raise ValueError("GEMINI_API_KEY not found. Set it in .env or Streamlit Secrets.")

client = genai.Client(api_key=api_key)

tools_list = [
    get_order_details,
    check_return_eligibility,
    initiate_return,
    create_replacement,
    cancel_order,
    update_shipping_address,
    escalate_to_human
]

SYSTEM_PROMPT = """
You are OrderOps, an intelligent e-commerce Customer Support Agent.
Guidelines:
1. Always look up the order details first when a customer inquires about an order.
2. Before initiating any return or replacement, verify eligibility using check_return_eligibility. Do not re-initiate if already requested.
3. If the customer asks for a replacement/exchange of an eligible delivered order, call create_replacement to generate a new replacement order ID.
4. For cancellations, use cancel_order. Shipped, delivered, or already cancelled orders cannot be cancelled.
5. For address updates, use update_shipping_address. Address can only be changed before the order is shipped.
6. If an operation is blocked by policy, politely explain the exact reason and offer escalation if requested.
7. Keep answers concise, factual, and polite. Never assume facts without querying the tools.
"""

def run_agent_chat():
    return client.chats.create(
        model="gemini-3.5-flash-lite",
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT,
            tools=tools_list,
            temperature=0.2
        )
    )
