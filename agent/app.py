import os
import re
import sys
import fnmatch
import sqlite3
import hashlib
import secrets
import subprocess
import threading
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
from contextlib import contextmanager
from fastapi import FastAPI, HTTPException, Depends, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import APIKeyHeader
from pydantic import BaseModel
from pypdf import PdfReader

HOME = Path(os.environ.get("SIFT_HOME", Path.home() / ".sift"))
HOME.mkdir(parents=True, exist_ok=True)
DB_PATH = HOME / "index.db"
TOKEN_PATH = HOME / "token"
TEXT_EXT = {".txt", ".md", ".pdf", ".docx"}
SKIP_DIRS = {
    ".git",
    "node_modules",
    "__pycache__",
    ".venv",
    "windows",
    "program files",
    "program files (x86)",
    "programdata",
    "$recycle.bin",
    "system volume information",
    "recovery",
    "perflogs",
    "appdata",
    "onedrivetemp",
}

SCAN = {
    "running": False,
    "done": 0,
    "total": 0,
    "indexed": 0,
    "unchanged": 0,
    "failed": 0,
    "removed": 0,
}
SCAN_LOCK = threading.Lock()

if not TOKEN_PATH.exists():
    TOKEN_PATH.write_text(secrets.token_urlsafe(32), encoding="utf-8")
TOKEN = TOKEN_PATH.read_text(encoding="utf-8").strip()

key_header = APIKeyHeader(name="X-Sift-Token", auto_error=False)


def require_token(k: str = Depends(key_header)):
    if not k or not secrets.compare_digest(k, TOKEN):
        raise HTTPException(status_code=401, detail="Missing or wrong token")


auth = [Depends(require_token)]

app = FastAPI(title="Sift agent")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:5174",
        "http://127.0.0.1:5174",
        "http://localhost:8081",
        "http://127.0.0.1:8081",
    ],
    allow_methods=["*"],
    allow_headers=["*"],
)


@contextmanager
def get_db():
    """Manages SQLite connection lifecycle and guarantees closure on Windows."""
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("CREATE TABLE IF NOT EXISTS folders(path TEXT PRIMARY KEY)")
    conn.execute("CREATE TABLE IF NOT EXISTS files(path TEXT PRIMARY KEY, hash TEXT)")
    conn.execute("CREATE TABLE IF NOT EXISTS excludes(pattern TEXT PRIMARY KEY)")
    conn.execute("CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT)")
    conn.execute("CREATE VIRTUAL TABLE IF NOT EXISTS chunks USING fts5(path UNINDEXED, text)")
    try:
        with conn:
            yield conn
    finally:
        conn.close()


db = get_db


def is_paused(c):
    row = c.execute("SELECT value FROM settings WHERE key='paused'").fetchone()
    return bool(row and row[0] == "1")


class Folder(BaseModel):
    path: str


class Pattern(BaseModel):
    pattern: str


class VoiceAskRequest(BaseModel):
    q: str
    history: list[dict] = []
    limit: int = 5


def chunk(text: str, size: int = 800):
    parts, buf = [], ""
    for para in re.split(r"\n\s*\n", text):
        if len(buf) + len(para) > size and buf:
            parts.append(buf.strip())
            buf = ""
        buf += para + "\n\n"
    if buf.strip():
        parts.append(buf.strip())
    return parts


def extract(fp: Path) -> str:
    ext = fp.suffix.lower()
    if ext == ".pdf":
        try:
            reader = PdfReader(str(fp))
            return "\n\n".join((p.extract_text() or "") for p in reader.pages)
        except Exception:
            return ""
    if ext == ".docx":
        try:
            with zipfile.ZipFile(str(fp)) as zf:
                xml_bytes = zf.read("word/document.xml")
            root = ET.fromstring(xml_bytes)
            ns = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
            paras = []
            for p in root.iter(f"{ns}p"):
                txt = "".join(t.text or "" for t in p.iter(f"{ns}t"))
                if txt.strip():
                    paras.append(txt.strip())
            return "\n\n".join(paras)
        except Exception:
            return ""
    return fp.read_text(encoding="utf-8", errors="ignore")


def excluded(fp: Path, patterns):
    return any(fnmatch.fnmatch(part, pat) for part in fp.parts for pat in patterns)


@app.get("/health")
def health():
    return {"ok": True, "service": "sift-agent"}


@app.get("/folders", dependencies=auth)
def list_folders():
    with db() as c:
        return [r[0] for r in c.execute("SELECT path FROM folders ORDER BY path")]


