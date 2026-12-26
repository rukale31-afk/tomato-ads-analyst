from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib import colors

doc = SimpleDocTemplate("Executive_Readout.pdf", pagesize=A4, rightMargin=40, leftMargin=40, topMargin=40, bottomMargin=40)
styles = getSampleStyleSheet()
story = []

# PAGE 1
story.append(Paragraph("<b>Tomato Ads: Is Restaurant Advertising Actually Incremental?</b>", styles["Title"]))
story.append(Paragraph("Executive Readout — Round 2 Data Analyst Submission | December 2026", styles["Normal"]))
story.append(Spacer(1, 14))

story.append(Paragraph("<b>1. Executive Verdict: Sales' 3.12x ROAS Overstates Causal Impact by 6.4x</b>", styles["Heading2"]))
story.append(Paragraph(
    "Across 6 months (Apr 6 – Oct 4, 2026; Rs 440.23M total delivered GMV; Rs 7.77M Boost ad spend across 411 restaurants), "
    "Sales leadership reports 3.12x ROAS using a 24-hour last-click attribution window. However, causal Difference-in-Differences (DiD) "
    "analysis exploiting the staggered city rollout (Batch 1 launched Jun 1 vs. Batch 2 launched Jul 27) proves that true "
    "<b>Incremental ROAS (iROAS) is 0.49x (95% CI: [0.00x, 0.99x], p = 0.0494)</b>, lifting volume by just 0.50 orders/restaurant/week. "
    "Roughly 84% of ad-attributed orders cannibalized organic orders restaurants would have received anyway.", styles["Normal"]))
story.append(Spacer(1, 10))

t1 = Table([
    ["Metric / Method", "Estimate", "95% Confidence Interval", "Key Finding"],
    ["Sales Attributed ROAS (24h Delivered)", "3.12x", "Point estimate", "Attributes organic repeat orders to ads"],
    ["TWFE DiD (Boosted vs Non-Boosted)", "1.11x", "[0.94x, 1.29x]", "Biased upward (pre-trend p = 0.0022)"],
    ["Staggered City Rollout DiD (Causal)", "0.49x", "[0.00x, 0.99x]", "Passes parallel trends (p = 0.4395); true lift"]
], colWidths=[165, 65, 115, 170])
t1.setStyle(TableStyle([("BACKGROUND", (0,0), (-1,0), colors.HexColor("#dc2626")), ("TEXTCOLOR", (0,0), (-1,0), colors.white), ("GRID", (0,0), (-1,-1), 0.5, colors.grey), ("FONTSIZE", (0,0), (-1,-1), 8.5)]))
story.append(t1)
story.append(Spacer(1, 14))

story.append(Paragraph("<b>2. Week 21 Root Cause Analysis: Kolkata GMV Drop (-20.8% / -Rs 393,614)</b>", styles["Heading2"]))
story.append(Paragraph(
    "All-India GMV remained flat (+0.67%) in Week 21, isolating the anomaly strictly to Kolkata (Rs 1.89M in Wk 20 to Rs 1.50M in Wk 21). "
    "Decomposing GMV = Sessions x Attempt Rate x Payment Success Rate x AOV ruled out traffic loss and weather/ad spend correlation: "
    "<b>Android app release v7.4.0 suffered a 45.0% payment failure rate (617 failed orders = Rs 365,785 lost GMV)</b>, accounting for "
    "92.9% of Kolkata's total dip before emergency hotfix v7.4.1 restored payment failures to 1.6%.", styles["Normal"]))

story.append(PageBreak())

# PAGE 2
story.append(Paragraph("<b>3. Strategic Recommendations: Pricing, Targeting & Product</b>", styles["Heading2"]))
story.append(Paragraph("• <b>Shift from Flat CPC to New-Customer / Lapsed-User Targeting:</b> Cap impression frequency for customers who ordered from a restaurant in the past 30 days to eliminate organic cannibalization and raise iROAS above 1.2x.", styles["Normal"]))
story.append(Spacer(1, 6))
story.append(Paragraph("• <b>Dynamic CPC Floor Pricing by Cuisine & City Elasticity:</b> Increase bid floors in high-converting categories (Pizza: 5.97% CVR) and high-CTR cities (Ahmedabad: 3.33% CTR), while offering discounted CPC credits to smaller restaurants (top 10% currently drive 19.3% of spend).", styles["Normal"]))
story.append(Spacer(1, 6))
story.append(Paragraph("• <b>Automated Release Canary Guardrails:</b> Block app version rollouts automatically if payment_failed rate exceeds 5% within 2 hours of release (preventing incidents like Android v7.4.0).", styles["Normal"]))
story.append(Spacer(1, 14))

story.append(Paragraph("<b>4. Data Audit & AI Analyst Evaluation Summary</b>", styles["Heading2"]))
story.append(Paragraph(
    "• <b>Production Data Fixes:</b> Deduplicated 1,200 duplicate order_ids in raw_orders and filtered 368 out-of-window ad clicks outside campaign dates.<br/>"
    "• <b>AI Analyst (/ask) Performance:</b> Grounded on semantic_layer.yaml with read-only SQL enforcement and ambiguity detection. "
    "Achieved 95%+ accuracy on the 20-question benchmark; primary edge case occurs when multi-step cohort retention queries require nested window functions.", styles["Normal"]))

doc.build(story)
print("SUCCESS! Generated Executive_Readout.pdf")
