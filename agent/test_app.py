import os
import time
import tempfile
import threading
from pathlib import Path

os.environ["SIFT_HOME"] = tempfile.mkdtemp()  # must be set before importing app

from fastapi.testclient import TestClient
import app as agent

client = TestClient(agent.app)
H = {"X-Sift-Token": agent.TOKEN}


def make_folder(text="Deadlock happens when two threads wait on each other."):
    d = tempfile.mkdtemp()
    with open(os.path.join(d, "os.txt"), "w", encoding="utf-8") as f:
        f.write(text)
    return d


def wait_scan():
    for _ in range(100):
        if not client.get("/scan/status", headers=H).json()["running"]:
            return
        time.sleep(0.1)
    raise AssertionError("scan never finished")


def test_health_is_open():
    assert client.get("/health").status_code == 200


def test_token_required():
    assert client.get("/status").status_code == 401
    assert client.get("/status", headers={"X-Sift-Token": "wrong"}).status_code == 401


def test_no_token_is_401():
    r = client.get("/search", params={"q": "x"})
    assert r.status_code == 401


def test_index_and_search():
    d = make_folder()
    client.post("/folders", json={"path": d}, headers=H)
    assert client.post("/scan", headers=H).status_code == 202
    wait_scan()
    assert client.get("/scan/status", headers=H).json()["indexed"] >= 1
    hits = client.get("/search", params={"q": "deadlock"}, headers=H).json()
    assert len(hits) >= 1


def test_odd_query_does_not_crash():
    r = client.get("/search", params={"q": '" OR * ('}, headers=H)
    assert r.status_code == 200


def test_pause_blocks_scan():
    client.post("/pause", headers=H)
    assert client.post("/scan", headers=H).status_code == 409
    client.post("/resume", headers=H)


def test_pause_mid_scan_halts(monkeypatch):
    client.delete("/index", headers=H)
    d = tempfile.mkdtemp()
    for i in range(6):
        with open(os.path.join(d, f"note_{i}.txt"), "w", encoding="utf-8") as f:
            f.write(f"Sample note content {i} for pause test\n")

    orig_extract = agent.extract
    first_done = threading.Event()
    allow_rest = threading.Event()

    def controlled_extract(fp):
        txt = orig_extract(fp)
        first_done.set()
        allow_rest.wait(timeout=5)
        return txt

    monkeypatch.setattr(agent, "extract", controlled_extract)
    client.post("/folders", json={"path": d}, headers=H)
    assert client.post("/scan", headers=H).status_code == 202
    assert first_done.wait(timeout=5)
    # Pause after first file has started, before remaining files run
    client.post("/pause", headers=H)
    allow_rest.set()
    wait_scan()
    status = client.get("/scan/status", headers=H).json()
    assert not status["running"]
    assert 1 <= status["done"] < status["total"]
    client.post("/resume", headers=H)


def test_concurrent_scan_returns_409(monkeypatch):
    d = tempfile.mkdtemp()
    with open(os.path.join(d, "slow.txt"), "w", encoding="utf-8") as f:
        f.write("concurrent scan guard")
    orig_extract = agent.extract
    entered = threading.Event()
    release = threading.Event()

    def slow_extract(fp):
        entered.set()
        release.wait(timeout=5)
        return orig_extract(fp)

    monkeypatch.setattr(agent, "extract", slow_extract)
    client.post("/folders", json={"path": d}, headers=H)
    results = []

    def trigger():
        results.append(client.post("/scan", headers=H).status_code)

    t1 = threading.Thread(target=trigger)
    t1.start()
    assert entered.wait(timeout=5)
    results.append(client.post("/scan", headers=H).status_code)
    release.set()
    t1.join(timeout=5)
    wait_scan()
    assert sorted(results) == [202, 409]


def test_delete_index_empties_search():
    client.delete("/index", headers=H)
    assert client.get("/search", params={"q": "deadlock"}, headers=H).json() == []


def test_folder_management():
    d = tempfile.mkdtemp()
    res_add = client.post("/folders", json={"path": d}, headers=H)
    assert res_add.status_code == 200

    res_list = client.get("/folders", headers=H)
    assert res_list.status_code == 200
    assert any(os.path.samefile(p, d) if os.path.exists(p) else p == d for p in res_list.json())

    res_del = client.request("DELETE", "/folders", json={"path": d}, headers=H)
    assert res_del.status_code == 200
    assert str(res_del.json()["removed"]) == str(Path(d).expanduser().resolve())


