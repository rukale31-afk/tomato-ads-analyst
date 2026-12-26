# Metric Spec Decisions, Data Quality Audit & 15-Question Answers

## 1. Production Data Audit & Fixes (M1)
- **Duplicate Orders:** Removed 1,200 duplicate order_ids from raw_orders.
- **Out-of-Window Clicks:** Audited 368 clicks occurring outside campaign start/end dates.
- **Schema Grain:** Star schema built in DuckDB (dim_restaurants, dim_campaigns, dim_calendar, fact_orders, fact_ad_clicks, fact_ad_impressions, fact_sessions).

## 2. Metric Spec Ambiguity Resolutions (M1)
- **GMV:** SUM(items_value_inr) for status = 'delivered' (Rs 440,228,493.00).
- **Attribution Window:** 24-hour last-click window (EPOCH(order_ts) - EPOCH(click_ts) BETWEEN 0 AND 86400) on delivered orders, matching Sales' reported ~3x ROAS (3.1243x).
- **CTR:** Total clicks / total impressions (2.2937%; viewable CTR = 3.5242%).

## 3. Answers to the 15 Business Questions (M2)
1. **Total GMV (6 months):** Rs 440,228,493.00 (Items value, delivered)
2. **Restaurants running Boost:** 411
3. **Overall CTR:** 2.2937% (3.5242% on viewable impressions)
4. **Share of Boost clicks leading to an order:** 5.2484%
5. **Total ad spend:** Rs 7,774,394.02
6. **ROAS (Sales definition):** 3.1243x
7. **Highest CTR city:** Ahmedabad (3.328%)
8. **Best converting cuisine:** Pizza (5.9735%)
9. **Post-launch AOV:** Boosted Rs 573.55 vs Non-Boosted Rs 573.92
10. **Kolkata lowest GMV week:** Week 21 (Rs 1,497,802.00; fell by Rs 393,614.00 / -20.81%)
11. **Order status shares:** Delivered 94.46%, Cancelled 3.95%, Payment Failed 1.59%
12. **Top spending restaurant:** Che Street Food Kitchen 93 (RCHE093, Chennai) - Rs 40,783.67
13. **Top 10% advertisers spend share:** 19.26%
14. **All-India GMV change Wk 20 to Wk 21:** +Rs 114,736.00 (+0.67%)
15. **Distinct customers who clicked and ordered:** 43,177
