import json
import os
import re
import streamlit as st
import pandas as pd
from groq import Groq

st.set_page_config(page_title="AI-58: Customer Segment Persona Builder", layout="wide")

MODEL_NAME = "openai/gpt-oss-20b"
REQUIRED_COLUMNS = [
    "customer_id",
    "city_tier",
    "last_purchase_date",
    "orders_12m",
    "spend_12m",
    "top_category",
]
SEGMENT_ORDER = ["Champions", "Loyal", "At Risk", "Lost"]

PERSONA_SYSTEM_PROMPT = """You are a B2C marketing strategist creating inclusive, non-stereotypical customer segment personas.
STRICT RULES:
1. Base all output ONLY on the provided segment-level aggregate statistics.
2. Never assume or mention gender, religion, caste, or regional/cultural stereotypes.
3. Do not create false urgency or misleading scarcity in SMS messages.
4. Keep every promotional SMS strictly <= 160 characters.
5. If customer_count < 5, note that sample size is small and recommend cautious pilot testing.
6. Return ONLY valid JSON matching this exact structure:
{
  "persona_title": "string",
  "persona_summary": "2-3 sentences describing behavior from aggregates",
  "campaign_offers": [
    {"offer_name": "string", "mechanics": "string"},
    {"offer_name": "string", "mechanics": "string"}
  ],
  "promotional_sms": "string (max 160 chars)"
}
"""


def get_groq_client() -> Groq | None:
    api_key = st.secrets.get("GROQ_API_KEY") or os.getenv("GROQ_API_KEY")
    if not api_key or "paste_your_real_key" in api_key:
        return None
    return Groq(api_key=api_key)


def load_and_validate_csv(uploaded_file, use_default: bool) -> pd.DataFrame | None:
    default_path = os.path.join("data", "customer_purchases.csv")
    try:
        if uploaded_file is not None:
            df = pd.read_csv(uploaded_file)
        elif use_default and os.path.exists(default_path):
            df = pd.read_csv(default_path)
        else:
            st.info("Upload a CSV file or enable 'Use default sample dataset' to begin.")
            return None
    except Exception as exc:
        st.error(f"Could not read CSV file: {exc}")
        return None

    if df.empty:
        st.error("The uploaded CSV file is empty.")
        return None

    missing_cols = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing_cols:
        st.error(f"Missing required columns: {', '.join(missing_cols)}")
        return None

    df = df.copy()
    df["last_purchase_date_dt"] = pd.to_datetime(df["last_purchase_date"], errors="coerce")
    df["orders_12m"] = pd.to_numeric(df["orders_12m"], errors="coerce")
    df["spend_12m"] = pd.to_numeric(df["spend_12m"], errors="coerce")

    if df["last_purchase_date_dt"].isna().all() or df["orders_12m"].isna().all() or df["spend_12m"].isna().all():
        st.error("Numeric or date columns contain invalid values across the dataset.")
        return None

    df["orders_12m"] = df["orders_12m"].fillna(0)
    df["spend_12m"] = df["spend_12m"].fillna(0.0)
    df["top_category"] = df["top_category"].fillna("General").astype(str)
    df["city_tier"] = df["city_tier"].fillna("Unknown").astype(str)
    return df


