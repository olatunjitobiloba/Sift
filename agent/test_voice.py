import os
import tempfile
from fastapi.testclient import TestClient
import app as sift_app

client = TestClient(sift_app.app)
H = {"X-Sift-Token": sift_app.TOKEN}


def _wait_scan():
    for _ in range(100):
        if not client.get("/scan/status", headers=H).json()["running"]:
            return


def test_voice_ask_requires_token():
    res = client.post("/voice/ask", json={"q": "deadlock", "history": []})
    assert res.status_code == 401


def test_voice_ask_grounded_citation_and_followup():
    d = tempfile.mkdtemp()
    with open(os.path.join(d, "os_deadlocks.txt"), "w", encoding="utf-8") as f:
        f.write(
            "Deadlocks occur when processes hold resources and wait for each other.\n\n"
            "Prevention breaks one of the four Coffman conditions: mutual exclusion, hold and wait, no preemption, or circular wait."
        )
    client.post("/folders", json={"path": d}, headers=H)
    client.post("/scan", headers=H)
    _wait_scan()

    # Turn 1: initial question
    r1 = client.post("/voice/ask", json={"q": "What is a deadlock?", "history": []}, headers=H)
    assert r1.status_code == 200
    b1 = r1.json()
    assert b1["grounded"] is True
    assert "os_deadlocks.txt" in b1["answer"]
    assert len(b1["sources"]) >= 1

    # Turn 2: follow-up using pronoun/short phrase without repeating "deadlock"
    history = [
        {"role": "user", "text": "What is a deadlock?"},
        {"role": "assistant", "text": b1["answer"]},
    ]
    r2 = client.post("/voice/ask", json={"q": "how do we prevent it?", "history": history}, headers=H)
    assert r2.status_code == 200
    b2 = r2.json()
    assert b2["grounded"] is True
    assert "os_deadlocks.txt" in b2["answer"]
    assert "deadlock" in b2["resolved_query"].lower()


def test_voice_ask_says_when_evidence_is_missing():
    r = client.post(
        "/voice/ask",
        json={"q": "quantum teleportation banana xyz999", "history": []},
        headers=H,
    )
    assert r.status_code == 200
    body = r.json()
    assert body["grounded"] is False
    assert "could not find" in body["answer"].lower()
    assert body["sources"] == []


def test_voice_transcribe_m4a_and_mp4_content_types(monkeypatch):
    seen = []
    monkeypatch.setattr("voice.transcribe_audio_bytes", lambda data, suffix=".webm": seen.append((data, suffix)) or "ok")

    r1 = client.post("/voice/transcribe", headers={**H, "Content-Type": "audio/m4a"}, content=b"abc")
    r2 = client.post("/voice/transcribe", headers={**H, "Content-Type": "audio/mp4"}, content=b"def")
    assert r1.status_code == 200 and r2.status_code == 200
    assert seen == [(b"abc", ".m4a"), (b"def", ".m4a")]


def test_voice_transcribe_multipart_form_data(monkeypatch):
    seen = []
    monkeypatch.setattr("voice.transcribe_audio_bytes", lambda data, suffix=".webm": seen.append((data, suffix)) or "hello")

    r = client.post(
        "/voice/transcribe",
        headers=H,
        files={"file": ("recording.m4a", b"fake-m4a-bytes", "audio/m4a")},
    )
    assert r.status_code == 200
    assert r.json() == {"text": "hello"}
    assert seen == [(b"fake-m4a-bytes", ".m4a")]
