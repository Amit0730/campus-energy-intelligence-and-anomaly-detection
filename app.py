"""Launch the same application as the GitHub and Streamlit entry point."""
from pathlib import Path
import os
import runpy
import sys

project = Path(__file__).resolve().parent / "GitHub_WebApp"
os.chdir(str(project))
sys.path.insert(0, str(project))
runpy.run_path(str(project / "app.py"), run_name="__main__")