def compute_rfm_segments(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    max_date = out["last_purchase_date_dt"].max()
    if pd.isna(max_date):
        max_date = pd.Timestamp.today()

    out["recency_days"] = (max_date - out["last_purchase_date_dt"]).dt.days.fillna(365).clip(lower=0)

    def safe_qcut(series: pd.Series, ascending: bool = True) -> pd.Series:
        try:
            ranks = series.rank(method="first")
            labels = [1, 2, 3, 4] if ascending else [4, 3, 2, 1]
            return pd.qcut(ranks, q=4, labels=labels).astype(int)
        except Exception:
            return pd.Series([2] * len(series), index=series.index, dtype=int)

    out["r_score"] = safe_qcut(out["recency_days"], ascending=False)
    out["f_score"] = safe_qcut(out["orders_12m"], ascending=True)
    out["m_score"] = safe_qcut(out["spend_12m"], ascending=True)
    out["rfm_score"] = out["r_score"] + out["f_score"] + out["m_score"]

    def assign_segment(row: pd.Series) -> str:
        if row["orders_12m"] <= 0 and row["spend_12m"] <= 0:
            return "Lost"
        if row["r_score"] >= 3 and row["f_score"] >= 3 and row["m_score"] >= 3:
            return "Champions"
        if row["r_score"] >= 2 and (row["f_score"] + row["m_score"]) >= 5:
            return "Loyal"
        if row["r_score"] == 1 and (row["f_score"] + row["m_score"]) >= 4:
            return "At Risk"
        return "Lost"

    out["segment"] = out.apply(assign_segment, axis=1)
    return out


def build_segment_aggregates(df: pd.DataFrame) -> list[dict]:
    aggregates = []
    total_customers = len(df)

    for seg in SEGMENT_ORDER:
        seg_df = df[df["segment"] == seg]
        if seg_df.empty:
            continue

        top_cat_mode = seg_df["top_category"].mode()
        top_category = top_cat_mode.iloc[0] if not top_cat_mode.empty else "General"

        top_tier_mode = seg_df["city_tier"].mode()
        top_tier = top_tier_mode.iloc[0] if not top_tier_mode.empty else "Tier 2"

        zero_order_count = int((seg_df["orders_12m"] <= 0).sum())

        aggregates.append({
            "segment": seg,
            "customer_count": int(len(seg_df)),
            "share_pct": round((len(seg_df) / total_customers) * 100, 1),
            "avg_recency_days": round(float(seg_df["recency_days"].mean()), 1),
            "avg_orders_12m": round(float(seg_df["orders_12m"].mean()), 2),
            "total_spend_12m_inr": round(float(seg_df["spend_12m"].sum()), 2),
            "avg_spend_12m_inr": round(float(seg_df["spend_12m"].mean()), 2),
            "dominant_category": top_category,
            "dominant_city_tier": top_tier,
            "zero_order_customers": zero_order_count,
        })
    return aggregates


def parse_json_safely(raw_text: str) -> dict | None:
    cleaned = raw_text.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
        if match:
            try:
                return json.loads(match.group(0))
            except json.JSONDecodeError:
                return None
        return None


def generate_segment_persona(client: Groq, agg: dict, campaign_goal: str) -> tuple[dict | None, str | None]:
    user_payload = {
        "campaign_goal": campaign_goal,
        "segment_aggregates_only": agg,
    }
    try:
        response = client.chat.completions.create(
            model=MODEL_NAME,
            temperature=0.4,
            messages=[
                {"role": "system", "content": PERSONA_SYSTEM_PROMPT},
                {"role": "user", "content": json.dumps(user_payload, indent=2)},
            ],
        )
        content = response.choices[0].message.content or ""
        parsed = parse_json_safely(content)
        if not parsed:
            return None, "Model returned non-JSON or malformed output for this segment."

        sms = str(parsed.get("promotional_sms", "")).strip()
        if len(sms) > 160:
            sms = sms[:157].rstrip() + "..."
        parsed["promotional_sms"] = sms

        offers = parsed.get("campaign_offers", [])
        if not isinstance(offers, list) or len(offers) < 2:
            return None, "Model output did not include 2 campaign offers."

        return parsed, None
    except Exception as exc:
        return None, f"Groq API error: {exc}"


st.title("Customer Segment Persona Builder (AI-58)")
st.caption("RFM segmentation in Pandas + aggregate-only persona, offer, and SMS generation via Groq.")

uploaded_file = st.file_uploader("Upload customer_purchases.csv", type=["csv"])
use_default = st.checkbox("Use default sample dataset (data/customer_purchases.csv)", value=True)
campaign_goal = st.text_input(
    "Optional Campaign Focus",
    value="Retention, repeat purchase value, and category cross-sell",
)

raw_df = load_and_validate_csv(uploaded_file, use_default)

if raw_df is not None:
    st.subheader("1. Data Preview & Validation")
    st.dataframe(raw_df.drop(columns=["last_purchase_date_dt"], errors="ignore").head(25), use_container_width=True)

    segmented_df = compute_rfm_segments(raw_df)
    aggregates = build_segment_aggregates(segmented_df)
    summary_df = pd.DataFrame(aggregates)

    st.subheader("2. RFM Segment Summary (Computed in Pandas)")
    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**Segment Size (Customer Count)**")
        st.bar_chart(summary_df.set_index("segment")["customer_count"])
    with col2:
        st.markdown("**Total 12-Month Spend (INR)**")
        st.bar_chart(summary_df.set_index("segment")["total_spend_12m_inr"])

    st.dataframe(summary_df, use_container_width=True)

    st.subheader("3. Generate Segment Personas, Offers & SMS")
    if st.button("Generate Personas & Campaigns", type="primary"):
        client = get_groq_client()
        if client is None:
            st.error("GROQ_API_KEY not found. Add it to .streamlit/secrets.toml locally or Streamlit Cloud Secrets.")
        else:
            with st.expander("Aggregate Payload Sent to Groq (No Individual Customer Rows)", expanded=False):
                st.json(aggregates)

            for agg in aggregates:
                with st.spinner(f"Generating persona for {agg['segment']}..."):
                    persona_data, err = generate_segment_persona(client, agg, campaign_goal)

                st.markdown(f"### {agg['segment']} ({agg['customer_count']} customers | {agg['share_pct']}%)")
                if agg["customer_count"] < 5:
                    st.warning("Small segment (< 5 customers): treat generated persona as directional only.")
                if err or not persona_data:
                    st.warning(f"Could not generate valid persona for {agg['segment']}: {err}")
                    continue

                st.markdown(f"**Persona:** {persona_data.get('persona_title', 'Segment Persona')}")
                st.write(persona_data.get("persona_summary", ""))

                offers = persona_data.get("campaign_offers", [])[:2]
                st.markdown("**Campaign Offers:**")
                for idx, offer in enumerate(offers, start=1):
                    st.write(f"{idx}. **{offer.get('offer_name', 'Offer')}** — {offer.get('mechanics', '')}")

                sms_text = persona_data.get("promotional_sms", "")
                st.info(f"**Promotional SMS ({len(sms_text)}/160 chars):** {sms_text}")
                st.divider()

st.markdown("---")
st.caption(
    "Responsible AI Notice: Personas use segment-level aggregates only (no individual PII/rows sent to AI), "
    "avoid demographic or regional stereotypes, and avoid artificial urgency in SMS copy."
)