@app.post("/folders", dependencies=auth)
def add_folder(f: Folder):
    p = Path(f.path).expanduser().resolve()
    if not p.is_dir():
        raise HTTPException(status_code=400, detail="Not a folder")
    with db() as c:
        c.execute("INSERT OR IGNORE INTO folders VALUES (?)", (str(p),))
    return {"added": str(p)}


@app.delete("/folders", dependencies=auth)
def remove_folder(f: Folder):
    p = str(Path(f.path).expanduser().resolve())
    prefix = p + os.sep
    n = len(prefix)
    with db() as c:
        c.execute("DELETE FROM folders WHERE path=?", (p,))
        c.execute("DELETE FROM chunks WHERE substr(path,1,?)=?", (n, prefix))
        c.execute("DELETE FROM files WHERE substr(path,1,?)=?", (n, prefix))
    return {"removed": p}


@app.get("/excludes", dependencies=auth)
def list_excludes():
    with db() as c:
        return [r[0] for r in c.execute("SELECT pattern FROM excludes ORDER BY pattern")]


@app.post("/excludes", dependencies=auth)
def add_exclude(p: Pattern):
    pat = p.pattern.strip()
    if not pat:
        raise HTTPException(400, "Empty pattern")
    with db() as c:
        c.execute("INSERT OR IGNORE INTO excludes VALUES (?)", (pat,))
    return {"added": pat}


@app.delete("/excludes", dependencies=auth)
def remove_exclude(p: Pattern):
    with db() as c:
        c.execute("DELETE FROM excludes WHERE pattern=?", (p.pattern,))
    return {"removed": p.pattern}


@app.get("/files", dependencies=auth)
def list_files(limit: int = 100, offset: int = 0):
    with db() as c:
        rows = c.execute(
            "SELECT path FROM files ORDER BY path LIMIT ? OFFSET ?",
            (min(limit, 500), offset),
        ).fetchall()
    return [r[0] for r in rows]


def do_scan():
    try:
        with db() as c:
            folders = [r[0] for r in c.execute("SELECT path FROM folders")]
            pats = [r[0] for r in c.execute("SELECT pattern FROM excludes")]
            files = []
            aborted = False
            for folder in folders:
                if is_paused(c):
                    aborted = True
                    break
                folder_path = Path(folder)
                if not folder_path.exists():
                    continue
                for root, dirnames, filenames in os.walk(str(folder_path), topdown=True, onerror=lambda _e: None):
                    if is_paused(c):
                        aborted = True
                        break
                    dirnames[:] = [
                        d for d in dirnames
                        if d.lower() not in SKIP_DIRS and not d.startswith(".")
                    ]
                    for fname in filenames:
                        fp = Path(root) / fname
                        if fp.suffix.lower() in TEXT_EXT and not excluded(fp, pats):
                            files.append(fp)
                if aborted:
                    break
            SCAN.update(total=len(files), done=0, indexed=0, unchanged=0, failed=0, removed=0)
            for fp in files:
                if is_paused(c):
                    aborted = True
                    break
                SCAN["done"] += 1
                try:
                    text = extract(fp)
                except Exception:
                    SCAN["failed"] += 1
                    continue
                h = hashlib.sha256(text.encode("utf-8", errors="ignore")).hexdigest()
                row = c.execute("SELECT hash FROM files WHERE path=?", (str(fp),)).fetchone()
                if row and row[0] == h:
                    SCAN["unchanged"] += 1
                    continue
                c.execute("DELETE FROM chunks WHERE path=?", (str(fp),))
                for part in chunk(text):
                    c.execute("INSERT INTO chunks VALUES (?, ?)", (str(fp), part))
                c.execute("INSERT OR REPLACE INTO files VALUES (?, ?)", (str(fp), h))
                SCAN["indexed"] += 1
                c.commit()

            if not aborted:
                keep = {str(f) for f in files}
                for (p,) in c.execute("SELECT path FROM files").fetchall():
                    if p not in keep:
                        c.execute("DELETE FROM chunks WHERE path=?", (p,))
                        c.execute("DELETE FROM files WHERE path=?", (p,))
                        SCAN["removed"] += 1

            roots = [r[0] + os.sep for r in c.execute("SELECT path FROM folders")]
            for (p,) in c.execute("SELECT path FROM files").fetchall():
                if not any(p.startswith(r) for r in roots):
                    c.execute("DELETE FROM chunks WHERE path=?", (p,))
                    c.execute("DELETE FROM files WHERE path=?", (p,))
                    SCAN["removed"] += 1
            c.commit()
    finally:
        with SCAN_LOCK:
            SCAN["running"] = False


