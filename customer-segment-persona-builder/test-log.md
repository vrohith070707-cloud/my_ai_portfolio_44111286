# Test Log — AI-58: Customer Segment Persona Builder

| Test # | Input | Expected Result | Actual Result (Pass/Fail) | Notes |
| :--- | :--- | :--- | :--- | :--- |
| 1 | Default `data/customer_purchases.csv` (223 rows) | Loads CSV, previews rows, computes 4 RFM segments | Pass | All 4 segments computed cleanly |
| 2 | Default dataset + default campaign goal | Generates persona, 2 offers, and SMS <= 160 chars per segment | Pass | All SMS lengths <= 160 chars |
| 3 | Edge Case: Customer with `orders_12m = 0, spend_12m = 0` (`CUST0221`) | Safely assigned to `Lost` without division-by-zero errors | Pass | Counted in `zero_order_customers` |
| 4 | Edge Case: Small segment (`customer_count < 5`) | Displays small-sample caution and avoids overgeneralization | Pass | UI warning + prompt rule #5 applied |
| 5 | Empty CSV file upload | Shows clear error message without crashing | Pass | `st.error("The uploaded CSV file is empty.")` |
| 6 | CSV missing `spend_12m` column | Shows exact missing column error | Pass | `Missing required columns: spend_12m` |
| 7 | CSV with corrupted/non-numeric `orders_12m` & `spend_12m` | Shows clear data validation error | Pass | Handled gracefully via `pd.to_numeric` |
| 8 | Custom campaign goal: "Festive bundle cross-sell" | Tailors offers and SMS to cross-sell theme | Pass | Offers align with dominant categories |
| 9 | Missing `GROQ_API_KEY` | Displays clear setup error instead of stack trace | Pass | Prompts user to configure secrets |
| 10 | Payload inspection check | Confirm zero `customer_id` or raw rows sent to Groq | Pass | Verified in UI JSON expander |

## Prompt Improvement & Re-Test
- **Change Made:** Added Rule #5 to `PERSONA_SYSTEM_PROMPT` (`If customer_count < 5, note that sample size is small and recommend cautious pilot testing.`) alongside a UI warning banner when `customer_count < 5`.
- **Re-Test Result:** Improved — when testing a filtered CSV with only 2 Champions, the persona summary explicitly framed recommendations as a small-cohort pilot rather than broad generalizations.
