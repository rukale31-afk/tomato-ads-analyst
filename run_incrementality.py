import duckdb
import pandas as pd
import numpy as np
import statsmodels.formula.api as smf

db_path = r"C:\Users\91766\Downloads\New Folder\Project\tomato_ads.duckdb"
con = duckdb.connect(db_path)

panel = con.execute("""
    WITH weeks AS (
        SELECT DISTINCT project_week, MIN(date) AS week_start
        FROM dim_calendar
        GROUP BY 1
    ),
    boosted_restaurants AS (
        SELECT DISTINCT restaurant_id FROM dim_campaigns
    ),
    weekly_orders AS (
        SELECT o.restaurant_id, cal.project_week,
               COUNT(*) AS delivered_orders,
               SUM(o.items_value_inr) AS delivered_gmv
        FROM fact_orders o
        JOIN dim_calendar cal ON o.date = cal.date AND o.city = cal.city
        WHERE o.status = 'delivered'
        GROUP BY 1, 2
    ),
    weekly_spend AS (
        SELECT c.restaurant_id, cal.project_week,
               SUM(c.cost_inr) AS ad_spend
        FROM fact_ad_clicks c
        JOIN dim_restaurants r USING (restaurant_id)
        JOIN dim_calendar cal ON c.date = cal.date AND r.city = cal.city
        GROUP BY 1, 2
    )
    SELECT 
        r.restaurant_id,
        r.city,
        w.project_week,
        CASE WHEN w.week_start >= r.city_launch_date THEN 1 ELSE 0 END AS city_post_launch,
        CASE WHEN b.restaurant_id IS NOT NULL THEN 1 ELSE 0 END AS ever_boosted,
        CASE WHEN COALESCE(s.ad_spend, 0) > 0 THEN 1 ELSE 0 END AS active_boost_week,
        COALESCE(o.delivered_orders, 0) AS orders,
        COALESCE(o.delivered_gmv, 0.0) AS gmv,
        COALESCE(s.ad_spend, 0.0) AS ad_spend
    FROM dim_restaurants r
    CROSS JOIN weeks w
    LEFT JOIN boosted_restaurants b ON r.restaurant_id = b.restaurant_id
    LEFT JOIN weekly_orders o ON r.restaurant_id = o.restaurant_id AND w.project_week = o.project_week
    LEFT JOIN weekly_spend s ON r.restaurant_id = s.restaurant_id AND w.project_week = s.project_week
""").df()

panel['batch1'] = panel['city'].isin(['Bengaluru', 'Hyderabad', 'Pune', 'Chennai']).astype(int)

print("=== 1. PARALLEL TRENDS CHECKS ===")
# Check A: Batch 1 vs Batch 2 cities in Weeks 1-8 (before ANY city launched)
pre_all = panel[panel['project_week'] <= 8].copy()
pt_city = smf.ols("gmv ~ project_week * batch1", data=pre_all).fit(
    cov_type='cluster', cov_kwds={'groups': pre_all['restaurant_id']}
)
print(f"A) City Rollout Parallel Trends (Batch 1 vs Batch 2, Wks 1-8): coef = {pt_city.params['project_week:batch1']:.2f}, p-value = {pt_city.pvalues['project_week:batch1']:.4f}")

# Check B: Self-selected Boosted vs Non-Boosted pre-launch
pre_launch = panel[panel['city_post_launch'] == 0].copy()
pt_sel = smf.ols("gmv ~ project_week * ever_boosted + C(city)", data=pre_launch).fit(
    cov_type='cluster', cov_kwds={'groups': pre_launch['restaurant_id']}
)
print(f"B) Self-Selection Pre-Trend (Boosted vs Non-Boosted): coef = {pt_sel.params['project_week:ever_boosted']:.2f}, p-value = {pt_sel.pvalues['project_week:ever_boosted']:.4f}")

print("\n=== 2. CLEAN DIFFERENCE-IN-DIFFERENCES WITH EXACT 95% CIs ===")
# Model 1: Natural Experiment (Weeks 1-16, Batch 1 vs Batch 2 cities, clustered by restaurant)
clean_window = panel[panel['project_week'] <= 16].copy()
clean_window['did_term'] = clean_window['batch1'] * (clean_window['project_week'] >= 9).astype(int)

did_city = smf.ols("gmv ~ did_term + C(restaurant_id) + C(project_week)", data=clean_window).fit(
    cov_type='cluster', cov_kwds={'groups': clean_window['restaurant_id']}
)
itt_lift = did_city.params['did_term']
itt_ci = did_city.conf_int().loc['did_term']
avg_spend_b1 = clean_window[(clean_window['batch1'] == 1) & (clean_window['project_week'] >= 9)]['ad_spend'].mean()
print(f"1) Staggered Rollout DiD (Exogenous City Launch, Wks 1-16):")
print(f"   Weekly GMV Lift: ₹{itt_lift:,.2f} (95% CI: [₹{itt_ci[0]:,.2f}, ₹{itt_ci[1]:,.2f}]), p={did_city.pvalues['did_term']:.4f}")
print(f"   Incremental ROAS (iROAS): {itt_lift/avg_spend_b1:.2f}x (95% CI: [{itt_ci[0]/avg_spend_b1:.2f}x, {itt_ci[1]/avg_spend_b1:.2f}x])")

# Model 2: Full 26-Week TWFE on Boosted Restaurants Post-Launch
panel['treated_post'] = panel['ever_boosted'] * panel['city_post_launch']
did_full = smf.ols("gmv ~ treated_post + C(restaurant_id) + C(project_week)", data=panel).fit(
    cov_type='cluster', cov_kwds={'groups': panel['restaurant_id']}
)
full_lift = did_full.params['treated_post']
full_ci = did_full.conf_int().loc['treated_post']
avg_spend_full = panel[(panel['ever_boosted'] == 1) & (panel['city_post_launch'] == 1)]['ad_spend'].mean()
print(f"\n2) Full 26-Week TWFE DiD (Ever-Boosted x Post-Launch):")
print(f"   Weekly GMV Lift: ₹{full_lift:,.2f} (95% CI: [₹{full_ci[0]:,.2f}, ₹{full_ci[1]:,.2f}]), p={did_full.pvalues['treated_post']:.4f}")
print(f"   Incremental ROAS (iROAS): {full_lift/avg_spend_full:.2f}x (95% CI: [{full_ci[0]/avg_spend_full:.2f}x, {full_ci[1]/avg_spend_full:.2f}x])")

# Model 3: Incremental Orders Lift (Weeks 1-16)
did_orders = smf.ols("orders ~ did_term + C(restaurant_id) + C(project_week)", data=clean_window).fit(
    cov_type='cluster', cov_kwds={'groups': clean_window['restaurant_id']}
)
ord_lift = did_orders.params['did_term']
ord_ci = did_orders.conf_int().loc['did_term']
print(f"\n3) Incremental Orders Lift (Wks 1-16): {ord_lift:.2f} orders/rest/wk (95% CI: [{ord_ci[0]:.2f}, {ord_ci[1]:.2f}])")

