"""A-to-Z Project Dossier PDF compiler (repaired legacy compatibility module)."""

import json
import os
from typing import List
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def build_a_to_z_dossier_pdf(output_files: List[str]) -> List[str]:
    """Compile a concise technical project dossier PDF from verified metrics_summary.json."""
    root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    metrics_path = os.path.join(root_dir, "GitHub_WebApp", "data", "metrics_summary.json")
    summary = {}
    if os.path.exists(metrics_path):
        with open(metrics_path, "r", encoding="utf8") as f:
            summary = json.load(f)

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("TitleC", parent=styles["Heading1"], textColor=colors.HexColor("#064E3B"), fontSize=18, spaceAfter=10)
    body_style = ParagraphStyle("BodyC", parent=styles["Normal"], fontSize=10, leading=14, spaceAfter=8)

    created: List[str] = []
    for target in output_files:
        os.makedirs(os.path.dirname(os.path.abspath(target)), exist_ok=True)
        doc = SimpleDocTemplate(target, pagesize=letter, leftMargin=54, rightMargin=54, topMargin=54, bottomMargin=54)
        story = [
            Paragraph("Campus Energy Consumption Intelligence & Anomaly Detection", title_style),
            Paragraph("Academic & Engineering Project Dossier (Rebuilt from verified workspace artifacts)", body_style),
            Spacer(1, 10),
        ]
        if summary:
            story.append(Paragraph(f"Best Model: {summary.get('best_model', 'XGBoost Regressor')} | Records: {summary.get('num_records_total', 0):,} | Buildings: {summary.get('num_buildings', 8)}", body_style))
            rows = [["Model", "Test R2", "Test RMSE (kWh)", "Test MAE (kWh)"]]
            for r in summary.get("model_comparison", []):
                rows.append([str(r.get("Model")), str(r.get("Test R2")), str(r.get("Test RMSE (kWh)")), str(r.get("Test MAE (kWh)"))])
            tbl = Table(rows, colWidths=[180, 90, 110, 110])
            tbl.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#064E3B")), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white), ("GRID", (0, 0), (-1, -1), 0.5, colors.grey)]))
            story.append(tbl)
        doc.build(story)
        created.append(target)
    return created
