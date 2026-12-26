import os
import duckdb
import pandas as pd

db_path = r"C:\Users\91766\Downloads\New Folder\Project\tomato_ads.duckdb"
con = duckdb.connect(db_path)

# Check if there are any other data dirtiness issues (e.g. clicks outside campaign dates, null values)
print("=== EXTRA DATA DIRTINESS CHECKS ===")
print("Clicks before campaign start or after end:", con.execute("""
    SELECT COUNT(*) FROM fact_ad_clicks c
    JOIN dim_campaigns cmp USING (campaign_id)
    WHERE c.date < cmp.start_date OR c.date > cmp.end_date
""").fetchone()[0])

print("\n=== M2: ANSWERS TO ALL 15 BUSINESS QUESTIONS ===")

# Q1: Total GMV over the six months (delivered orders, items_value_inr)
q1 = con.execute("""
    SELECT ROUND(SUM(items_value_inr), 2) AS items_gmv,
           ROUND(SUM(net_order_value_inr), 2) AS net_gmv
    FROM fact_orders WHERE status = 'delivered'
""").fetchone()
print(f"Q1. Total GMV (delivered): Items = ₹{q1[0]:,.2f} | Net = ₹{q1[1]:,.2f}")

# Q2: How many restaurants ran Boost at least once?
q2 = con.execute("SELECT COUNT(DISTINCT restaurant_id) FROM dim_campaigns").fetchone()[0]
q2_active = con.execute("""
    SELECT COUNT(DISTINCT c.restaurant_id)
    FROM fact_ad_impressions i
    JOIN dim_campaigns c USING (campaign_id)
    WHERE i.impressions > 0
""").fetchone()[0]
print(f"Q2. Restaurants running Boost: {q2} (in campaigns) | {q2_active} (with >0 impressions)")

# Q3: Overall CTR of Boost
q3 = con.execute("""
    SELECT ROUND(SUM(c.clicks) * 100.0 / SUM(i.impressions), 4) AS ctr_all,
           ROUND(SUM(c.clicks) * 100.0 / SUM(i.viewable_impressions), 4) AS ctr_viewable
    FROM (SELECT SUM(impressions) AS impressions, SUM(viewable_impressions) AS viewable_impressions FROM fact_ad_impressions) i,
         (SELECT COUNT(*) AS clicks FROM fact_ad_clicks) c
""").fetchone()
print(f"Q3. Overall CTR: {q3[0]}% (all impressions) | {q3[1]}% (viewable impressions)")

# Q4: Share of Boost clicks that led to an order (24h window, delivered)
q4 = con.execute("""
    WITH attr_clicks AS (
        SELECT DISTINCT c.click_id
        FROM fact_ad_clicks c
        JOIN fact_orders o
          ON c.customer_id = o.customer_id AND c.restaurant_id = o.restaurant_id
         AND o.order_ts >= c.click_ts
         AND EPOCH(o.order_ts) - EPOCH(c.click_ts) <= 86400
        WHERE o.status = 'delivered'
    )
    SELECT ROUND((SELECT COUNT(*) FROM attr_clicks) * 100.0 / COUNT(*), 4) FROM fact_ad_clicks
""").fetchone()[0]
print(f"Q4. Share of Boost clicks leading to an order (24h delivered): {q4}%")

# Q5: Total ad spend
q5 = con.execute("SELECT ROUND(SUM(cost_inr), 2) FROM fact_ad_clicks").fetchone()[0]
print(f"Q5. Total ad spend: ₹{q5:,.2f}")

# Q6: ROAS of Boost the way sales measures it (24h delivered, items_value_inr)
q6 = con.execute("""
    WITH attr_orders AS (
        SELECT DISTINCT o.order_id, o.items_value_inr
        FROM fact_orders o
        JOIN fact_ad_clicks c
          ON o.customer_id = c.customer_id AND o.restaurant_id = c.restaurant_id
         AND o.order_ts >= c.click_ts
         AND EPOCH(o.order_ts) - EPOCH(c.click_ts) <= 86400
        WHERE o.status = 'delivered'
    )
    SELECT ROUND(SUM(items_value_inr) / (SELECT SUM(cost_inr) FROM fact_ad_clicks), 4) FROM attr_orders
""").fetchone()[0]
print(f"Q6. ROAS (Sales definition - 24h delivered items GMV / spend): {q6}x")

