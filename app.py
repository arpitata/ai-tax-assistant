import streamlit as st
import json
from openai import OpenAI

# ==========================
# PAGE CONFIG
# ==========================
st.set_page_config(page_title="AI Tax Assistant", page_icon="💼")
st.title("💼 AI-Powered Tax Filing Assistant")
st.markdown("Conversational AI for Indian Income Tax (FY 2024-25)")

# ==========================
# API KEY (STREAMLIT CLOUD)
# ==========================
# Add your key in Streamlit Cloud → Settings → Secrets:
# OPENAI_API_KEY = your_key_here

client = OpenAI(api_key=st.secrets["OPENAI_API_KEY"])

# ==========================
# TAX ENGINE
# ==========================
OLD_REGIME_SLABS = [
    (250000, 0.0),
    (500000, 0.05),
    (1000000, 0.20),
    (float("inf"), 0.30),
]

NEW_REGIME_SLABS = [
    (300000, 0.0),
    (600000, 0.05),
    (900000, 0.10),
    (1200000, 0.15),
    (1500000, 0.20),
    (float("inf"), 0.30),
]


def calculate_tax(income, slabs):
    tax = 0
    previous_limit = 0

    for limit, rate in slabs:
        if income > limit:
            tax += (limit - previous_limit) * rate
            previous_limit = limit
        else:
            tax += (income - previous_limit) * rate
            break

    return max(tax, 0)


# ==========================
# SESSION STATE
# ==========================
if "messages" not in st.session_state:
    st.session_state.messages = []

if "financial_data" not in st.session_state:
    st.session_state.financial_data = {
        "salary": None,
        "other_income": None,
        "capital_gains": None,
        "deductions": None,
        "regime": None,
    }

if "calculated" not in st.session_state:
    st.session_state.calculated = False


# ==========================
# DISPLAY CHAT HISTORY
# ==========================
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])


# ==========================
# SYSTEM PROMPT
# ==========================
SYSTEM_PROMPT = """
You are a professional Indian tax consultant AI.

Your responsibilities:
1. Ask for missing financial information.
2. Extract structured financial data conversationally.
3. Do NOT calculate tax.
4. When all required data is collected, say ONLY:
READY_FOR_CALCULATION

Required fields:
- salary
- other_income
- capital_gains
- deductions
- regime (OLD or NEW)

Be professional and concise.
"""


# ==========================
# GPT RESPONSE FUNCTION
# ==========================
def get_gpt_response(user_input):
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    messages.extend(st.session_state.messages)
    messages.append({"role": "user", "content": user_input})

    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=messages,
        temperature=0.3,
    )

    return response.choices[0].message.content


# ==========================
# DATA EXTRACTION FUNCTION
# ==========================
def extract_financial_data(conversation_text):

    extraction_prompt = f"""
Extract structured financial data from this conversation.

Return ONLY valid JSON in this format:

{{
  "salary": number or null,
  "other_income": number or null,
  "capital_gains": number or null,
  "deductions": number or null,
  "regime": "OLD" or "NEW" or null
}}

Conversation:
{conversation_text}
"""

    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "user", "content": extraction_prompt}],
        temperature=0,
    )

    try:
        return json.loads(response.choices[0].message.content)
    except:
        return None


# ==========================
# CHAT INPUT
# ==========================
if user_input := st.chat_input("Describe your income details..."):

    # Store user message
    st.session_state.messages.append({"role": "user", "content": user_input})

    with st.chat_message("user"):
        st.markdown(user_input)

    # Get GPT reply
    reply = get_gpt_response(user_input)

    st.session_state.messages.append({"role": "assistant", "content": reply})

    with st.chat_message("assistant"):
        st.markdown(reply)

    # ======================
    # Extract Data
    # ======================
    full_conversation = "\n".join(
        [m["content"] for m in st.session_state.messages]
    )

    extracted = extract_financial_data(full_conversation)

    if extracted:
        for key in st.session_state.financial_data:
            if extracted.get(key) is not None:
                st.session_state.financial_data[key] = extracted[key]

    # ======================
    # Check If Ready
    # ======================
    data = st.session_state.financial_data

    if (
        all(value is not None for value in data.values())
        and not st.session_state.calculated
    ):

        gross_income = (
            float(data["salary"])
            + float(data["other_income"])
            + float(data["capital_gains"])
        )

        taxable_income = gross_income - float(data["deductions"])

        old_tax = calculate_tax(taxable_income, OLD_REGIME_SLABS)
        new_tax = calculate_tax(taxable_income, NEW_REGIME_SLABS)

        selected_tax = old_tax if data["regime"] == "OLD" else new_tax

        st.session_state.calculated = True

        summary = f"""
## 📊 Tax Summary

**Gross Income:** ₹{gross_income:,.2f}  
**Total Deductions:** ₹{float(data["deductions"]):,.2f}  
**Taxable Income:** ₹{taxable_income:,.2f}  

### 🧾 Tax Comparison
Old Regime Tax: ₹{old_tax:,.2f}  
New Regime Tax: ₹{new_tax:,.2f}  

### ✅ Selected Regime ({data["regime"]})
Estimated Tax Payable: **₹{selected_tax:,.2f}**
"""

        st.session_state.messages.append(
            {"role": "assistant", "content": summary}
        )

        with st.chat_message("assistant"):
            st.markdown(summary)

        # ======================
        # Explanation Layer
        # ======================
        explanation_prompt = f"""
Explain this tax summary in simple language and suggest tax-saving tips.

Gross Income: {gross_income}
Deductions: {data["deductions"]}
Taxable Income: {taxable_income}
Old Tax: {old_tax}
New Tax: {new_tax}
Selected Regime: {data["regime"]}
"""

        explanation = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": explanation_prompt}],
            temperature=0.4,
        )

        explanation_text = explanation.choices[0].message.content

        st.session_state.messages.append(
            {"role": "assistant", "content": explanation_text}
        )

        with st.chat_message("assistant"):
            st.markdown(explanation_text)
