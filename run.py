"""One-command startup script: builds frontend if missing, runs uvicorn with sample seeding."""

import os
from pathlib import Path
import shutil
import subprocess
import sys


def main() -> None:
    root = Path(__file__).resolve().parent
    frontend_dist = root / "frontend" / "dist" / "index.html"
    frontend_dir = root / "frontend"

    if not frontend_dist.exists() and (frontend_dir / "package.json").exists():
        npm_bin = shutil.which("npm")
        if npm_bin:
            print("[run.py] Building frontend production bundle...")
            if not (frontend_dir / "node_modules").exists():
                subprocess.run([npm_bin, "install"], cwd=frontend_dir, check=True)
            subprocess.run([npm_bin, "run", "build"], cwd=frontend_dir, check=True)
        else:
            print("[run.py] npm not found; starting backend API without built frontend bundle.")

    host = os.environ.get("HOST", "0.0.0.0")
    port = int(os.environ.get("PORT", "8000"))
    print(f"[run.py] Starting Yubi Voice Safety Server on http://127.0.0.1:{port} ...")
    import uvicorn

    uvicorn.run("src.main:app", host=host, port=port, log_level="info")


if __name__ == "__main__":
    main()
