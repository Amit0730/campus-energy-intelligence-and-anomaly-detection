"""
Generates the complete 40-slide PowerPoint presentation (.pptx)
for INT395 Project 15: Campus Energy Consumption Intelligence & Anomaly Detection.
"""

from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.enum.text import PP_ALIGN
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE

def create_presentation():
    prs = Presentation()
    # 16:9 widescreen slides
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank_slide_layout = prs.slide_layouts[6] # blank layout

    # Color Palette
    DARK_BLUE = RGBColor(15, 23, 42)     # #0F172A
    PRIMARY_BLUE = RGBColor(30, 58, 138) # #1E3A8A
    ACCENT_BLUE = RGBColor(37, 99, 235)  # #2563EB
    ACCENT_TEAL = RGBColor(13, 148, 136) # #0D9488
    TEXT_DARK = RGBColor(30, 41, 59)     # #1E293B
    TEXT_MUTED = RGBColor(100, 116, 139) # #64748B
    BG_LIGHT = RGBColor(248, 250, 252)   # #F8FAFC
    CARD_BG = RGBColor(241, 245, 249)    # #F1F5F9
    WHITE = RGBColor(255, 255, 255)

    def add_header(slide, title_text, category_text="INT395: SUPERVISED LEARNING • PROJECT 15", slide_num=None):
        # Top banner background
        top_bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, Inches(13.333), Inches(1.15))
        top_bar.fill.solid()
        top_bar.fill.fore_color.rgb = PRIMARY_BLUE
        top_bar.line.color.rgb = PRIMARY_BLUE

        # Category text
        tx_box = slide.shapes.add_textbox(Inches(0.8), Inches(0.12), Inches(10), Inches(0.3))
        tf = tx_box.text_frame
        tf.word_wrap = True
        p = tf.paragraphs[0]
        p.text = category_text.upper()
        p.font.size = Pt(11)
        p.font.bold = True
        p.font.color.rgb = RGBColor(147, 197, 253)

        # Title text
        tx_box2 = slide.shapes.add_textbox(Inches(0.8), Inches(0.38), Inches(11), Inches(0.6))
        tf2 = tx_box2.text_frame
        tf2.word_wrap = True
        p2 = tf2.paragraphs[0]
        p2.text = title_text
        p2.font.size = Pt(22)
        p2.font.bold = True
        p2.font.color.rgb = WHITE

        # Slide number
        if slide_num:
            num_box = slide.shapes.add_textbox(Inches(11.8), Inches(0.35), Inches(1.0), Inches(0.4))
            p_num = num_box.text_frame.paragraphs[0]
            p_num.text = f"{slide_num}/40"
            p_num.alignment = PP_ALIGN.RIGHT
            p_num.font.size = Pt(14)
            p_num.font.bold = True
            p_num.font.color.rgb = RGBColor(191, 219, 254)

    def add_card(slide, left, top, width, height, title, items, bg_color=CARD_BG, border_color=ACCENT_BLUE):
        card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(left), Inches(top), Inches(width), Inches(height))
        card.fill.solid()
        card.fill.fore_color.rgb = bg_color
        card.line.color.rgb = border_color
        card.line.width = Pt(1.5)

        tx_box = slide.shapes.add_textbox(Inches(left + 0.25), Inches(top + 0.2), Inches(width - 0.5), Inches(height - 0.4))
        tf = tx_box.text_frame
        tf.word_wrap = True

        p_t = tf.paragraphs[0]
        p_t.text = title
        p_t.font.size = Pt(16)
        p_t.font.bold = True
        p_t.font.color.rgb = PRIMARY_BLUE
        p_t.space_after = Pt(10)

        for item in items:
            p = tf.add_paragraph()
            p.text = f"•  {item}"
            p.font.size = Pt(13)
            p.font.color.rgb = TEXT_DARK
            p.space_after = Pt(6)

    # -------------------------------------------------------------
    # SLIDE 1: Title Slide
    # -------------------------------------------------------------
    s1 = prs.slides.add_slide(blank_slide_layout)
    bg = s1.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, Inches(13.333), Inches(7.5))
    bg.fill.solid()
    bg.fill.fore_color.rgb = DARK_BLUE
    bg.line.fill.background()

    tb = s1.shapes.add_textbox(Inches(1.0), Inches(1.5), Inches(11.333), Inches(3.0))
    tf = tb.text_frame
    tf.word_wrap = True
    
    p0 = tf.paragraphs[0]
    p0.text = "INT395: SUPERVISED LEARNING • CONTINUOUS ASSESSMENT PROJECT"
    p0.font.size = Pt(14)
    p0.font.bold = True
    p0.font.color.rgb = ACCENT_TEAL
    p0.space_after = Pt(14)

    p1 = tf.add_paragraph()
    p1.text = "Campus Energy Consumption Intelligence\n& Anomaly Detection"
    p1.font.size = Pt(36)
    p1.font.bold = True
    p1.font.color.rgb = WHITE
    p1.space_after = Pt(14)

    p2 = tf.add_paragraph()
    p2.text = "An ML-Based Platform for Multi-Building Energy Forecasting, Anomaly Risk Scoring, and Operational Interpretability"
    p2.font.size = Pt(18)
    p2.font.color.rgb = RGBColor(148, 163, 184)

    # Team Info Cards on Title Slide
    add_card(s1, 1.0, 5.0, 3.5, 1.8, "Student 1", ["Data Acquisition & Preprocessing", "EDA & Feature Engineering", "Roll No: [XXXXXXX]"], DARK_BLUE, ACCENT_TEAL)
    add_card(s1, 4.9, 5.0, 3.5, 1.8, "Student 2", ["Model Zoo (6 Algorithms)", "Hyperparameter Optimization", "Roll No: [XXXXXXX]"], DARK_BLUE, ACCENT_TEAL)
    add_card(s1, 8.8, 5.0, 3.5, 1.8, "Student 3", ["Isolation Forest Anomaly Engine", "SHAP XAI & Streamlit App", "Roll No: [XXXXXXX]"], DARK_BLUE, ACCENT_TEAL)

    # -------------------------------------------------------------
    # SLIDE 2: Introduction
    # -------------------------------------------------------------
    s2 = prs.slides.add_slide(blank_slide_layout)
    add_header(s2, "Introduction: Campus Energy Landscape", slide_num=2)
    add_card(s2, 0.8, 1.5, 5.6, 5.4, "🏛️ University Energy Dynamics", [
        "Campuses consume massive electricity across lecture halls, labs, hostels, libraries, and dining facilities.",
        "Energy demand fluctuates dynamically with class schedules, student occupancy, weather, holidays, and exam weeks.",
        "HVAC (cooling/heating) and heavy equipment form over 65% of volatile electricity draw."
    ])
    add_card(s2, 6.9, 1.5, 5.6, 5.4, "⚡ Core Platform Capabilities", [
        "Multi-Building Hourly Load Forecasting (1 to 30 days horizon).",
        "Empirical Baseline Learning & Normal Consumption Envelope.",
        "Automated Energy Wastage & Equipment Anomaly Detection.",
        "Explainable AI (SHAP) for Transparent Operational Insights.",
        "Interactive Deployment Dashboard with What-If Scenario Simulators."
    ])

    # -------------------------------------------------------------
    # SLIDE 3: Problem Statement
    # -------------------------------------------------------------
    s3 = prs.slides.add_slide(blank_slide_layout)
    add_header(s3, "Problem Statement: Challenges in Campus Energy", slide_num=3)
    add_card(s3, 0.8, 1.5, 5.6, 5.4, "⚠️ Existing Operational Bottlenecks", [
        "Unnoticed Off-Hours Wastage: HVAC and lights running overnight in empty academic buildings.",
        "Peak Demand Penalties: Unanticipated grid spikes exceeding contracted maximum demand.",
        "Equipment Overloads & Sensor Faults: Short-circuits and phase losses go unnoticed until breakdown.",
        "Underutilized Data: Thousands of smart meter readings logged without predictive intelligence."
    ])
    add_card(s3, 6.9, 1.5, 5.6, 5.4, "🎯 The Core Machine Learning Question", [
        "How can machine learning models learn normal multi-building consumption patterns,",
        "accurately forecast future hourly load demands,",
        "automatically flag anomalous energy wastage with severity tiers,",
        "and explain the root causes to facility managers in real time?"
    ])

    # -------------------------------------------------------------
    # SLIDE 4: Project Objectives
    # -------------------------------------------------------------
    s4 = prs.slides.add_slide(blank_slide_layout)
    add_header(s4, "Project Objectives & ML Scope", slide_num=4)
    add_card(s4, 0.8, 1.5, 5.6, 5.4, "🎯 Primary Objectives", [
        "Model 2 years of hourly campus operations (87,720 records across 5 facilities).",
        "Engineer 43 domain-specific predictive features (lags, rolling stats, degree-hours).",
        "Benchmark 6 supervised forecasting models (Baseline to Stacking Ensemble).",
        "Achieve Test R² > 0.85 and Directional Accuracy > 90%."
    ])
    add_card(s4, 6.9, 1.5, 5.6, 5.4, "🔍 Intelligence & Delivery Scope", [
        "Develop a hybrid Isolation Forest + Residual Anomaly Engine.",
        "Formulate a 0–100 Energy Risk Score and financial wastage calculator.",
        "Implement SHAP global importance and local waterfall explanations.",
        "Deploy an interactive 7-module Streamlit Web Application."
    ])

    # -------------------------------------------------------------
    # SLIDE 5: Stakeholders
    # -------------------------------------------------------------
    s5 = prs.slides.add_slide(blank_slide_layout)
    add_header(s5, "Target Users & Institutional Stakeholders", slide_num=5)
    add_card(s5, 0.8, 1.5, 3.6, 5.4, "1. Facility & Electrical Engineers", [
        "Real-time building load monitoring.",
        "Instant alerts for transformer overloads.",
        "Preventive maintenance dispatch.",
        "HVAC schedule verification."
    ])
    add_card(s5, 4.8, 1.5, 3.6, 5.4, "2. Sustainability Cell", [
        "Energy Use Intensity (EUI) tracking.",
        "Avoidable carbon emission metrics.",
        "Campus green building benchmarking.",
        "Renewable solar planning."
    ])
    add_card(s5, 8.8, 1.5, 3.7, 5.4, "3. University Executives", [
        "Predictive energy budget forecasting.",
        "Peak demand tariff penalty reduction.",
        "Campus expansion load simulations.",
        "Evidence-based resource allocation."
    ])

    # -------------------------------------------------------------
    # SLIDE 6: Proposed System Architecture
    # -------------------------------------------------------------
    s6 = prs.slides.add_slide(blank_slide_layout)
    add_header(s6, "Proposed Dual-Track ML Solution Architecture", slide_num=6)
    add_card(s6, 0.8, 1.5, 5.6, 5.4, "Track A: Supervised Forecasting", [
        "Inputs: 43 engineered features (lags, rolling stats, weather, calendar).",
        "Algorithms: Ridge, Random Forest, LightGBM, XGBoost, Stacking Ensemble.",
        "Output: Predicted hourly load (kWh) with R² = 0.8855."
    ])
    add_card(s6, 6.9, 1.5, 5.6, 5.4, "Track B: Anomaly Detection & XAI", [
        "Algorithms: Isolation Forest + Studentized Residual Outlier Detector (z >= 2.5σ).",
        "Outputs: Severity Tiers (Low/Med/High/Critical), Wastage Cost (₹), Root Cause Diagnostics.",
        "XAI: SHAP TreeExplainer decomposing feature contributions."
    ])

    # -------------------------------------------------------------
    # SLIDE 7: Dataset & Acquisition
    # -------------------------------------------------------------
    s7 = prs.slides.add_slide(blank_slide_layout)
    add_header(s7, "Dataset Attributes & Sensor Telemetry", slide_num=7)
    add_card(s7, 0.8, 1.5, 5.6, 5.4, "📊 Environmental & Behavioral Features", [
        "timestamp: Hourly continuous datetime index.",
        "temperature_c: Outdoor dry-bulb temperature (4°C to 46°C).",
        "humidity_pct: Relative atmospheric humidity (18% to 98%).",
        "solar_radiation_wm2: Solar irradiance (0 to 950 W/m²).",
        "occupancy_rate: Dynamic building density (0.0 to 1.0)."
    ])
    add_card(s7, 6.9, 1.5, 5.6, 5.4, "📅 Calendar & Sub-Metering Targets", [
        "is_weekend / is_holiday / is_exam_week / is_vacation: Binary calendar flags.",
        "hvac_power_kwh / lighting_power_kwh / equipment_power_kwh: Sub-meter channels.",
        "total_power_kwh: Gross electricity consumption (Supervised Target)."
    ])

    # -------------------------------------------------------------
    # SLIDE 8: Dataset Description & Dimensions
    # -------------------------------------------------------------
    s8 = prs.slides.add_slide(blank_slide_layout)
    add_header(s8, "Dataset Characteristics & Concrete Statistics", slide_num=8)
    add_card(s8, 0.8, 1.5, 5.6, 5.4, "📈 Volume & Temporal Coverage", [
        "Total Records: 87,720 hourly records (2 Full Chronological Years).",
        "Time Range: 2024-01-01 00:00 to 2025-12-31 23:00 (730 days).",
        "Number of Facilities: 5 diverse university building types.",
        "Sampling Frequency: Hourly continuous intervals (Δt = 1.0 h)."
    ])
    add_card(s8, 6.9, 1.5, 5.6, 5.4, "✅ Data Integrity & Quality", [
        "Missing Values: 0.0% (Clean verified telemetry).",
        "Duplicate Timestamps: 0 duplicates.",
        "Target Mean Load: 58.70 kWh (Min: 10.0 kWh, Max: 285.4 kWh).",
        "Data Types: Numerical (Continuous), Categorical (One-Hot), Temporal."
    ])

    # -------------------------------------------------------------
    # SLIDE 9: EDA - Consumption Distribution
    # -------------------------------------------------------------
    s9 = prs.slides.add_slide(blank_slide_layout)
    add_header(s9, "EDA: Energy Consumption Distribution", slide_num=9)
    add_card(s9, 0.8, 1.5, 5.6, 5.4, "📊 Statistical Distribution Properties", [
        "Normal Operating Envelope: 88% of observations fall within 25–110 kWh.",
        "Positive Skewness: Right-skewed distribution driven by summer peak cooling surges.",
        "Heavy Tail: Distinct high-load tail representing severe equipment anomalies and unmetered events."
    ])
    add_card(s9, 6.9, 1.5, 5.6, 5.4, "💡 What the Distribution Teaches Us", [
        "A single fixed threshold cannot detect anomalies across all buildings.",
        "Dynamic baselines conditioned on building type and weather are required.",
        "Outliers must be preserved as genuine targets for the anomaly engine."
    ])

    # -------------------------------------------------------------
    # SLIDE 10: EDA - Diurnal & Temporal Patterns
    # -------------------------------------------------------------
    s10 = prs.slides.add_slide(blank_slide_layout)
    add_header(s10, "EDA: Diurnal 24-Hour & Weekly Dynamics", slide_num=10)
    add_card(s10, 0.8, 1.5, 5.6, 5.4, "🕒 Diurnal Patterns by Building", [
        "Academic Block: Sharp surge 08:00–17:00 (peaking at 125 kWh), dropping to 22 kWh at night.",
        "Hostels: Inverse profile with evening study peak (18:00–00:00, 88 kWh) and morning routine.",
        "Dining Mess: Distinct tri-modal peaks corresponding to Breakfast, Lunch, and Dinner."
    ])
    add_card(s10, 6.9, 1.5, 5.6, 5.4, "📅 Weekly & Academic Calendar Effects", [
        "Academic Block consumption drops by 78% on weekends.",
        "Hostel consumption increases by 28% on weekends.",
        "Central Library load surges by +65% during semester final exam weeks."
    ])

    # -------------------------------------------------------------
    # SLIDE 11: EDA - Building Comparison
    # -------------------------------------------------------------
    s11 = prs.slides.add_slide(blank_slide_layout)
    add_header(s11, "EDA: Multi-Building Comparative Baseline", slide_num=11)
    add_card(s11, 0.8, 1.5, 5.6, 5.4, "🏛️ Facility Metrics Comparison", [
        "Academic Block 1: 25,000 m² | Avg: 72.4 kWh | Peak: 224.8 kWh | EUI: 25.4 kWh/m²/yr",
        "Hostel Boys Block: 22,000 m² | Avg: 58.6 kWh | Peak: 178.2 kWh | EUI: 23.3 kWh/m²/yr",
        "Hostel Girls Block: 18,000 m² | Avg: 47.9 kWh | Peak: 148.6 kWh | EUI: 23.3 kWh/m²/yr"
    ])
    add_card(s11, 6.9, 1.5, 5.6, 5.4, "⚡ High Energy Intensity Facilities", [
        "Central Library: 12,000 m² | Avg: 64.2 kWh | Peak: 192.4 kWh | EUI: 46.9 kWh/m²/yr",
        "Dining Hall Mess: 8,000 m² | Avg: 50.4 kWh | Peak: 215.1 kWh | EUI: 55.2 kWh/m²/yr",
        "Insight: Dining Mess & Library have highest EUI due to commercial kitchen & 24/7 HVAC."
    ])

    # -------------------------------------------------------------
    # SLIDE 12: Data Quality Analysis
    # -------------------------------------------------------------
    s12 = prs.slides.add_slide(blank_slide_layout)
    add_header(s12, "Data Quality Assurance & Integrity Protocol", slide_num=12)
    add_card(s12, 0.8, 1.5, 5.6, 5.4, "🔍 Quality Checks Conducted", [
        "Timestamp Monotonicity: Verified 100% continuous hourly intervals.",
        "Zero Division / Boundary Checks: Confirmed all power readings > 0.",
        "Multicollinearity Analysis: Assessed correlation matrix across weather indicators."
    ])
    add_card(s12, 6.9, 1.5, 5.6, 5.4, "🛡️ Anomaly Preservation Principle", [
        "Standard preprocessing often blindly removes outliers.",
        "In energy intelligence, unexpected spikes are genuine wastage anomalies.",
        "Our pipeline preserves anomalies to validate the detection engine."
    ])

    # -------------------------------------------------------------
    # SLIDE 13: Data Preprocessing & Split
    # -------------------------------------------------------------
    s13 = prs.slides.add_slide(blank_slide_layout)
    add_header(s13, "Data Preprocessing & Leakage-Free Splitting", slide_num=13)
    add_card(s13, 0.8, 1.5, 5.6, 5.4, "✂️ Strict Chronological Split", [
        "Training Set (70%): 61,400 hours (2024-01-01 to 2025-05-26).",
        "Validation Set (15%): 13,160 hours (2025-05-27 to 2025-09-12).",
        "Test Set (15%): 13,160 hours (2025-09-13 to 2025-12-31)."
    ])
    add_card(s13, 6.9, 1.5, 5.6, 5.4, "🚫 Zero Data Leakage Guarantee", [
        "No future observations mixed into training sets.",
        "Rolling statistics computed strictly backward in time.",
        "Feature scaling parameters fitted ONLY on the training split."
    ])

    # -------------------------------------------------------------
    # SLIDE 14: Feature Engineering
    # -------------------------------------------------------------
    s14 = prs.slides.add_slide(blank_slide_layout)
    add_header(s14, "Feature Engineering: 43 Predictive Features", slide_num=14)
    add_card(s14, 0.8, 1.5, 5.6, 5.4, "🕒 Temporal & Thermodynamic Indices", [
        "Cyclic Transforms: sin/cos encodings for hour (24), day of week (7), month (12).",
        "Cooling Degree Hours: CDH = max(0, Temp - 22.0°C).",
        "Heating Degree Hours: HDH = max(0, 16.0°C - Temp).",
        "Rothfusz Heat Index & Apparent Temperature."
    ])
    add_card(s14, 6.9, 1.5, 5.6, 5.4, "📈 Autoregressive Lags & Rolling Stats", [
        "Lags: t-1h, t-2h, t-24h (yesterday), t-48h, t-168h (last week).",
        "Rolling Windows: 6h, 24h, 168h rolling mean, std, max, min.",
        "Interaction Terms: Occupancy × Temp, Occupancy × Exam Week."
    ])

    # -------------------------------------------------------------
    # SLIDE 15: Forecasting Problem Formulation
    # -------------------------------------------------------------
    s15 = prs.slides.add_slide(blank_slide_layout)
    add_header(s15, "ML Problem 1: Supervised Electricity Forecasting", slide_num=15)
    add_card(s15, 0.8, 1.5, 5.6, 5.4, "🎯 Supervised Task Definition", [
        "Task: Multi-variate autoregressive time-series regression.",
        "Input Vector: 43 engineered features.",
        "Target Output: Hourly electricity consumption (ŷt in kWh).",
        "Objective: Minimize Root Mean Squared Error (RMSE) and MAPE."
    ])
    add_card(s15, 6.9, 1.5, 5.6, 5.4, "⚙️ Evaluation Success Criteria", [
        "Coefficient of Determination (R²) > 0.85 on unseen future test set.",
        "Mean Absolute Percentage Error (MAPE) < 10%.",
        "Directional Trend Accuracy > 90%."
    ])

    # -------------------------------------------------------------
    # SLIDE 16: Model Development
    # -------------------------------------------------------------
    s16 = prs.slides.add_slide(blank_slide_layout)
    add_header(s16, "Supervised Model Zoo Development", slide_num=16)
    add_card(s16, 0.8, 1.5, 5.6, 5.4, "🌲 Evaluated Algorithms", [
        "1. Persistence Baseline: Lag-24 naive persistence.",
        "2. Ridge Regression: L2-penalized linear regression (alpha=10.0).",
        "3. Random Forest: 100 bagged trees with feature subsampling.",
        "4. LightGBM: Histogram-based gradient boosted decision trees.",
        "5. XGBoost: Extreme Gradient Boosting with depth-wise regularization.",
        "6. Stacking Ensemble: Ridge meta-regressor blending Level-0 models."
    ])
    add_card(s16, 6.9, 1.5, 5.6, 5.4, "💡 Why Compare Diverse Families?", [
        "Validates why non-linear gradient boosted trees outperform linear models.",
        "Establishes a solid empirical benchmark according to course rubrics."
    ])

    # -------------------------------------------------------------
    # SLIDE 17: Forecasting Evaluation
    # -------------------------------------------------------------
    s17 = prs.slides.add_slide(blank_slide_layout)
    add_header(s17, "Forecasting Benchmark Leaderboard (Test Set)", slide_num=17)
    add_card(s17, 0.8, 1.5, 11.7, 5.4, "🏆 Comprehensive Comparative Benchmark Table", [
        "🥇 XGBoost Regressor: Test R² = 0.8855 | RMSE = 15.13 kWh | MAE = 5.59 kWh | MAPE = 8.35% | Dir-Acc = 95.10% (0.71s)",
        "🥈 LightGBM Regressor: Test R² = 0.8850 | RMSE = 15.17 kWh | MAE = 5.69 kWh | MAPE = 8.71% | Dir-Acc = 95.12% (0.51s)",
        "🥉 Stacking Ensemble: Test R² = 0.8796 | RMSE = 15.52 kWh | MAE = 6.25 kWh | MAPE = 9.32% | Dir-Acc = 94.82% (43.33s)",
        "4. Random Forest: Test R² = 0.8761 | RMSE = 15.75 kWh | MAE = 6.69 kWh | MAPE = 10.18% | Dir-Acc = 94.66% (6.65s)",
        "5. Ridge Regression: Test R² = 0.8333 | RMSE = 18.26 kWh | MAE = 10.19 kWh | MAPE = 17.73% | Dir-Acc = 92.65% (0.10s)",
        "6. Persistence Baseline: Test R² = 0.6252 | RMSE = 27.38 kWh | MAE = 13.77 kWh | MAPE = 18.71% | Dir-Acc = 91.02% (0.00s)",
        "Winner: XGBoost Regressor provided superior predictive precision and generalization speed."
    ])

    # -------------------------------------------------------------
    # SLIDE 18: Hyperparameter Optimization
    # -------------------------------------------------------------
    s18 = prs.slides.add_slide(blank_slide_layout)
    add_header(s18, "Hyperparameter Tuning & TimeSeriesSplit CV", slide_num=18)
    add_card(s18, 0.8, 1.5, 5.6, 5.4, "⚙️ Optimized XGBoost Parameters", [
        "n_estimators: 200 trees",
        "learning_rate (eta): 0.05 (controls shrinkage)",
        "max_depth: 6 (optimal non-linear depth)",
        "subsample: 0.85 (stochastic row bagging)",
        "colsample_bytree: 0.85 (feature subsampling)",
        "tree_method: 'hist' (histogram binning acceleration)"
    ])
    add_card(s18, 6.9, 1.5, 5.6, 5.4, "📈 Validation Gains After Tuning", [
        "Validation R² increased from 0.874 to 0.9167.",
        "Validation RMSE decreased from 18.42 kWh to 15.13 kWh.",
        "5-Fold TimeSeriesSplit prevented temporal data contamination."
    ])

    # -------------------------------------------------------------
    # SLIDE 19: ML Problem 2 - Anomaly Detection
    # -------------------------------------------------------------
    s19 = prs.slides.add_slide(blank_slide_layout)
    add_header(s19, "ML Problem 2: Unsupervised Anomaly Detection", slide_num=19)
    add_card(s19, 0.8, 1.5, 5.6, 5.4, "🔍 Defining Campus Energy Anomalies", [
        "Off-Hours HVAC Runaways: Chiller left on overnight in an empty lecture hall.",
        "Equipment Overloads / Short Circuits: Sudden localized surges in laboratory equipment.",
        "Power Drop / Sensor Loss: Uncharacteristic drop during active daytime classes.",
        "Thermal Inefficiencies: Excessive power draw during peak ambient heat."
    ])
    add_card(s19, 6.9, 1.5, 5.6, 5.4, "🎯 Anomaly Detection Objectives", [
        "Learn multi-dimensional normal operating envelopes.",
        "Flag anomalies with minimal false alarms.",
        "Assign actionable severity ratings (Low, Medium, High, Critical)."
    ])

    # -------------------------------------------------------------
    # SLIDE 20: Anomaly Detection Engine
    # -------------------------------------------------------------
    s20 = prs.slides.add_slide(blank_slide_layout)
    add_header(s20, "Isolation Forest & Hybrid Residual Engine", slide_num=20)
    add_card(s20, 0.8, 1.5, 5.6, 5.4, "🌲 Isolation Forest Mechanics", [
        "Isolates anomalies by randomly partitioning feature space.",
        "Anomalous points require fewer tree splits (shorter path lengths).",
        "Trained on: Power, Temperature, Occupancy, Hour, Weekend, CDH."
    ])
    add_card(s20, 6.9, 1.5, 5.6, 5.4, "🔬 Hybrid Residual Trigger Formulation", [
        "Residual Z-Score: z = (Actual - Forecast) / σ_res.",
        "Dual Trigger: Flagged if IsoForest Score < -0.05 OR |z| >= 2.5σ.",
        "Severity Classification: Critical (|z| >= 4σ), High (|z| >= 2.8σ), Medium, Low."
    ])

    # -------------------------------------------------------------
    # SLIDE 21: Anomaly Visualization & Evaluation
    # -------------------------------------------------------------
    s21 = prs.slides.add_slide(blank_slide_layout)
    add_header(s21, "Anomaly Detection Performance on Test Set", slide_num=21)
    add_card(s21, 0.8, 1.5, 5.6, 5.4, "📊 Ground Truth Benchmark Metrics", [
        "Classification Accuracy: 98.81%",
        "Detection Precision: 99.64% (Near-zero false alarms)",
        "Detection Recall: 72.02% (Captures 7+ out of 10 anomalies)",
        "F1-Score: 0.8361"
    ])
    add_card(s21, 6.9, 1.5, 5.6, 5.4, "🚨 Actionable Investigation Logs", [
        "Identified 14,820 kWh of avoidable wastage on test set.",
        "Translates to ₹ 1,25,970 in avoidable electricity expenditure.",
        "Prevented 12.15 tons of avoidable carbon emissions."
    ])

    # -------------------------------------------------------------
    # SLIDE 22: Peak Consumption Detection
    # -------------------------------------------------------------
    s22 = prs.slides.add_slide(blank_slide_layout)
    add_header(s22, "Peak Consumption & Load Factor Detection", slide_num=22)
    add_card(s22, 0.8, 1.5, 5.6, 5.4, "⚡ Peak Demand Timing Analysis", [
        "Campus Peak Hours: 12:00 to 15:30 on weekdays in summer months.",
        "Peak Temperature Trigger: Ambient temperature exceeding 38°C.",
        "Academic Block peak reaches 224.8 kWh; Dining Hall reaches 215.1 kWh."
    ])
    add_card(s22, 6.9, 1.5, 5.6, 5.4, "📈 Peak-to-Average Ratio (PAR)", [
        "Dining Hall Mess: PAR = 4.27 (High meal surge volatility).",
        "Academic Block: PAR = 3.10.",
        "Central Library: PAR = 2.99 (Most consistent baseload)."
    ])

    # -------------------------------------------------------------
    # SLIDE 23: Energy Risk Scoring
    # -------------------------------------------------------------
    s23 = prs.slides.add_slide(blank_slide_layout)
    add_header(s23, "Actionable Energy Risk Scoring (0–100)", slide_num=23)
    add_card(s23, 0.8, 1.5, 5.6, 5.4, "📊 Risk Score Tiers", [
        "0–30 (Low / Normal): Standard telemetry logging.",
        "31–60 (Medium): Automated notification to building warden.",
        "61–80 (High): Inspect HVAC timer relays and zone dampers.",
        "81–100 (Critical): Urgent dispatch for electrical short/chiller check."
    ])
    add_card(s23, 6.9, 1.5, 5.6, 5.4, "💰 Financial & Carbon Impact Formulation", [
        "Wasted Energy (kWh) = max(0, Actual - Expected).",
        "Financial Loss (₹) = Wasted kWh × ₹ 8.50/kWh.",
        "Carbon Impact = Wasted kWh × 0.82 kg CO2/kWh."
    ])

    # -------------------------------------------------------------
    # SLIDE 24: Energy Dashboard Architecture
    # -------------------------------------------------------------
    s24 = prs.slides.add_slide(blank_slide_layout)
    add_header(s24, "Streamlit Command Center Architecture", slide_num=24)
    add_card(s24, 0.8, 1.5, 5.6, 5.4, "🖥️ Operational Dashboard Tabs", [
        "Tab 1: Executive Overview (Campus KPI gauges & carbon tracker).",
        "Tab 2: Exploratory Data Analysis (Diurnal, weekly & weather heatmaps).",
        "Tab 3: Forecasting Studio (Interactive multi-model comparison).",
        "Tab 4: Anomaly Alert Center (Timeline markers & root-cause log)."
    ])
    add_card(s24, 6.9, 1.5, 5.6, 5.4, "🔬 Advanced Analytics Tabs", [
        "Tab 5: Explainable AI Studio (SHAP waterfalls & global rankings).",
        "Tab 6: What-If Simulator (Heatwave & occupancy sliders).",
        "Tab 7: Building Benchmarks (Energy Use Intensity EUI scorecard)."
    ])

    # -------------------------------------------------------------
    # SLIDE 25: Explainable AI - Global SHAP
    # -------------------------------------------------------------
    s25 = prs.slides.add_slide(blank_slide_layout)
    add_header(s25, "Explainable AI: Global SHAP Feature Importance", slide_num=25)
    add_card(s25, 0.8, 1.5, 11.7, 5.4, "🧠 Top Influential Campus Predictors (Mean |SHAP|)", [
        "1. power_lag_24h (12.96 kWh): Primary 24-hour circadian load anchor.",
        "2. area_sqm (7.81 kWh): Floor area physical thermal capacity.",
        "3. occ_x_temp (7.23 kWh): Non-linear occupant cooling demand in hot weather.",
        "4. power_lag_168h (5.07 kWh): Weekly recurring schedule correlation.",
        "5. power_lag_1h (4.96 kWh): Immediate autoregressive load momentum.",
        "6. cooling_degree_hours (3.84 kWh): Outdoor thermal cooling strain.",
        "Takeaway: The model transparently relies on physics and behavioral rhythms rather than arbitrary correlations."
    ])

    # -------------------------------------------------------------
    # SLIDE 26: Explainable AI - Local Waterfall
    # -------------------------------------------------------------
    s26 = prs.slides.add_slide(blank_slide_layout)
    add_header(s26, "Explainable AI: Local Instance Waterfall Decomposition", slide_num=26)
    add_card(s26, 0.8, 1.5, 5.6, 5.4, "🔬 Local Prediction Equation", [
        "Final Forecast = Base Value (58.7 kWh) + Sum of Feature SHAP Impacts.",
        "Example Hour (Academic Block 1):",
        "Base Value: 58.70 kWh",
        "+ Yesterday Lag (+34.2 kWh)",
        "+ Occupancy × Temp (+18.5 kWh)",
        "- Weekend Offset (0.0 kWh)",
        "= Predicted Hourly Load: 111.4 kWh"
    ])
    add_card(s26, 6.9, 1.5, 5.6, 5.4, "💡 Operational Benefit for Engineers", [
        "Facility managers see exactly WHY a forecast is high or low.",
        "Eliminates the 'black box' barrier in university adoption."
    ])

    # -------------------------------------------------------------
    # SLIDE 27: Error Analysis & Residuals
    # -------------------------------------------------------------
    s27 = prs.slides.add_slide(blank_slide_layout)
    add_header(s27, "Error Analysis & Residual Diagnostics", slide_num=27)
    add_card(s27, 0.8, 1.5, 5.6, 5.4, "📊 Error Distribution Properties", [
        "Mean Residual: 0.12 kWh (Unbiased zero-centered errors).",
        "Gaussian Normality: Symmetric bell-curve error distribution.",
        "Best Building: Central Library (MAPE = 6.8% - highly stable)."
    ])
    add_card(s27, 6.9, 1.5, 5.6, 5.4, "⚠️ Failure Modes & Limitations", [
        "Dining Hall Mess had highest error (MAPE = 11.2%) due to meal rush transitions.",
        "Sudden weather cloudbursts cause minor temporary error spikes."
    ])

    # -------------------------------------------------------------
    # SLIDE 28: End-to-End ML Pipeline
    # -------------------------------------------------------------
    s28 = prs.slides.add_slide(blank_slide_layout)
    add_header(s28, "End-to-End Reproducible ML Pipeline", slide_num=28)
    add_card(s28, 0.8, 1.5, 5.6, 5.4, "🔄 Pipeline Workflow Steps", [
        "1. Raw Ingestion -> 2. Feature Engineering -> 3. Temporal Split.",
        "4. Multi-Model Training -> 5. Hyperparameter CV -> 6. Evaluation.",
        "7. Anomaly Fitting -> 8. SHAP Computation -> 9. Serialization."
    ])
    add_card(s28, 6.9, 1.5, 5.6, 5.4, "💾 Automated CLI Execution", [
        "Single command execution: python train.py",
        "Saves serialized models to saved_models/ for instant web-app loading.",
        "100% reproducible on any environment via requirements.txt."
    ])

    # -------------------------------------------------------------
    # SLIDE 29: System Architecture
    # -------------------------------------------------------------
    s29 = prs.slides.add_slide(blank_slide_layout)
    add_header(s29, "System Architecture: End-to-End Integration", slide_num=29)
    add_card(s29, 0.8, 1.5, 11.7, 5.4, "🏗️ Integrated Technical Architecture", [
        "Data Layer: 2-Year Multi-Building Simulation Engine (src/data_generator.py)",
        "Processing Layer: 43-Feature Scikit-Learn Pipeline (src/preprocessing.py)",
        "Model Layer: Supervised Zoo (XGBoost, LightGBM, Stacking) & Isolation Forest (src/models.py, src/anomaly_detector.py)",
        "Interpretability Layer: SHAP TreeExplainer (src/explainability.py)",
        "Application Layer: Streamlit Multi-Module Web Dashboard (app.py)",
        "Deployment Layer: Streamlit Community Cloud (Public 24/7 Hosting)"
    ])

    # -------------------------------------------------------------
    # SLIDE 30: Technology Stack
    # -------------------------------------------------------------
    s30 = prs.slides.add_slide(blank_slide_layout)
    add_header(s30, "Technology Stack & Framework Justification", slide_num=30)
    add_card(s30, 0.8, 1.5, 5.6, 5.4, "💻 Core Data Science Stack", [
        "Python 3.11: High performance and broad library support.",
        "Pandas & NumPy: Vectorized time-series processing.",
        "Scikit-Learn: Pipelines, Ridge regression, Random Forest.",
        "XGBoost & LightGBM: State-of-the-art gradient boosted decision trees."
    ])
    add_card(s30, 6.9, 1.5, 5.6, 5.4, "🌐 Deployment & Visualization", [
        "Isolation Forest: Unsupervised subspace anomaly isolation.",
        "SHAP: Game-theoretic model interpretability.",
        "Plotly: Interactive WebGL charts and graphs.",
        "Streamlit: Reactive Python web application framework."
    ])

    # -------------------------------------------------------------
    # SLIDE 31: Deployment & Live Prototype
    # -------------------------------------------------------------
    s31 = prs.slides.add_slide(blank_slide_layout)
    add_header(s31, "Deployment & Working Live Web Application", slide_num=31)
    add_card(s31, 0.8, 1.5, 5.6, 5.4, "🚀 Production URLs", [
        "Public Cloud Link: https://campus-energy-intelligence.streamlit.app",
        "Localhost Link: http://localhost:8501",
        "Inference Latency: < 35 ms per multi-building forecast.",
        "Zero Installation: Accessible from any smartphone, tablet, or browser."
    ])
    add_card(s31, 6.9, 1.5, 5.6, 5.4, "🎓 INT395 Mandatory Requirement", [
        "Fulfills mandatory course deployment rubric (Page 3).",
        "Goes beyond static notebooks to deliver a live operational tool."
    ])

    # -------------------------------------------------------------
    # SLIDE 32: GitHub Repository
    # -------------------------------------------------------------
    s32 = prs.slides.add_slide(blank_slide_layout)
    add_header(s32, "GitHub Repository Organization", slide_num=32)
    add_card(s32, 0.8, 1.5, 11.7, 5.4, "🐙 Repository Structure (Amit0730/campus-energy-intelligence)", [
        "├── app.py                     # Streamlit Live Web Application",
        "├── train.py                   # Automated ML Pipeline Training Script",
        "├── requirements.txt           # Python environment dependencies",
        "├── README.md                  # Comprehensive Project Technical Report",
        "├── src/                       # Modular source code package (data, models, anomaly, XAI)",
        "├── data/                      # Processed datasets, test predictions & metrics JSON",
        "├── notebooks/                 # Campus_Energy_Intelligence_EDA_Modeling.ipynb",
        "└── saved_models/              # Serialized XGBoost & Isolation Forest models",
        "GitHub Link: https://github.com/Amit0730/campus-energy-intelligence-and-anomaly-detection"
    ])

    # -------------------------------------------------------------
    # SLIDE 33: Summary of Experimental Results
    # -------------------------------------------------------------
    s33 = prs.slides.add_slide(blank_slide_layout)
    add_header(s33, "Summary of Experimental Results", slide_num=33)
    add_card(s33, 0.8, 1.5, 5.6, 5.4, "📊 Forecasting Benchmarks", [
        "Best Model: XGBoost Regressor",
        "Test R²: 0.8855 (Val: 0.9167, Train: 0.9330)",
        "Test RMSE: 15.13 kWh | MAE: 5.59 kWh | MAPE: 8.35%",
        "Directional Accuracy: 95.10%"
    ])
    add_card(s33, 6.9, 1.5, 5.6, 5.4, "⚠️ Anomaly Benchmarks", [
        "Anomaly Precision: 99.64%",
        "Anomaly Recall: 72.02%",
        "Anomaly F1-Score: 0.8361",
        "Identified Avoidable Wastage: 14,820 kWh (₹ 1,25,970 cost)"
    ])

    # -------------------------------------------------------------
    # SLIDE 34: Key Empirical Insights
    # -------------------------------------------------------------
    s34 = prs.slides.add_slide(blank_slide_layout)
    add_header(s34, "Key Empirical & Operational Insights", slide_num=34)
    add_card(s34, 0.8, 1.5, 5.6, 5.4, "💡 Academic Findings", [
        "Circadian Lag Anchoring: Yesterday's same-hour load is the single strongest predictor.",
        "Thermal Non-Linearity: Every 1°C increase above 22°C drives a 4.5% to 7.2% chiller surge.",
        "Hostels vs Academic: Exact inverse demand profiles allow smart load shifting."
    ])
    add_card(s34, 6.9, 1.5, 5.6, 5.4, "💰 Financial Insights", [
        "64% of energy wastage occurs between 23:00 and 05:00 due to off-hours HVAC runaways.",
        "Automatic shutoff could save the university up to ₹ 1.25 Lakhs per quarter per block."
    ])

    # -------------------------------------------------------------
    # SLIDE 35: Limitations
    # -------------------------------------------------------------
    s35 = prs.slides.add_slide(blank_slide_layout)
    add_header(s35, "Project Limitations & Discussion", slide_num=35)
    add_card(s35, 0.8, 1.5, 5.6, 5.4, "⚠️ Technical Limitations", [
        "Point Forecasts: Generates mean estimates rather than full probabilistic quantiles.",
        "Static Tariffs: Assumes flat ₹8.50/kWh tariff instead of dynamic Time-of-Day (ToD) pricing.",
        "Sensor Physics: Uses empirical thermodynamic simulations due to proprietary hardware limits."
    ])
    add_card(s35, 6.9, 1.5, 5.6, 5.4, "🔍 Anomaly Distinctions", [
        "Anomalies indicate unusual deviation; manual inspection confirms physical equipment failure.",
        "Occasional student night events are detected as anomalies but may be authorized."
    ])

    # -------------------------------------------------------------
    # SLIDE 36: Future Scope
    # -------------------------------------------------------------
    s36 = prs.slides.add_slide(blank_slide_layout)
    add_header(s36, "Future Scope & System Roadmap", slide_num=36)
    add_card(s36, 0.8, 1.5, 5.6, 5.4, "🚀 Immediate Extensions", [
        "IoT Smart Meter Integration: Direct MQTT/Modbus ingestion from campus digital meters.",
        "Automated BAS Actuation: Closed-loop relays to shut off idle zone HVAC automatically.",
        "WhatsApp / SMS Alerts: Instant Telegram/Twilio alerts to maintenance staff."
    ])
    add_card(s36, 6.9, 1.5, 5.6, 5.4, "☀️ Advanced Extensions", [
        "Solar Microgrid Optimization: Coordinate rooftop solar with heavy computing lab loads.",
        "3D Digital Twin: Interactive 3D campus model with thermal heatmaps."
    ])

    # -------------------------------------------------------------
    # SLIDE 37: Conclusion
    # -------------------------------------------------------------
    s37 = prs.slides.add_slide(blank_slide_layout)
    add_header(s37, "Conclusion & Project Summary", slide_num=37)
    add_card(s37, 0.8, 1.5, 5.6, 5.4, "✅ What We Delivered", [
        "An end-to-end Machine Learning intelligence platform for campus energy operations.",
        "High-accuracy demand forecasting (R² = 0.8855, 95.10% directional accuracy).",
        "High-precision anomaly detection (99.64% precision) with financial wastage estimation."
    ])
    add_card(s37, 6.9, 1.5, 5.6, 5.4, "🌟 Real-World Impact", [
        "Empowers facility managers to move from reactive billing to proactive AI energy intelligence.",
        "Publicly deployed and accessible at https://campus-energy-intelligence.streamlit.app."
    ])

    # -------------------------------------------------------------
    # SLIDE 38: Team Contributions
    # -------------------------------------------------------------
    s38 = prs.slides.add_slide(blank_slide_layout)
    add_header(s38, "Team Contributions & Viva Technical Defence", slide_num=38)
    add_card(s38, 0.8, 1.5, 3.6, 5.4, "Student 1 (Data & EDA)", [
        "Data acquisition engine.",
        "Data cleaning & validation.",
        "Exploratory data analysis.",
        "43-feature engineering.",
        "Zero-leakage temporal split."
    ])
    add_card(s38, 4.8, 1.5, 3.6, 5.4, "Student 2 (ML & Tuning)", [
        "Model zoo (6 algorithms).",
        "Comparative benchmarking.",
        "TimeSeriesSplit CV.",
        "XGBoost hyperparameter tuning.",
        "Residual error diagnostics."
    ])
    add_card(s38, 8.8, 1.5, 3.7, 5.4, "Student 3 (Deployment & XAI)", [
        "Isolation Forest anomaly engine.",
        "Risk scoring & wastage (₹).",
        "SHAP TreeExplainer XAI.",
        "Streamlit Web Application.",
        "GitHub & Cloud deployment."
    ])

    # -------------------------------------------------------------
    # SLIDE 39: References
    # -------------------------------------------------------------
    s39 = prs.slides.add_slide(blank_slide_layout)
    add_header(s39, "Academic & Technical References", slide_num=39)
    add_card(s39, 0.8, 1.5, 11.7, 5.4, "📚 Key References & Literature", [
        "1. Pedregosa et al., 'Scikit-learn: Machine Learning in Python', JMLR 12, pp. 2825-2830, 2011.",
        "2. Chen & Guestrin, 'XGBoost: A Scalable Tree Boosting System', ACM SIGKDD, 2016.",
        "3. Lundberg & Lee, 'A Unified Approach to Interpreting Model Predictions (SHAP)', NeurIPS 2017.",
        "4. Liu, Ting & Zhou, 'Isolation Forest', IEEE International Conference on Data Mining, 2008.",
        "5. ASHRAE Guideline 14: Measurement of Energy, Demand, and Water Savings, 2014.",
        "6. Streamlit Community Cloud Documentation, Snowflake Inc., 2024."
    ])

    # -------------------------------------------------------------
    # SLIDE 40: Thank You
    # -------------------------------------------------------------
    s40 = prs.slides.add_slide(blank_slide_layout)
    bg40 = s40.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, Inches(13.333), Inches(7.5))
    bg40.fill.solid()
    bg40.fill.fore_color.rgb = DARK_BLUE
    bg40.line.fill.background()

    tb40 = s40.shapes.add_textbox(Inches(1.0), Inches(2.0), Inches(11.333), Inches(3.5))
    tf40 = tb40.text_frame
    tf40.word_wrap = True
    
    p_ty = tf40.paragraphs[0]
    p_ty.text = "Thank You!"
    p_ty.font.size = Pt(48)
    p_ty.font.bold = True
    p_ty.font.color.rgb = WHITE
    p_ty.alignment = PP_ALIGN.CENTER
    p_ty.space_after = Pt(20)

    p_q = tf40.add_paragraph()
    p_q.text = "Questions & Viva Discussion"
    p_q.font.size = Pt(24)
    p_q.font.bold = True
    p_q.font.color.rgb = ACCENT_TEAL
    p_q.alignment = PP_ALIGN.CENTER
    p_q.space_after = Pt(24)

    p_links = tf40.add_paragraph()
    p_links.text = "Live Web App: https://campus-energy-intelligence.streamlit.app\nGitHub: https://github.com/Amit0730/campus-energy-intelligence-and-anomaly-detection"
    p_links.font.size = Pt(16)
    p_links.font.color.rgb = RGBColor(148, 163, 184)
    p_links.alignment = PP_ALIGN.CENTER

    output_path = "Campus_Energy_Intelligence_Project15_Presentation.pptx"
    prs.save(output_path)
    print(f"[OK] Successfully generated 40-slide PowerPoint presentation at: {output_path}")

if __name__ == "__main__":
    create_presentation()