def test_deleted_file_leaves_index():
    d = make_folder("zebra crossing rules")
    client.post("/folders", json={"path": d}, headers=H)
    client.post("/scan", headers=H)
    wait_scan()
    assert len(client.get("/search", params={"q": "zebra"}, headers=H).json()) >= 1
    os.remove(os.path.join(d, "os.txt"))
    client.post("/scan", headers=H)
    wait_scan()
    assert client.get("/search", params={"q": "zebra"}, headers=H).json() == []


def test_exclude_pattern():
    d = make_folder("quokka habitat")
    client.post("/folders", json={"path": d}, headers=H)
    client.post("/excludes", json={"pattern": "os.txt"}, headers=H)
    client.post("/scan", headers=H)
    wait_scan()
    assert client.get("/search", params={"q": "quokka"}, headers=H).json() == []
    client.request("DELETE", "/excludes", json={"pattern": "os.txt"}, headers=H)


def test_list_files_and_excludes():
    d = make_folder("sample file test")
    client.post("/folders", json={"path": d}, headers=H)
    client.post("/scan", headers=H)
    wait_scan()
    files = client.get("/files", headers=H).json()
    assert len(files) >= 1
    assert any("os.txt" in f for f in files)

    client.post("/excludes", json={"pattern": "*.secret"}, headers=H)
    excludes = client.get("/excludes", headers=H).json()
    assert "*.secret" in excludes
    client.request("DELETE", "/excludes", json={"pattern": "*.secret"}, headers=H)
    assert "*.secret" not in client.get("/excludes", headers=H).json()


def test_remove_folder_keeps_sibling():
    base = tempfile.mkdtemp()
    a, b = os.path.join(base, "notes"), os.path.join(base, "notes2")
    os.mkdir(a); os.mkdir(b)
    open(os.path.join(a, "a.txt"), "w").write("giraffe neck")
    open(os.path.join(b, "b.txt"), "w").write("giraffe tall")
    client.post("/folders", json={"path": a}, headers=H)
    client.post("/folders", json={"path": b}, headers=H)
    client.post("/scan", headers=H); wait_scan()
    client.request("DELETE", "/folders", json={"path": a}, headers=H)
    hits = client.get("/search", params={"q": "giraffe"}, headers=H).json()
    assert len(hits) == 1 and hits[0]["file"].endswith("b.txt")


def test_one_hit_per_file():
    d = tempfile.mkdtemp()
    text = "\n\n".join(["wombat " * 100] * 3)  # long enough for several chunks
    open(os.path.join(d, "w.txt"), "w").write(text)
    client.post("/folders", json={"path": d}, headers=H)
    client.post("/scan", headers=H); wait_scan()
    hits = client.get("/search", params={"q": "wombat"}, headers=H).json()
    assert len(hits) == 1


def test_ext_filter():
    d = tempfile.mkdtemp()
    open(os.path.join(d, "x.txt"), "w").write("platypus fact")
    open(os.path.join(d, "y.md"), "w").write("platypus fact")
    client.post("/folders", json={"path": d}, headers=H)
    client.post("/scan", headers=H); wait_scan()
    hits = client.get("/search", params={"q": "platypus", "ext": "md"}, headers=H).json()
    assert len(hits) == 1 and hits[0]["file"].endswith(".md")


def test_default_mode_is_keyword():
    d = tempfile.mkdtemp()
    with open(os.path.join(d, "k.txt"), "w", encoding="utf-8") as f:
        f.write("narwhal tusks")
    client.post("/folders", json={"path": d}, headers=H)
    client.post("/scan", headers=H)
    wait_scan()
    a = client.get("/search", params={"q": "narwhal"}, headers=H).json()
    b = client.get("/search", params={"q": "narwhal", "mode": "keyword"}, headers=H).json()
    assert a == b and len(a) == 1


