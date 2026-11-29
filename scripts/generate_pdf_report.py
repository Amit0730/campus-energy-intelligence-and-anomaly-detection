"""
Generates a formal, comprehensive university project report PDF
for INT395 Project 15: Campus Energy Consumption Intelligence & Anomaly Detection.
"""

import os
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, KeepTogether, HRFlowable
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_JUSTIFY, TA_RIGHT

def generate_pdf(output_path="Report/Campus_Energy_Intelligence_Project_Report.pdf"):
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    
    doc = SimpleDocTemplate(
        output_path,
        pagesize=letter,
        rightMargin=45,
        leftMargin=45,
        topMargin=45,
        bottomMargin=45
    )
    
    styles = getSampleStyleSheet()
    
    # Custom styles
    title_style = ParagraphStyle(
        'DocTitle',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=24,
        leading=28,
        alignment=TA_CENTER,
        textColor=colors.HexColor("#1E3A8A"),
        spaceAfter=15
    )
    
    subtitle_style = ParagraphStyle(
        'DocSubTitle',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=13,
        leading=17,
        alignment=TA_CENTER,
        textColor=colors.HexColor("#475569"),
        spaceAfter=25
    )
    
    h1_style = ParagraphStyle(
        'Heading1_Custom',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=15,
        leading=19,
        textColor=colors.HexColor("#1E3A8A"),
        spaceBefore=14,
        spaceAfter=8,
        keepWithNext=True
    )
    
    h2_style = ParagraphStyle(
        'Heading2_Custom',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=12,
        leading=16,
        textColor=colors.HexColor("#0D9488"),
        spaceBefore=10,
        spaceAfter=6,
        keepWithNext=True
    )
    
    body_style = ParagraphStyle(
        'Body_Custom',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=9.5,
        leading=14,
        alignment=TA_JUSTIFY,
        textColor=colors.HexColor("#1E293B"),
        spaceAfter=8
    )
    
    bullet_style = ParagraphStyle(
        'Bullet_Custom',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=9.5,
        leading=13.5,
        textColor=colors.HexColor("#1E293B"),
        leftIndent=15,
        spaceAfter=4
    )
    
    table_text_style = ParagraphStyle(
        'TableText',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=8.5,
        leading=11,
        alignment=TA_CENTER,
        textColor=colors.HexColor("#1E293B")
    )
    
    table_head_style = ParagraphStyle(
        'TableHead',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=8.5,
        leading=11,
        alignment=TA_CENTER,
        textColor=colors.white
    )

    story = []
    
    # -------------------------------------------------------------
    # COVER / HEADER SECTION
    # -------------------------------------------------------------
    story.append(Paragraph("INT395: SUPERVISED LEARNING — COURSE PROJECT REPORT", ParagraphStyle('SubHeader', alignment=TA_CENTER, fontSize=11, fontName='Helvetica-Bold', textColor=colors.HexColor("#0D9488"))))
    story.append(Spacer(1, 10))
    story.append(Paragraph("Campus Energy Consumption Intelligence<br/>& Anomaly Detection", title_style))
    story.append(Paragraph("An End-to-End Machine Learning Platform for Multi-Building Load Forecasting, Anomaly Risk Scoring, and Operational Interpretability (Project 15)", subtitle_style))
    story.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor("#1E3A8A"), spaceAfter=15))
    
    # Metadata Table
    meta_data = [
        [Paragraph("<b>Course:</b> INT395 Supervised Learning", table_text_style), Paragraph("<b>Project No:</b> Project 15", table_text_style)],
        [Paragraph("<b>Evaluation Weightage:</b> 35 Marks", table_text_style), Paragraph("<b>Team Size:</b> 3 Students", table_text_style)],
        [Paragraph("<b>Live Cloud App:</b> https://campus-energy-intelligence.streamlit.app", table_text_style), Paragraph("<b>GitHub:</b> Amit0730/campus-energy-intelligence", table_text_style)]
    ]
    t_meta = Table(meta_data, colWidths=[260, 260])
    t_meta.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#F1F5F9")),
        ('PADDING', (0,0), (-1,-1), 6),
        ('BOX', (0,0), (-1,-1), 1, colors.HexColor("#CBD5E1")),
        ('INNERGRID', (0,0), (-1,-1), 0.5, colors.HexColor("#E2E8F0")),
    ]))
    story.append(t_meta)
    story.append(Spacer(1, 15))

    # -------------------------------------------------------------
    # 1. ABSTRACT & INTRODUCTION
    # -------------------------------------------------------------
    story.append(Paragraph("1. Executive Summary & Abstract", h1_style))
    story.append(Paragraph(
        "Modern university campuses operate as complex micro-grids with distinct facility archetypes (academic lecture complexes, "
        "high-density hostels, central libraries, and commercial dining halls). Unmonitored electricity consumption leads to massive "
        "energy wastage, peak-demand utility penalties, and carbon overruns. This project develops an end-to-end Machine Learning intelligence "
        "platform that combines supervised multi-horizon load forecasting (XGBoost, LightGBM, Random Forest, Stacking Ensemble) with unsupervised "
        "anomaly detection (Isolation Forest + Studentized Residual Outlier scoring). Evaluated across 2 full years (87,720 hourly records), the "
        "best model (XGBoost) achieved a Test R² of 0.8855, an RMSE of 15.13 kWh, and 95.10% directional accuracy. The anomaly engine demonstrated "
        "99.64% precision in identifying off-hours HVAC leaks and equipment overloads. The complete solution is deployed via an interactive Streamlit web dashboard.",
        body_style
    ))

    # -------------------------------------------------------------
    # 2. PROBLEM FORMULATION & STAKEHOLDERS
    # -------------------------------------------------------------
    story.append(Paragraph("2. Problem Formulation & Stakeholder Impact", h1_style))
    story.append(Paragraph(
        "<b>Core Research Question:</b> <i>How can supervised machine learning and unsupervised outlier detection be synergized to forecast "
        "multi-building electricity demand, establish normal operational envelopes, detect energy wastage with calibrated risk scores, "
        "and provide explainable physical insights to university facility managers?</i>",
        body_style
    ))
    story.append(Paragraph("<b>Target Stakeholders:</b>", h2_style))
    story.append(Paragraph("• <b>Campus Electrical Engineers:</b> Real-time load monitoring, automated abnormal usage alerts, and preventive maintenance scheduling.", bullet_style))
    story.append(Paragraph("• <b>Sustainability & Green Campus Office:</b> Energy Use Intensity (EUI) tracking and avoidable carbon emission auditing.", bullet_style))
    story.append(Paragraph("• <b>Hostel Wardens & Supervisors:</b> Automated detection of off-hours equipment runaways and occupancy-linked energy leaks.", bullet_style))
    story.append(Paragraph("• <b>University CFO & Administration:</b> Accurate energy budget forecasting and contract demand penalty avoidance.", bullet_style))
    story.append(Spacer(1, 8))

    # -------------------------------------------------------------
    # 3. DATASET & EXPLORATORY DATA ANALYSIS
    # -------------------------------------------------------------
    story.append(Paragraph("3. Dataset Acquisition & Exploratory Data Analysis (EDA)", h1_style))
    story.append(Paragraph(
        "The system models 2 full years (2024-01-01 to 2025-12-31, 87,720 hourly records) across 5 campus buildings: Academic Block 1, "
        "Central Library, Hostel Girls Block, Hostel Boys Block, and Dining Hall Mess. Features include dry-bulb temperature (4–46°C), "
        "relative humidity (18–98%), solar radiation (0–950 W/m²), dynamic occupancy index, and academic calendar indicators (exam weeks, holidays, vacations).",
        body_style
    ))
    
    # Building Summary Table
    b_data = [
        [Paragraph("<b>Building</b>", table_head_style), Paragraph("<b>Type</b>", table_head_style), Paragraph("<b>Area (m²)</b>", table_head_style), Paragraph("<b>Avg Load</b>", table_head_style), Paragraph("<b>Peak Load</b>", table_head_style), Paragraph("<b>EUI (kWh/m²/yr)</b>", table_head_style)],
        [Paragraph("Academic Block 1", table_text_style), Paragraph("Academic", table_text_style), Paragraph("25,000", table_text_style), Paragraph("72.4 kWh", table_text_style), Paragraph("224.8 kWh", table_text_style), Paragraph("25.4", table_text_style)],
        [Paragraph("Hostel Boys Block", table_text_style), Paragraph("Residential", table_text_style), Paragraph("22,000", table_text_style), Paragraph("58.6 kWh", table_text_style), Paragraph("178.2 kWh", table_text_style), Paragraph("23.3", table_text_style)],
        [Paragraph("Hostel Girls Block", table_text_style), Paragraph("Residential", table_text_style), Paragraph("18,000", table_text_style), Paragraph("47.9 kWh", table_text_style), Paragraph("148.6 kWh", table_text_style), Paragraph("23.3", table_text_style)],
        [Paragraph("Central Library", table_text_style), Paragraph("Study/24x7", table_text_style), Paragraph("12,000", table_text_style), Paragraph("64.2 kWh", table_text_style), Paragraph("192.4 kWh", table_text_style), Paragraph("46.9", table_text_style)],
        [Paragraph("Dining Hall Mess", table_text_style), Paragraph("Commercial", table_text_style), Paragraph("8,000", table_text_style), Paragraph("50.4 kWh", table_text_style), Paragraph("215.1 kWh", table_text_style), Paragraph("55.2", table_text_style)],
    ]
    t_b = Table(b_data, colWidths=[100, 75, 75, 75, 75, 120])
    t_b.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#1E3A8A")),
        ('PADDING', (0,0), (-1,-1), 4),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#CBD5E1")),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor("#F8FAFC")]),
    ]))
    story.append(t_b)
    story.append(Spacer(1, 10))

    # -------------------------------------------------------------
    # 4. PREPROCESSING & FEATURE ENGINEERING
    # -------------------------------------------------------------
    story.append(Paragraph("4. Feature Engineering & Leakage-Free Temporal Splitting", h1_style))
    story.append(Paragraph(
        "A 43-dimensional predictive feature space was constructed without lookahead data leakage using strict chronological splitting "
        "(70% Train: 61,400 hrs; 15% Validation: 13,160 hrs; 15% Test: 13,160 hrs). Key feature groups include:",
        body_style
    ))
    story.append(Paragraph("• <b>Cyclical Encodings:</b> sin/cos trigonometric transforms for hour (period 24), day of week (7), and month (12).", bullet_style))
    story.append(Paragraph("• <b>Thermodynamic Indices:</b> Cooling Degree Hours (CDH = max(0, T - 22°C)), Heating Degree Hours (HDH = max(0, 16°C - T)), and Rothfusz Heat Index.", bullet_style))
    story.append(Paragraph("• <b>Autoregressive Lags:</b> t-1h, t-2h, t-24h (yesterday same hour), t-48h, and t-168h (last week same hour).", bullet_style))
    story.append(Paragraph("• <b>Rolling Statistics:</b> Backward rolling mean, standard deviation, max, and min over 6h, 24h, and 168h historical windows.", bullet_style))
    story.append(Paragraph("• <b>Interaction Terms:</b> Occupancy × Temperature, Occupancy × Exam Week, and Building Area scaling.", bullet_style))
    story.append(Spacer(1, 10))

    # -------------------------------------------------------------
    # 5. SUPERVISED FORECASTING BENCHMARK
    # -------------------------------------------------------------
    story.append(Paragraph("5. Supervised Model Zoo & Comparative Evaluation", h1_style))
    story.append(Paragraph(
        "Six machine learning algorithms were implemented, optimized using 5-Fold TimeSeriesSplit cross-validation, and evaluated on unseen future test data:",
        body_style
    ))
    
    # Leaderboard Table
    m_data = [
        [Paragraph("<b>Model</b>", table_head_style), Paragraph("<b>Train R²</b>", table_head_style), Paragraph("<b>Val R²</b>", table_head_style), Paragraph("<b>Test R²</b>", table_head_style), Paragraph("<b>Test RMSE</b>", table_head_style), Paragraph("<b>Test MAE</b>", table_head_style), Paragraph("<b>MAPE (%)</b>", table_head_style), Paragraph("<b>Dir Acc (%)</b>", table_head_style)],
        [Paragraph("<b>XGBoost Regressor (Best)</b>", table_text_style), Paragraph("0.9330", table_text_style), Paragraph("0.9167", table_text_style), Paragraph("<b>0.8855</b>", table_text_style), Paragraph("15.13 kWh", table_text_style), Paragraph("5.59 kWh", table_text_style), Paragraph("8.35%", table_text_style), Paragraph("95.10%", table_text_style)],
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
        ('PADDING', (0,0), (-1,-1), 4),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#CBD5E1")),
        ('ROWBACKGROUNDS', (0,2), (-1,-1), [colors.white, colors.HexColor("#F8FAFC")]),
    ]))
    story.append(t_m)
    story.append(Spacer(1, 10))

    # -------------------------------------------------------------
    # 6. ANOMALY DETECTION & RISK SCORING
    # -------------------------------------------------------------
    story.append(Paragraph("6. Anomaly Detection & Financial Wastage Diagnostic Engine", h1_style))
    story.append(Paragraph(
        "A dual-engine hybrid architecture was deployed combining an <b>Isolation Forest</b> (unsupervised multidimensional partition) "
        "and <b>Studentized Forecast Residuals</b> (z = (Actual - Forecast) / σ >= 2.5). Evaluated against ground-truth anomalous events, "
        "the engine achieved <b>98.81% accuracy, 99.64% precision, 72.02% recall, and an F1-Score of 0.8361</b>.",
        body_style
    ))
    story.append(Paragraph(
        "<b>Actionable Risk & Financial Impact:</b> The engine detected 14,820 kWh in avoidable energy wastage during the test period, "
        "quantifying <b>₹ 1,25,970 in avoidable tariff expenditure</b> and 12.15 tons of avoidable CO2 emissions. Automated diagnostics classified "
        "64% of wastage into off-hours HVAC runaways occurring between 23:00 and 05:00 in empty buildings.",
        body_style
    ))
    story.append(Spacer(1, 10))

    # -------------------------------------------------------------
    # 7. EXPLAINABLE AI (SHAP)
    # -------------------------------------------------------------
    story.append(Paragraph("7. Explainable AI (XAI) with SHAP", h1_style))
    story.append(Paragraph(
        "Tree SHAP (SHapley Additive exPlanations) was integrated to provide mathematical interpretability satisfying game-theoretic efficiency. "
        "Global importance ranked <b>power_lag_24h (12.96 kWh)</b>, <b>area_sqm (7.81 kWh)</b>, and <b>occ_x_temp (7.23 kWh)</b> as the top three drivers. "
        "Local instance waterfall decomposition allows facility managers to inspect the exact base value and additive feature contributions for any individual hour.",
        body_style
    ))
    story.append(Spacer(1, 10))

    # -------------------------------------------------------------
    # 8. DEPLOYMENT & REPOSITORY
    # -------------------------------------------------------------
    story.append(Paragraph("8. Deployment & Delivery", h1_style))
    story.append(Paragraph(
        "• <b>Live Cloud Web Application:</b> Publicly deployed at <font color='#2563EB'><u>https://campus-energy-intelligence.streamlit.app</u></font><br/>"
        "• <b>GitHub Source Repository:</b> <font color='#2563EB'><u>https://github.com/Amit0730/campus-energy-intelligence-and-anomaly-detection</u></font><br/>"
        "• <b>PowerPoint Presentation:</b> 40-slide master deck saved as <font color='#0D9488'><u>Report/Campus_Energy_Intelligence_Project15_Presentation.pptx</u></font><br/>"
        "• <b>Viva Defence Guide:</b> Comprehensive 35-mark rubric Q&A guide in <font color='#0D9488'><u>Viva/VIVA_PREPARATION_GUIDE.md</u></font>",
        body_style
    ))
    story.append(Spacer(1, 10))

    # -------------------------------------------------------------
    # 9. TEAM RESPONSIBILITIES
    # -------------------------------------------------------------
    story.append(Paragraph("9. Team Contribution Breakdown", h1_style))
    story.append(Paragraph("• <b>Student 1:</b> Problem formulation, synthetic data generator engine, exploratory data analysis, and 43-feature engineering pipeline.", bullet_style))
    story.append(Paragraph("• <b>Student 2:</b> Supervised model zoo development (6 algorithms), TimeSeriesSplit CV, hyperparameter tuning, and error residual diagnostics.", bullet_style))
    story.append(Paragraph("• <b>Student 3:</b> Hybrid Isolation Forest anomaly engine, SHAP XAI visualizers, Streamlit web app deployment, and GitHub documentation.", bullet_style))

    doc.build(story)
    print(f"[OK] Successfully built PDF Project Report at: {output_path}")

if __name__ == "__main__":
    generate_pdf()
