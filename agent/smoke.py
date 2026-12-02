import os
import shutil
import sys
import tempfile
import time
from pathlib import Path
import httpx

URL = os.environ.get("SIFT_URL", "http://127.0.0.1:8765")
TOKEN = os.environ.get("SIFT_TOKEN")

if not TOKEN:
    sift_home = Path(os.environ.get("SIFT_HOME", Path.home() / ".sift"))
    token_file = sift_home / "token"
    if token_file.exists():
        TOKEN = token_file.read_text(encoding="utf-8").strip()

if not TOKEN:
    print("Error: SIFT_TOKEN not set and ~/.sift/token not found.")
    sys.exit(1)

H = {"X-Sift-Token": TOKEN}


def _is_sift_agent(url: str) -> bool:
    try:
        r = httpx.get(f"{url}/health", timeout=2.0)
        return r.status_code == 200 and r.json().get("service") == "sift-agent"
    except Exception:
        return False


# Probe URL with fallback to 8766 if 8765 is unreachable or bound by another service
if not _is_sift_agent(URL):
    if "8765" in URL and _is_sift_agent("http://127.0.0.1:8766"):
        URL = "http://127.0.0.1:8766"
    else:
        res = httpx.get(f"{URL}/health", timeout=2.0)
        assert res.status_code == 200 and res.json().get("service") == "sift-agent", (
            f"Unexpected service at {URL}: {res.text}"
        )

d = tempfile.mkdtemp()
try:
    with open(os.path.join(d, "n.txt"), "w", encoding="utf-8") as f:
        f.write("smoketest keyword")

    httpx.post(f"{URL}/folders", json={"path": d}, headers=H)
    assert httpx.post(f"{URL}/scan", headers=H).status_code in (202, 409)
    for _ in range(100):
        if not httpx.get(f"{URL}/scan/status", headers=H).json()["running"]:
            break
        time.sleep(0.1)
    else:
        raise AssertionError("scan did not finish within 10 seconds")

    hits = httpx.get(f"{URL}/search", params={"q": "smoketest"}, headers=H).json()
    assert hits, "search returned nothing"
    print("smoke OK")
finally:
    try:
        httpx.request("DELETE", f"{URL}/folders", json={"path": d}, headers=H, timeout=5.0)
    except Exception:
        pass
    shutil.rmtree(d, ignore_errors=True)
