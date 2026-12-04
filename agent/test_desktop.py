from http.server import HTTPServer
import json
import threading
import httpx
import desktop


def test_start_static_server_serves_index(tmp_path):
    (tmp_path / "index.html").write_text("<h1>Sift Desktop</h1>", encoding="utf-8")
    server, port = desktop.start_static_server(tmp_path, ports=(55173,))
    assert server is not None and port == 55173
    try:
        res = httpx.get(f"http://127.0.0.1:{port}/index.html", timeout=2.0)
        assert res.status_code == 200
        assert "Sift Desktop" in res.text
    finally:
        server.shutdown()


def test_start_static_server_skips_occupied_port(tmp_path, monkeypatch):
    (tmp_path / "index.html").write_text("<h1>Sift Desktop</h1>", encoding="utf-8")
    monkeypatch.setattr(desktop, "_port_open", lambda p: p == 55173)
    server, port = desktop.start_static_server(tmp_path, ports=(55173, 55174))
    assert server is not None and port == 55174
    server.shutdown()


def test_start_static_server_raises_when_all_ports_busy(tmp_path, monkeypatch):
    import pytest

    monkeypatch.setattr(desktop, "_port_open", lambda p: True)
    with pytest.raises(RuntimeError):
        desktop.start_static_server(tmp_path, ports=(55173, 55174))


def test_pick_agent_port_raises_when_all_busy(monkeypatch):
    import pytest

    monkeypatch.setattr(desktop, "_is_sift_agent", lambda p: False)
    monkeypatch.setattr(desktop, "_port_open", lambda p: True)
    with pytest.raises(RuntimeError):
        desktop.pick_agent_port()


def test_main_raises_when_web_dist_missing(tmp_path, monkeypatch):
    import pytest

    monkeypatch.setattr(desktop, "WEB_DIST", tmp_path / "missing_dist")
    with pytest.raises(FileNotFoundError):
        desktop.main()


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