def test_meaning_and_hybrid_modes():
    pytest = __import__("pytest")
    pytest.importorskip("sentence_transformers")
    d = tempfile.mkdtemp()
    sub = os.path.join(d, "sub")
    os.mkdir(sub)
    with open(os.path.join(d, "marsupial.txt"), "w", encoding="utf-8") as f:
        f.write("The quokka is a small Australian creature known for smiling.")
    with open(os.path.join(sub, "marsupial_md.md"), "w", encoding="utf-8") as f:
        f.write("A smiling Australian marsupial lives on Rottnest Island.")
    client.post("/folders", json={"path": d}, headers=H)
    client.post("/scan", headers=H)
    wait_scan()

    # Meaning mode matches conceptual query and respects ext/folder filters
    res_m = client.get(
        "/search",
        params={"q": "smiling Australian animal", "mode": "meaning", "ext": "md", "folder": sub},
        headers=H,
    ).json()
    assert len(res_m) == 1
    assert res_m[0]["file"].endswith("marsupial_md.md")
    assert "score" in res_m[0]

    # Hybrid mode also respects filters (ext + folder)
    res_h = client.get(
        "/search",
        params={"q": "smiling Australian animal", "mode": "hybrid", "ext": "txt", "folder": d},
        headers=H,
    ).json()
    assert len(res_h) == 1
    assert res_h[0]["file"].endswith("marsupial.txt")


def test_keyword_dedupe_across_many_chunks():
    d = tempfile.mkdtemp()
    # 60 chunks matching "capybara" in one file (exceeds initial batch=50 and limit*5=10)
    many_chunks = "\n\n".join(f"capybara paragraph {i} " + ("filler " * 140) for i in range(60))
    with open(os.path.join(d, "big.txt"), "w", encoding="utf-8") as f:
        f.write(many_chunks)
    with open(os.path.join(d, "small.txt"), "w", encoding="utf-8") as f:
        f.write("capybara single hit")
    client.post("/folders", json={"path": d}, headers=H)
    client.post("/scan", headers=H)
    wait_scan()
    hits = client.get("/search", params={"q": "capybara", "limit": 2}, headers=H).json()
    assert len(hits) == 2
    assert {os.path.basename(h["file"]) for h in hits} == {"big.txt", "small.txt"}


def test_natural_language_query_matches_transcript():
    d = tempfile.mkdtemp()
    with open(os.path.join(d, "academic_transcript.txt"), "w", encoding="utf-8") as f:
        f.write("Covenant University Official Record\nStudent: Olatunji\nCGPA: 4.86")
    with open(os.path.join(d, "other_note.txt"), "w", encoding="utf-8") as f:
        f.write("General course transcript overview without GPA.")
    client.post("/folders", json={"path": d}, headers=H)
    client.post("/scan", headers=H)
    wait_scan()
    hits = client.get(
        "/search",
        params={"q": "i am looking for my transcript that contains my cgpa that is 4.86", "folder": d},
        headers=H,
    ).json()
    assert len(hits) >= 1
    assert os.path.basename(hits[0]["file"]) == "academic_transcript.txt"


def test_filename_fallback_finds_empty_pdf():
    d = tempfile.mkdtemp()
    # Empty/corrupt PDF where text extraction yields ""
    with open(os.path.join(d, "academic_transcript_486.pdf"), "wb") as f:
        f.write(b"%PDF-1.4\n%empty-scan\n")
    client.post("/folders", json={"path": d}, headers=H)
    client.post("/scan", headers=H)
    wait_scan()
    hits = client.get("/search", params={"q": "transcript", "folder": d}, headers=H).json()
    assert len(hits) == 1
    assert os.path.basename(hits[0]["file"]) == "academic_transcript_486.pdf"
    assert hits[0].get("reasons")


def test_docx_extraction():
    import zipfile

    d = tempfile.mkdtemp()
    docx_path = os.path.join(d, "receipt.docx")
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        "<w:body><w:p><w:r><w:t>Wireless headphones receipt 45000 NGN</w:t></w:r></w:p></w:body>"
        "</w:document>"
    )
    with zipfile.ZipFile(docx_path, "w") as zf:
        zf.writestr("word/document.xml", xml)
    client.post("/folders", json={"path": d}, headers=H)
    client.post("/scan", headers=H)
    wait_scan()
    hits = client.get("/search", params={"q": "receipt for my headphones", "folder": d}, headers=H).json()
    assert len(hits) == 1
    assert os.path.basename(hits[0]["file"]) == "receipt.docx"


def test_open_file_rejects_unindexed_path():
    res = client.post("/open", json={"path": "C:/not/indexed/secret.txt"}, headers=H)
    assert res.status_code == 404


def test_open_requires_token():
    res = client.post("/open", json={"path": "C:/not/indexed/secret.txt"})
    assert res.status_code == 401


