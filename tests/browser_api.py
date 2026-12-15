"""Run the real local API with a disposable account store for Playwright."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory

import uvicorn


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    with TemporaryDirectory(prefix="qureva-browser-") as folder:
        os.environ["QUREVA_AUTH_DB"] = str(Path(folder) / "auth.sqlite3")
        uvicorn.run("pcos.api:app", app_dir=str(root), host="127.0.0.1", port=8766, proxy_headers=False)