# Q7: Which city has the highest CTR?
q7 = con.execute("""
    WITH imp AS (
        SELECT r.city, SUM(i.impressions) AS imps
        FROM fact_ad_impressions i JOIN dim_campaigns cmp USING (campaign_id) JOIN dim_restaurants r USING (restaurant_id)
        GROUP BY 1
    ),
    clk AS (
        SELECT r.city, COUNT(*) AS clks
        FROM fact_ad_clicks c JOIN dim_restaurants r USING (restaurant_id)
        GROUP BY 1
    )
    SELECT imp.city, ROUND(clk.clks * 100.0 / imp.imps, 4) AS ctr
    FROM imp JOIN clk USING (city) ORDER BY ctr DESC
""").df()
print(f"Q7. City with highest CTR: {q7.iloc[0]['city']} ({q7.iloc[0]['ctr']}%)")

# Q8: Which cuisine converts clicks to orders best?
q8 = con.execute("""
    WITH clk AS (
        SELECT r.cuisine, COUNT(DISTINCT c.click_id) AS total_clicks
        FROM fact_ad_clicks c JOIN dim_restaurants r USING (restaurant_id)
        GROUP BY 1
    ),
    conv AS (
        SELECT r.cuisine, COUNT(DISTINCT c.click_id) AS conv_clicks
        FROM fact_ad_clicks c
        JOIN dim_restaurants r USING (restaurant_id)
        JOIN fact_orders o
          ON c.customer_id = o.customer_id AND c.restaurant_id = o.restaurant_id
         AND o.order_ts >= c.click_ts AND EPOCH(o.order_ts) - EPOCH(c.click_ts) <= 86400
        WHERE o.status = 'delivered'
        GROUP BY 1
    )
    SELECT clk.cuisine, ROUND(conv.conv_clicks * 100.0 / clk.total_clicks, 4) AS cvr
    FROM clk JOIN conv USING (cuisine) ORDER BY cvr DESC
""").df()
print(f"Q8. Best converting cuisine: {q8.iloc[0]['cuisine']} ({q8.iloc[0]['cvr']}%)")

# Q9: After launch, is AOV different at restaurants that ran Boost?
q9 = con.execute("""
    WITH boosted AS (SELECT DISTINCT restaurant_id FROM dim_campaigns)
    SELECT CASE WHEN b.restaurant_id IS NOT NULL THEN 'Boosted' ELSE 'Non-Boosted' END AS grp,
           ROUND(AVG(o.items_value_inr), 2) AS avg_aov,
           COUNT(*) AS orders
    FROM fact_orders o
    JOIN dim_restaurants r USING (restaurant_id)
    LEFT JOIN boosted b ON o.restaurant_id = b.restaurant_id
    WHERE o.status = 'delivered' AND o.date >= r.city_launch_date
    GROUP BY 1
""").df()
print("Q9. Post-launch AOV:\n", q9.to_string(index=False))

# Q10: Which week had the lowest GMV in Kolkata, and by how much did it fall?
q10 = con.execute("""
    SELECT cal.project_week, MIN(o.date) AS week_start, ROUND(SUM(o.items_value_inr), 2) AS gmv
    FROM fact_orders o
    JOIN dim_calendar cal ON o.date = cal.date AND o.city = cal.city
    WHERE o.city = 'Kolkata' AND o.status = 'delivered'
    GROUP BY 1 ORDER BY 1
""").df()
min_wk = q10.loc[q10['gmv'].idxmin()]
prev_wk_gmv = q10[q10['project_week'] == min_wk['project_week'] - 1]['gmv'].values[0]
print(f"Q10. Kolkata lowest GMV week: Week {int(min_wk['project_week'])} ({min_wk['week_start']}) = ₹{min_wk['gmv']:,.2f} (fell by ₹{prev_wk_gmv - min_wk['gmv']:,.2f} or {(prev_wk_gmv - min_wk['gmv'])*100/prev_wk_gmv:.2f}% vs prior week)")

