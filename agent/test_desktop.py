from http.server import HTTPServer
import json
import threading
import httpx
import desktop


def test_start_static_server_serves_index(tmp_path):
    (tmp_path / "index.html").write_text("<h1>Sift Desktop</h1>", encoding="utf-8")
    # Bind port 0 via ephemeral test? Use an unused high port to avoid conflicting with 5173
    server = desktop.start_static_server(tmp_path, port=55173)
    assert server is not None
    try:
        res = httpx.get("http://127.0.0.1:55173/index.html", timeout=2.0)
        assert res.status_code == 200
        assert "Sift Desktop" in res.text
    finally:
        server.shutdown()


def test_is_sift_agent_rejects_other_service():
    class DummyHandler(desktop._QuietHandler):
        def do_GET(self):
            body = json.dumps({"ok": True}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    srv = HTTPServer(("127.0.0.1", 0), DummyHandler)
    busy_port = srv.server_port
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        assert desktop._is_sift_agent(busy_port) is False
    finally:
        srv.shutdown()


def test_pick_agent_port_selects_fallback_when_8765_busy(monkeypatch):
    monkeypatch.setattr(desktop, "_is_sift_agent", lambda p: False)
    monkeypatch.setattr(desktop, "_port_open", lambda p: p == 8765)
    assert desktop.pick_agent_port() == (8766, False)
