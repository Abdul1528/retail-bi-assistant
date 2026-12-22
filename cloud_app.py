"""Community Cloud entry point. Run this in its own Streamlit process."""
import os
from pathlib import Path
import runpy

os.environ["RETAIL_SNAPSHOT"] = "1"
runpy.run_path(str(Path(__file__).with_name("streamlit_app.py")), run_name="__main__")
