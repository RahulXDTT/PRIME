# Entry point for Streamlit Cloud.
# Streamlit Cloud requires the main file to be at a known location.
# This thin wrapper just runs the actual dashboard from src/prime/dashboard/app.py.
import runpy
from pathlib import Path

_app = Path(__file__).parent / "src" / "prime" / "dashboard" / "app.py"
runpy.run_path(str(_app), run_name="__main__")
