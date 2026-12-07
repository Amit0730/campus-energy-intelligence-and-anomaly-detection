"""Launch the same application as the GitHub and Streamlit entry point."""
from pathlib import Path
import os
import runpy
import shutil
import subprocess
import sys
import tempfile

REPO_URL = "https://github.com/Amit0730/campus-energy-intelligence-and-anomaly-detection.git"
WEBAPP_BRANCH = "legacy-webapp"


def _resolve_webapp_dir() -> Path:
    """Return the local GitHub_WebApp path, cloning legacy-webapp if uninitialized."""
    local_dir = Path(__file__).resolve().parent / "GitHub_WebApp"
    if (local_dir / "app.py").exists():
        return local_dir

    cache_dir = Path(tempfile.gettempdir()) / "campus_energy_webapp"
    if (cache_dir / "app.py").exists():
        return cache_dir

    staging_dir = Path(tempfile.gettempdir()) / f"campus_energy_webapp_{os.getpid()}"
    if staging_dir.exists():
        shutil.rmtree(staging_dir, ignore_errors=True)
    subprocess.run(
        ["git", "clone", "--depth", "1", "--branch", WEBAPP_BRANCH, REPO_URL, str(staging_dir)],
        check=True,
    )
    if not (cache_dir / "app.py").exists():
        if cache_dir.exists():
            shutil.rmtree(cache_dir, ignore_errors=True)
        try:
            staging_dir.rename(cache_dir)
        except OSError:
            if not (cache_dir / "app.py").exists():
                raise
    if staging_dir.exists():
        shutil.rmtree(staging_dir, ignore_errors=True)
    return cache_dir


project = _resolve_webapp_dir()
os.chdir(str(project))
if str(project) not in sys.path:
    sys.path.insert(0, str(project))
runpy.run_path(str(project / "app.py"), run_name="__main__")
