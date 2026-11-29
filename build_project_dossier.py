"""
Master Build Script for Campus Energy AI Agent A-to-Z Project Dossier
Executes publication-grade PDF generation using ReportLab and Matplotlib.
Saves 'Campus_Energy_AI_Agent_A_to_Z_Dossier.pdf' in the project root and webapp folders.
"""

import os
import sys

# Ensure root agent package takes precedence over stale GitHub_WebApp/agent/__pycache__
root_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(root_dir, "GitHub_WebApp"))
sys.path.insert(0, root_dir)

from agent.dossier_generator import build_a_to_z_dossier_pdf

if __name__ == "__main__":
    print("[*] Compiling publication-grade A-to-Z Academic Project Dossier PDF...")
    root_dir = os.path.dirname(os.path.abspath(__file__))
    output_files = [
        os.path.join(root_dir, "Campus_Energy_AI_Agent_A_to_Z_Dossier.pdf"),
        os.path.join(root_dir, "GitHub_WebApp", "Campus_Energy_AI_Agent_A_to_Z_Dossier.pdf"),
        os.path.join(root_dir, "Campus_Energy_AI_Agent_Project_Dossier.pdf"),
        os.path.join(root_dir, "GitHub_WebApp", "Campus_Energy_AI_Agent_Project_Dossier.pdf")
    ]
    created = build_a_to_z_dossier_pdf(output_files)
    print("\n[SUCCESS] Dossier compilation complete. Generated artifacts:")
    for c in created:
        print(f"  -> {c} ({os.path.getsize(c):,} bytes)")