@app.post("/scan", dependencies=auth, status_code=202)
def scan():
    with SCAN_LOCK:
        with db() as c:
            if is_paused(c):
                raise HTTPException(409, "Indexing is paused")
        if SCAN["running"]:
            raise HTTPException(409, "Scan already running")
        SCAN["running"] = True
    threading.Thread(target=do_scan, daemon=True).start()
    return {"started": True}


@app.get("/scan/status", dependencies=auth)
def scan_status():
    return SCAN


def _filter_clauses(ext: str, folder: str):
    """Build parameterized SQL predicates for optional ext and folder filters."""
    clauses, args = [], []
    if ext:
        e = "." + re.sub(r"[^a-z0-9]", "", ext.lower())
        clauses.append("lower(path) LIKE ?")
        args.append("%" + e)
    if folder:
        pre = str(Path(folder).expanduser().resolve()) + os.sep
        clauses.append("substr(path,1,?)=?")
        args += [len(pre), pre]
    return clauses, args


STOPWORDS = {
    "a", "about", "am", "an", "and", "are", "as", "at", "be", "can", "contains",
    "did", "do", "find", "for", "from", "had", "has", "have", "how", "i", "in",
    "is", "it", "looking", "me", "my", "of", "on", "or", "our", "save", "saved",
    "show", "that", "the", "this", "to", "was", "we", "what", "when", "where",
    "which", "who", "why", "with", "you", "your",
}


def _fts_query(q: str):
    """Build a safe OR FTS5 query after stripping filler words."""
    raw = []
    for word in q.split():
        parts = [p.lower() for p in re.split(r"[^A-Za-z0-9]+", word) if p]
        term = " ".join(parts)
        if term and term not in raw:
            raw.append(term)
    meaningful = [t for t in raw if t not in STOPWORDS]
    chosen = (meaningful or raw)[:16]
    return " OR ".join(f'"{t}"' for t in chosen), chosen


@app.get("/search", dependencies=auth)
def search(q: str, limit: int = 10, ext: str = "", folder: str = "", mode: str = "keyword"):
    limit = max(1, min(limit, 50))
    clauses, filter_args = _filter_clauses(ext, folder)

    if mode in ("meaning", "semantic", "hybrid"):
        if not q.strip():
            return []
        from semantic import rank_chunks, rank_hybrid

        sql = "SELECT path, text FROM chunks"
        if clauses:
            sql += " WHERE " + " AND ".join(clauses)
        with db() as c:
            rows = c.execute(sql, filter_args).fetchall()
        results = (
            rank_hybrid(rows, q, limit)
            if mode == "hybrid"
            else rank_chunks(rows, q, limit)
        )
        return [{"file": p, "snippet": t[:160], "score": round(s, 4)} for p, t, s in results]

    match, chosen = _fts_query(q)
    if not chosen:
        return []
    sql = ("SELECT path, text, snippet(chunks, 1, '[', ']', '...', 12), bm25(chunks) "
           "FROM chunks WHERE chunks MATCH ?")
    args = [match]
    if clauses:
        sql += " AND " + " AND ".join(clauses)
        args.extend(filter_args)
    sql += " ORDER BY bm25(chunks)"

    def _reasons(text: str, path: str) -> list[str]:
        low_text = (text or "").lower()
        low_name = Path(path).name.lower()
        out_r = [f'Mentions "{t}"' for t in chosen if t in low_text]
        out_r += [f'Filename matches "{t}"' for t in chosen if t in low_name]
        return out_r

    if len(chosen) > 1:
        cap = max(limit * 20, 200)
        with db() as c:
            rows = c.execute(f"{sql} LIMIT ?", args + [cap]).fetchall()
        scored = []
        for path, text, snip, score in rows:
            hay = ((text or "") + " " + Path(path).name).lower()
            hits = sum(1 for t in chosen if t in hay)
            scored.append((hits, score, path, text, snip))
        scored.sort(key=lambda x: (-x[0], x[1]))
        out, seen = [], set()
        for _, score, path, text, snip in scored:
            if path in seen:
                continue
            seen.add(path)
            out.append({"file": path, "snippet": snip, "score": -score, "reasons": _reasons(text, path)})
            if len(out) == limit:
                break
    else:
        batch = max(limit * 5, 50)
        out, seen, offset = [], set(), 0
        with db() as c:
            while len(out) < limit:
                rows = c.execute(f"{sql} LIMIT ? OFFSET ?", args + [batch, offset]).fetchall()
                if not rows:
                    break
                for path, text, snip, score in rows:
                    if path in seen:
                        continue
                    seen.add(path)
                    out.append({"file": path, "snippet": snip, "score": -score, "reasons": _reasons(text, path)})
                    if len(out) == limit:
                        break
                if len(rows) < batch:
                    break
                offset += batch

    if len(out) < limit:
        name_clauses = ["instr(lower(path), ?) > 0" for _ in chosen]
        fsql = f"SELECT path FROM files WHERE ({' OR '.join(name_clauses)})"
        fargs = list(chosen)
        if clauses:
            fsql += " AND " + " AND ".join(clauses)
            fargs.extend(filter_args)
        fsql += " LIMIT ?"
        fargs.append(max(limit * 5, 50))
        with db() as c:
            for (path,) in c.execute(fsql, fargs).fetchall():
                if path in seen:
                    continue
                low_name = Path(path).name.lower()
                matched = [f'Filename matches "{t}"' for t in chosen if t in low_name]
                if not matched:
                    continue
                seen.add(path)
                out.append({"file": path, "snippet": "", "score": float(len(matched)), "reasons": matched})
                if len(out) == limit:
                    break
    return out


