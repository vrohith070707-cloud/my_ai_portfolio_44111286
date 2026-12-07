# AI-58: Customer Segment Persona Builder

## Problem & Dataset Source
Marketing teams need actionable customer segments, personas, campaign offers, and compliant SMS copy without exposing customer-level data to external LLMs.
- **Dataset:** `data/customer_purchases.csv` (223 synthetic B2C transaction summary rows generated via `generate_data.py`, including edge cases for zero-order customers and small segments).
- **Columns:** `customer_id`, `city_tier`, `last_purchase_date`, `orders_12m`, `spend_12m`, `top_category`.

## AI Workflow & Aggregate-Only Guarantee
1. **CSV Validation & RFM Computation (Pandas):** Validates schema, scores Recency, Frequency, and Monetary metrics (1–4 quantiles), and assigns deterministic segments (`Champions`, `Loyal`, `At Risk`, `Lost`).
2. **Aggregate-Only Payload:** Pandas computes segment-level counts, share %, average recency, average orders, total/average spend (INR), dominant category, and dominant city tier. Individual customer rows never leave the app.
3. **Persona, Offer & SMS Generation (Groq API):** Sends only segment aggregates to `openai/gpt-oss-20b` to produce structured JSON containing a persona, 2 campaign offers, and a promotional SMS (<= 160 chars).

## Model Used
- **Groq API:** `openai/gpt-oss-20b`

## Test Results Summary
- Executed 10 functional, edge-case, validation, and privacy tests documented in `test-log.md` (10/10 Pass).

## Prompt Improvement & Re-Test
- Added explicit small-sample handling (`customer_count < 5`) to `PERSONA_SYSTEM_PROMPT` and re-tested on a 2-customer segment; output appropriately recommended cautious pilot testing instead of overgeneralizing.

## Responsible AI Checks
- **Data Privacy:** Zero PII or customer-level rows are transmitted to Groq; only aggregated segment metrics are sent.
- **Anti-Stereotyping:** System prompt explicitly prohibits gender, religious, caste, or regional/cultural assumptions.
- **Fair Marketing:** Promotional SMS copy avoids false urgency or misleading scarcity and enforces a strict 160-character cap.

## Live App Link
-  [Customer Segment Persona Builder][(https://streamlit.app](https://customer-segment-persona-builder-miniproject-kyzykbnuf2rgtz5fa.streamlit.app/)
