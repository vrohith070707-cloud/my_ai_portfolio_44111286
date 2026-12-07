import os
import random
from datetime import datetime, timedelta
import pandas as pd

os.makedirs("data", exist_ok=True)
random.seed(42)

today = datetime(2026, 12, 7)
categories = ["Electronics", "Apparel", "Home & Kitchen", "Beauty & Care", "Groceries", "Fitness"]
city_tiers = ["Tier 1", "Tier 2", "Tier 3"]

rows = []
for i in range(1, 221):  # 220 rows (> 200 minimum)
    cust_id = f"CUST{i:04d}"
    tier = random.choice(city_tiers)
    top_cat = random.choice(categories)

    if i <= 35:
        days_ago = random.randint(1, 25)
        orders = random.randint(10, 25)
        spend = random.randint(18000, 65000)
    elif i <= 95:
        days_ago = random.randint(20, 75)
        orders = random.randint(5, 12)
        spend = random.randint(7000, 22000)
    elif i <= 165:
        days_ago = random.randint(80, 175)
        orders = random.randint(2, 6)
        spend = random.randint(2000, 9500)
    else:
        days_ago = random.randint(180, 365)
        orders = random.randint(1, 3)
        spend = random.randint(500, 3500)

    last_date = (today - timedelta(days=days_ago)).strftime("%Y-%m-%d")
    rows.append({
        "customer_id": cust_id,
        "city_tier": tier,
        "last_purchase_date": last_date,
        "orders_12m": orders,
        "spend_12m": spend,
        "top_category": top_cat,
    })

# Edge Case 1: Customer with 0 orders and 0 spend
rows.append({
    "customer_id": "CUST0221",
    "city_tier": "Tier 2",
    "last_purchase_date": (today - timedelta(days=240)).strftime("%Y-%m-%d"),
    "orders_12m": 0,
    "spend_12m": 0,
    "top_category": "Groceries",
})

# Edge Case 2: Small niche high-value rows
for j in range(222, 224):
    rows.append({
        "customer_id": f"CUST{j:04d}",
        "city_tier": "Tier 1",
        "last_purchase_date": (today - timedelta(days=2)).strftime("%Y-%m-%d"),
        "orders_12m": 28,
        "spend_12m": 85000,
        "top_category": "Electronics",
    })

df = pd.DataFrame(rows)
df.to_csv("data/customer_purchases.csv", index=False)
print(f"Created data/customer_purchases.csv with {len(df)} rows.")
