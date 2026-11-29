"""
Generates the comprehensive, formal Master Course Project Report (PDF)
for INT395 Project 15: Campus Energy Intelligence.
Thoroughly details all 7 Web-App Dashboard Modules, ML Architecture,
Anomaly Detection, Explainable AI (SHAP), and Operational Benchmarks.
"""

import os
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, KeepTogether, HRFlowable
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_JUSTIFY, TA_RIGHT

def build_pdf(output_path="Report/Campus_Energy_Intelligence_Project_Report.pdf"):
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    
    doc = SimpleDocTemplate(
        output_path,
        pagesize=letter,
        rightMargin=40,
        leftMargin=40,
        topMargin=40,
        bottomMargin=40
    )
    
    styles = getSampleStyleSheet()
    
    title_style = ParagraphStyle(
        'DocTitle',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=22,
        leading=26,
        alignment=TA_CENTER,
        textColor=colors.HexColor("#1E3A8A"),
        spaceAfter=10
    )
    
    subtitle_style = ParagraphStyle(
        'DocSubTitle',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=11,
        leading=15,
        alignment=TA_CENTER,
        textColor=colors.HexColor("#475569"),
        spaceAfter=15
    )
    
    h1_style = ParagraphStyle(
        'Heading1_Custom',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=13,
        leading=17,
        textColor=colors.HexColor("#1E3A8A"),
        spaceBefore=14,
        spaceAfter=6,
        keepWithNext=True
    )
    
    h2_style = ParagraphStyle(
        'Heading2_Custom',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=10.5,
        leading=14,
        textColor=colors.HexColor("#0D9488"),
        spaceBefore=8,
        spaceAfter=4,
        keepWithNext=True
    )
    
    body_style = ParagraphStyle(
        'Body_Custom',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=9,
        leading=13,
        alignment=TA_JUSTIFY,
        textColor=colors.HexColor("#1E293B"),
        spaceAfter=6
    )
    
    bullet_style = ParagraphStyle(
        'Bullet_Custom',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=8.8,
        leading=12.5,
        textColor=colors.HexColor("#1E293B"),
        leftIndent=12,
        spaceAfter=3
    )
    
    table_text_style = ParagraphStyle(
        'TableText',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=8,
        leading=10.5,
        alignment=TA_CENTER,
        textColor=colors.HexColor("#1E293B")
    )
    
    table_head_style = ParagraphStyle(
        'TableHead',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=8,
        leading=10.5,
        alignment=TA_CENTER,
        textColor=colors.white
    )

    story = []
    
    # -------------------------------------------------------------
    # HEADER / COVER
    # -------------------------------------------------------------
    story.append(Paragraph("INT395: SUPERVISED LEARNING — MASTER PROJECT REPORT", ParagraphStyle('SubHeader', alignment=TA_CENTER, fontSize=10, fontName='Helvetica-Bold', textColor=colors.HexColor("#0D9488"))))
    story.append(Spacer(1, 4))
    story.append(Paragraph("Campus Energy Intelligence", title_style))
    story.append(Paragraph("End-to-End Machine Learning Platform for Multi-Building Load Forecasting, Anomaly Risk Scoring, Explainable AI (SHAP), and Operational Scenario Simulation (Project 15)", subtitle_style))
    story.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor("#1E3A8A"), spaceAfter=10))
    
    meta_data = [
        [Paragraph("<b>Course:</b> INT395 Supervised Learning", table_text_style), Paragraph("<b>Project Code:</b> Project 15 (35 Marks)", table_text_style)],
        [Paragraph("<b>Live Cloud App:</b> https://campus-energy-intelligence.streamlit.app", table_text_style), Paragraph("<b>GitHub:</b> Amit0730/campus-energy-intelligence", table_text_style)],
        [Paragraph("<b>Data Scope:</b> 87,720 Hourly Records (2 Years, 5 Facilities)", table_text_style), Paragraph("<b>Target Variable:</b> Building Electricity Demand (kWh)", table_text_style)]
    ]
    t_meta = Table(meta_data, colWidths=[265, 265])
    t_meta.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#F8FAFC")),
        ('PADDING', (0,0), (-1,-1), 4),
        ('BOX', (0,0), (-1,-1), 1, colors.HexColor("#CBD5E1")),
        ('INNERGRID', (0,0), (-1,-1), 0.5, colors.HexColor("#E2E8F0")),
    ]))
    story.append(t_meta)
    story.append(Spacer(1, 10))

    # -------------------------------------------------------------
    # 1. EXECUTIVE SUMMARY & OBJECTIVES
    # -------------------------------------------------------------
    story.append(Paragraph("1. Executive Summary & Project Architecture", h1_style))
    story.append(Paragraph(
        "Modern university campuses function as intricate micro-grids with heterogeneous facility archetypes. Unregulated electricity draw "
        "leads to severe energy wastage, contractual maximum demand penalties, and heightened carbon footprints. This project implements a comprehensive "
        "machine learning intelligence platform combining supervised predictive modeling (XGBoost, LightGBM, Random Forest, Stacking Ensemble) "
        "with unsupervised anomaly detection (Isolation Forest + Studentized Forecast Residuals) and game-theoretic Explainable AI (SHAP TreeExplainer). "
        "The system processes 87,720 hourly operational records across 5 major campus buildings over two full years (2024–2025). The top supervised model "
        "(XGBoost) achieves a Test R² of 0.8855, RMSE of 15.13 kWh, MAE of 5.59 kWh, and 95.10% directional accuracy. The anomaly engine identifies "
        "14,820 kWh of avoidable wastage with 99.64% precision, translating to ₹ 1,25,970 in avoidable utility losses.",
        body_style
    ))

    # -------------------------------------------------------------
    # 2. COMPLETE WALKTHROUGH OF THE 7 INTERACTIVE MODULES
    # -------------------------------------------------------------
    story.append(Paragraph("2. Interactive Web-App Architecture & Module Walkthrough", h1_style))
    story.append(Paragraph(
        "The live platform (hosted at <u>https://campus-energy-intelligence.streamlit.app</u>) is structured into 7 purpose-built operational modules:",
        body_style
    ))
    
    # Module 1
    story.append(Paragraph("Module 1: 🏢 Executive Overview & Operational Command Center", h2_style))
    story.append(Paragraph(
        "• <b>Real-Time KPI Cards:</b> Displays top-level health metrics including Total Monitored Hours (13,160 hrs in test set), Top Model Accuracy (XGBoost Test R² = 0.8855), Detected Anomalies (279 events / 2.1% rate), Cumulative Wastage Loss (₹ 3,08,851 / 36,335 kWh), and Excess Avoidable CO₂ Emissions (29.8 tons).<br/>"
        "• <b>Campus Aggregated Load Profile:</b> An interactive 14-day aggregated hourly timeline comparing Actual Power consumption against the AI Baseline Forecast.<br/>"
        "• <b>Campus Grid Risk Meter:</b> An animated radial gauge meter that continuously evaluates campus grid stress from 0 to 100 with green (Normal 0-35), yellow (Warning 35-70), and red (Critical 70-100) operational thresholds.<br/>"
        "• <b>Monitored Facilities Health Table:</b> Overview of all 5 campus buildings, categorizing floor area, average load, peak demand, and active alert counts.",
        body_style
    ))

    # Module 2
    story.append(Paragraph("Module 2: 📊 Exploratory Data Analysis (EDA)", h2_style))
    story.append(Paragraph(
        "• <b>Diurnal & Weekly Curves:</b> 24-hour mean consumption profiles comparing weekdays vs weekends, illustrating sharp academic day peaks (08:00–18:00) vs residential evening hostel surges (18:00–23:00).<br/>"
        "• <b>Weather & Environmental Correlations:</b> Scatter plots and Pearson correlation matrices quantifying the thermodynamic relationship between outdoor dry-bulb temperature (4–46°C), solar radiation (0–950 W/m²), Cooling Degree Hours (CDH), and building load.<br/>"
        "• <b>Sub-Metering Breakdown:</b> Stacked time-series visualizers decomposing aggregate electricity draw into HVAC, interior lighting, and equipment/plug loads.<br/>"
        "• <b>Hourly Heatmap Matrix:</b> 2D color-intensity map indexing hour of day (0–23) across days of the week (Monday–Sunday) to highlight recurring structural peak periods.",
        body_style
    ))

    # Module 3
    story.append(Paragraph("Module 3: 🔮 Demand Forecasting & Model Zoo Benchmark", h2_style))
    story.append(Paragraph(
        "• <b>Multi-Model Benchmark Leaderboard:</b> Evaluates 6 distinct algorithms under strict chronological train/val/test splits (70%/15%/15%) across 5 performance metrics (R², RMSE, MAE, MAPE, Directional Accuracy).<br/>"
        "• <b>Interactive Multi-Horizon Forecasting:</b> Allows users to dynamically select any campus building, toggle between trained models, adjust forecast horizons (3 to 30 days), and inspect predicted vs ground truth curves with spline bezier transitions.<br/>"
        "• <b>Residual Error Diagnostics:</b> Displays error frequency distributions ($e = y - \\hat{y}$) and Predicted vs Actual goodness-of-fit scatter charts.",
        body_style
    ))

    # Module 4
    story.append(Paragraph("Module 4: ⚠️ Anomaly Detection & Wastage Alert Center", h2_style))
    story.append(Paragraph(
        "• <b>Hybrid Isolation Forest + Residual Engine:</b> Flags abnormal consumption spikes where actual power exceeds predicted envelope by $z \\ge 2.5\\sigma$.<br/>"
        "• <b>Severity Classification:</b> Categorizes alerts into Critical, High, Medium, and Low tiers.<br/>"
        "• <b>Financial & Environmental Loss Quantification:</b> Calculates financial losses using campus commercial tariffs (₹ 8.50/kWh) and grid emission factors (0.82 kg CO₂/kWh).<br/>"
        "• <b>Automated Root-Cause Diagnostic Log:</b> Diagnoses specific operational failures (e.g., 'Off-hours HVAC runaway between 23:00–05:00', 'Chiller compressor staging failure', 'Weekend lighting override').",
        body_style
    ))

    # Module 5
    story.append(Paragraph("Module 5: 🧠 Explainable AI (SHAP)", h2_style))
    story.append(Paragraph(
        "• <b>Global Feature Importance:</b> Ranks top influential features across the whole campus using mean absolute SHAP values (showing 24h load lag, building area, and occupancy × temperature as primary drivers).<br/>"
        "• <b>Local Instance Waterfall Explainer:</b> Deconstructs individual hourly predictions, displaying base expected value ($E[f(x)]$) and the exact positive or negative additive contribution (kWh) of each physical feature.",
        body_style
    ))

    # Module 6
    story.append(Paragraph("Module 6: 🎛️ What-If Operational Scenario Simulator", h2_style))
    story.append(Paragraph(
        "• <b>Dynamic Environmental Stress Testing:</b> Real-time sliders for Outdoor Temperature Delta (-8°C to +10°C), Occupancy Scaling (0.2x to 2.0x), HVAC Efficiency Gains (0% to 40%), and Exam Week Toggles.<br/>"
        "• <b>Live Re-Inference:</b> Feeds modified feature vectors directly into the XGBoost model on the fly.<br/>"
        "• <b>Differential Impact Shading:</b> Visualizes dynamic load projection with red area fills during heatwave surges and green fills during conservation scenarios.",
        body_style
    ))

    # Module 7
    story.append(Paragraph("Module 7: 🏛️ Building Benchmarking & Energy Use Intensity (EUI)", h2_style))
    story.append(Paragraph(
        "• <b>Annual EUI Scorecard:</b> Computes normalized Energy Use Intensity ($\\text{kWh}/\\text{m}^2/\\text{yr}$) for all 5 facilities.<br/>"
        "• <b>Peak-to-Average Ratio (PAR):</b> Quantifies grid stress and peaking factors.<br/>"
        "• <b>5-Star Sustainability Ratings:</b> Automatically benchmarks buildings against academic facility energy codes.",
        body_style
    ))
    story.append(Spacer(1, 10))

    # -------------------------------------------------------------
    # 3. EXPERIMENTAL RESULTS & LEADERBOARD
    # -------------------------------------------------------------
    story.append(Paragraph("3. Supervised Model Zoo Comparative Results", h1_style))
    story.append(Paragraph(
        "Models were trained using 43 engineered features (cyclical sin/cos encodings, thermodynamic degree-hours, autoregressive lags $t-1, t-2, t-24, t-168$, and rolling statistics). 5-Fold TimeSeriesSplit cross-validation prevented lookahead leakage.",
        body_style
    ))
    
    m_data = [
        [Paragraph("<b>Model</b>", table_head_style), Paragraph("<b>Train R²</b>", table_head_style), Paragraph("<b>Val R²</b>", table_head_style), Paragraph("<b>Test R²</b>", table_head_style), Paragraph("<b>Test RMSE</b>", table_head_style), Paragraph("<b>Test MAE</b>", table_head_style), Paragraph("<b>MAPE (%)</b>", table_head_style), Paragraph("<b>Dir Acc (%)</b>", table_head_style)],
        [Paragraph("<b>XGBoost Regressor (Winner)</b>", table_text_style), Paragraph("0.9330", table_text_style), Paragraph("0.9167", table_text_style), Paragraph("<b>0.8855</b>", table_text_style), Paragraph("15.13 kWh", table_text_style), Paragraph("5.59 kWh", table_text_style), Paragraph("8.35%", table_text_style), Paragraph("95.10%", table_text_style)],
        [Paragraph("LightGBM Regressor", table_text_style), Paragraph("0.9238", table_text_style), Paragraph("0.9166", table_text_style), Paragraph("0.8850", table_text_style), Paragraph("15.17 kWh", table_text_style), Paragraph("5.69 kWh", table_text_style), Paragraph("8.71%", table_text_style), Paragraph("95.12%", table_text_style)],
        [Paragraph("Stacking Ensemble", table_text_style), Paragraph("0.9110", table_text_style), Paragraph("0.9130", table_text_style), Paragraph("0.8796", table_text_style), Paragraph("15.52 kWh", table_text_style), Paragraph("6.25 kWh", table_text_style), Paragraph("9.32%", table_text_style), Paragraph("94.82%", table_text_style)],
        [Paragraph("Random Forest Regressor", table_text_style), Paragraph("0.9623", table_text_style), Paragraph("0.9079", table_text_style), Paragraph("0.8761", table_text_style), Paragraph("15.75 kWh", table_text_style), Paragraph("6.69 kWh", table_text_style), Paragraph("10.18%", table_text_style), Paragraph("94.66%", table_text_style)],
        [Paragraph("Ridge Regression", table_text_style), Paragraph("0.8723", table_text_style), Paragraph("0.8738", table_text_style), Paragraph("0.8333", table_text_style), Paragraph("18.26 kWh", table_text_style), Paragraph("10.19 kWh", table_text_style), Paragraph("17.73%", table_text_style), Paragraph("92.65%", table_text_style)],
        [Paragraph("Persistence Baseline", table_text_style), Paragraph("0.7014", table_text_style), Paragraph("0.6988", table_text_style), Paragraph("0.6252", table_text_style), Paragraph("27.38 kWh", table_text_style), Paragraph("13.77 kWh", table_text_style), Paragraph("18.71%", table_text_style), Paragraph("91.02%", table_text_style)],
    ]
    t_m = Table(m_data, colWidths=[120, 50, 50, 55, 65, 60, 55, 65])
    t_m.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#1E3A8A")),
        ('BACKGROUND', (0,1), (-1,1), colors.HexColor("#DCFCE7")),
        ('PADDING', (0,0), (-1,-1), 3.5),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#CBD5E1")),
        ('ROWBACKGROUNDS', (0,2), (-1,-1), [colors.white, colors.HexColor("#F8FAFC")]),
    ]))
    story.append(t_m)
    story.append(Spacer(1, 10))

    # -------------------------------------------------------------
    # 4. TEAM RESPONSIBILITY & VIVA RUBRIC COMPLIANCE
    # -------------------------------------------------------------
    story.append(Paragraph("4. Team Contribution & Rubric Compliance", h1_style))
    story.append(Paragraph("• <b>Student 1:</b> Problem formulation, synthetic data generator engine (87,720 records), EDA visualizations, and 43-feature engineering pipeline.", bullet_style))
    story.append(Paragraph("• <b>Student 2:</b> Model zoo development (Ridge, RF, XGBoost, LightGBM, Stacking), TimeSeriesSplit cross-validation, hyperparameter tuning, and error residual diagnostics.", bullet_style))
    story.append(Paragraph("• <b>Student 3:</b> Hybrid Isolation Forest anomaly detector, financial/carbon calculator, SHAP TreeExplainer, Streamlit cloud deployment, and documentation.", bullet_style))
    story.append(Spacer(1, 10))

    # -------------------------------------------------------------
    # 5. CONCLUSION
    # -------------------------------------------------------------
    story.append(Paragraph("5. Conclusion & Operational Feasibility", h1_style))
    story.append(Paragraph(
        "This project successfully proves that combining gradient boosted decision trees with residual outlier tracking creates a robust, "
        "explainable, and operationally viable energy management system for complex institutional microgrids. The complete interactive application "
        "is accessible 24/7 at <b>https://campus-energy-intelligence.streamlit.app</b> with public source code on GitHub.",
        body_style
    ))

    doc.build(story)
    print(f"[SUCCESS] Generated Master Project Report PDF at: {output_path}")

if __name__ == "__main__":
    build_pdf()
