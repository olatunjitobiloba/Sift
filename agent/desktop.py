"""Native desktop window launcher for Sift using pywebview."""

import functools
import json
import os
import socket
import sys
import threading
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import httpx

AGENT_DIR = Path(__file__).resolve().parent
WEB_DIST = AGENT_DIR.parent / "web" / "dist"


def _is_sift_agent(port: int) -> bool:
    try:
        r = httpx.get(f"http://127.0.0.1:{port}/health", timeout=0.5)
        return r.status_code == 200 and r.json().get("service") == "sift-agent"
    except Exception:
        return False


def _port_open(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.3)
        return s.connect_ex(("127.0.0.1", port)) == 0


def pick_agent_port() -> tuple[int, bool]:
    """Return (port, already_running) choosing 8765 first, then 8766."""
    for port in (8765, 8766):
        if _is_sift_agent(port):
            return port, True
        if not _port_open(port):
            return port, False
    raise RuntimeError("Both ports 8765 and 8766 are occupied by another service.")


class _QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, format, *args):  # noqa: A002
        pass


def start_static_server(dist_dir: Path, port: int = 5173):
    """Serve built web/dist files on 127.0.0.1:5173 for CORS compatibility."""
    if _port_open(port):
        return None
    handler = functools.partial(_QuietHandler, directory=str(dist_dir))
    server = ThreadingHTTPServer(("127.0.0.1", port), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def start_agent_server(port: int):
    """Start FastAPI agent on 127.0.0.1:port in a background thread."""
    import uvicorn

    if str(AGENT_DIR) not in sys.path:
        sys.path.insert(0, str(AGENT_DIR))
    config = uvicorn.Config("app:app", host="127.0.0.1", port=port, log_level="warning")
    server = uvicorn.Server(config)
    threading.Thread(target=server.run, daemon=True).start()
    for _ in range(60):
        if _is_sift_agent(port):
            return server
        time.sleep(0.1)
    raise RuntimeError(f"Sift agent failed to start on 127.0.0.1:{port}")


def main():
    if not (WEB_DIST / "index.html").is_file():
        raise FileNotFoundError(
            f"Missing built frontend at {WEB_DIST}. Run 'npm run build' in web/ first."
        )

    import webview

    ui_server = start_static_server(WEB_DIST, port=5173)
    agent_port, already_running = pick_agent_port()
    agent_server = None if already_running else start_agent_server(agent_port)

    sift_home = Path(os.environ.get("SIFT_HOME", Path.home() / ".sift"))
    token_file = sift_home / "token"
    token = token_file.read_text(encoding="utf-8").strip() if token_file.exists() else ""

    class DesktopApi:
        def pick_folder(self) -> str:
            res = window.create_file_dialog(webview.FileDialog.FOLDER)
            return res[0] if res else ""

    window = webview.create_window(
        "Sift",
        "http://127.0.0.1:5173",
        width=1240,
        height=820,
        min_size=(960, 640),
        js_api=DesktopApi(),
    )

    def inject_credentials():
        if not token:
            return
        window.evaluate_js(
            f"if (localStorage.getItem('sift_token') !== {json.dumps(token)} || "
            f"localStorage.getItem('sift_port') !== {json.dumps(str(agent_port))}) {{"
            f"localStorage.setItem('sift_token', {json.dumps(token)});"
            f"localStorage.setItem('sift_port', {json.dumps(str(agent_port))});"
            f"location.reload(); }}"
        )

    window.events.loaded += inject_credentials
    try:
        webview.start()
    finally:
        if agent_server is not None:
            agent_server.should_exit = True
        if ui_server is not None:
            ui_server.shutdown()


if __name__ == "__main__":
    main()