# Q11: Share of orders cancelled and failed at payment
q11 = con.execute("""
    SELECT status, COUNT(*) AS cnt, ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER(), 4) AS pct
    FROM fact_orders GROUP BY 1
""").df()
print("Q11. Order status breakdown:\n", q11.to_string(index=False))

# Q12: Which restaurant spent the most on Boost, and how much?
q12 = con.execute("""
    SELECT r.restaurant_id, r.name, r.city, ROUND(SUM(c.cost_inr), 2) AS spend
    FROM fact_ad_clicks c JOIN dim_restaurants r USING (restaurant_id)
    GROUP BY 1, 2, 3 ORDER BY spend DESC LIMIT 1
""").fetchone()
print(f"Q12. Top spending restaurant: {q12[1]} ({q12[0]}, {q12[2]}) -> ₹{q12[3]:,.2f}")

# Q13: Share of all ad spend from top 10% of advertisers
q13 = con.execute("""
    WITH rest_spend AS (
        SELECT restaurant_id, SUM(cost_inr) AS spend,
               NTILE(10) OVER (ORDER BY SUM(cost_inr) DESC) AS decile
        FROM fact_ad_clicks GROUP BY 1
    )
    SELECT ROUND(SUM(CASE WHEN decile = 1 THEN spend ELSE 0 END) * 100.0 / SUM(spend), 2)
    FROM rest_spend
""").fetchone()[0]
print(f"Q13. Top 10% advertisers share of spend: {q13}%")

# Q14: All-India GMV change in week 21 compared with week 20
q14 = con.execute("""
    SELECT cal.project_week, ROUND(SUM(o.items_value_inr), 2) AS gmv
    FROM fact_orders o
    JOIN (SELECT DISTINCT date, project_week FROM dim_calendar) cal USING (date)
    WHERE cal.project_week IN (20, 21) AND o.status = 'delivered'
    GROUP BY 1 ORDER BY 1
""").df()
w20, w21 = q14.iloc[0]['gmv'], q14.iloc[1]['gmv']
print(f"Q14. All-India GMV Wk 20: ₹{w20:,.2f} -> Wk 21: ₹{w21:,.2f} (Change: ₹{w21-w20:,.2f} / {(w21-w20)*100/w20:.2f}%)")

# Q15: Distinct customers who clicked an ad and then ordered from that restaurant
q15 = con.execute("""
    SELECT COUNT(DISTINCT c.customer_id)
    FROM fact_ad_clicks c
    JOIN fact_orders o
      ON c.customer_id = o.customer_id AND c.restaurant_id = o.restaurant_id
     AND o.order_ts >= c.click_ts
    WHERE o.status = 'delivered'
""").fetchone()[0]
print(f"Q15. Distinct customers who clicked and ordered: {q15:,}")

print("\n=== M4: WEEK 21 ROOT CAUSE DECOMPOSITION (KOLKATA) ===")
print(con.execute("""
    SELECT cal.project_week, s.platform, s.app_version, SUM(s.sessions) AS sessions
    FROM fact_sessions s
    JOIN dim_calendar cal ON s.date = cal.date AND s.city = cal.city
    WHERE s.city = 'Kolkata' AND cal.project_week IN (20, 21)
    GROUP BY 1, 2, 3 ORDER BY 2, 3, 1
""").df().to_string(index=False))

print("\nKolkata Orders & Status by Platform/App Version (Wk 20 vs 21):")
print(con.execute("""
    SELECT cal.project_week, o.platform, o.app_version, o.status, COUNT(*) AS orders, ROUND(SUM(o.items_value_inr), 2) AS gmv
    FROM fact_orders o
    JOIN dim_calendar cal ON o.date = cal.date AND o.city = cal.city
    WHERE o.city = 'Kolkata' AND cal.project_week IN (20, 21)
    GROUP BY 1, 2, 3, 4 ORDER BY 2, 3, 1, 4
""").df().to_string(index=False))