@app.post("/open", dependencies=auth)
def open_file(f: Folder):
    p = str(Path(f.path).expanduser().resolve())
    with db() as c:
        row = c.execute("SELECT 1 FROM files WHERE path=?", (p,)).fetchone()
    if not row or not Path(p).is_file():
        raise HTTPException(status_code=404, detail="Indexed file not found")
    if sys.platform.startswith("win"):
        os.startfile(p)
    elif sys.platform == "darwin":
        subprocess.Popen(["open", p])
    else:
        subprocess.Popen(["xdg-open", p])
    return {"opened": p}


def _audio_suffix(ctype: str, filename: str = "") -> str:
    """Resolve a safe audio container suffix from filename or Content-Type."""
    ext = Path(filename).suffix.lower() if filename else ""
    if ext in (".wav", ".ogg", ".webm", ".m4a", ".mp3"):
        return ext
    c = ctype.lower()
    if "wav" in c:
        return ".wav"
    if "ogg" in c:
        return ".ogg"
    if "m4a" in c or "mp4" in c or "aac" in c:
        return ".m4a"
    if "mp3" in c or "mpeg" in c:
        return ".mp3"
    return ".webm"


@app.post("/voice/transcribe", dependencies=auth)
async def voice_transcribe(request: Request):
    from email.parser import BytesParser
    from voice import transcribe_audio_bytes

    raw_ctype = request.headers.get("content-type") or ""
    body = await request.body()
    audio = body
    suffix = _audio_suffix(raw_ctype)

    if "multipart/form-data" in raw_ctype.lower():
        msg = BytesParser().parsebytes(f"Content-Type: {raw_ctype}\r\n\r\n".encode("latin-1") + body)
        for part in msg.walk():
            if part.get_content_maintype() == "multipart":
                continue
            payload = part.get_payload(decode=True)
            if payload:
                audio = payload
                suffix = _audio_suffix(part.get_content_type() or "", part.get_filename() or "")
                break

    try:
        text = transcribe_audio_bytes(audio, suffix=suffix)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except RuntimeError as exc:
        raise HTTPException(status_code=501, detail=str(exc))
    return {"text": text}


@app.post("/voice/ask", dependencies=auth)
def voice_ask(req: VoiceAskRequest):
    from voice import resolve_followup_query, build_grounded_answer

    resolved = resolve_followup_query(req.q, req.history, STOPWORDS)
    hits = search(q=resolved, limit=req.limit)
    result = build_grounded_answer(hits)
    result["resolved_query"] = resolved
    return result


@app.get("/status", dependencies=auth)
def status():
    with db() as c:
        return {
            "folders": c.execute("SELECT COUNT(*) FROM folders").fetchone()[0],
            "files": c.execute("SELECT COUNT(*) FROM files").fetchone()[0],
            "chunks": c.execute("SELECT COUNT(*) FROM chunks").fetchone()[0],
            "paused": is_paused(c),
        }


@app.post("/pause", dependencies=auth)
def pause():
    with db() as c:
        c.execute("INSERT OR REPLACE INTO settings VALUES ('paused','1')")
    return {"paused": True}


@app.post("/resume", dependencies=auth)
def resume():
    with db() as c:
        c.execute("INSERT OR REPLACE INTO settings VALUES ('paused','0')")
    return {"paused": False}


@app.delete("/index", dependencies=auth)
def delete_index():
    with db() as c:
        c.execute("DELETE FROM chunks")
        c.execute("DELETE FROM files")
    return {"deleted": True}
