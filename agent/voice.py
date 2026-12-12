"""Lightweight offline voice transcription and grounded Q&A helpers."""

import os
import re
import tempfile
import threading
from pathlib import Path

os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")

_whisper = None
_whisper_lock = threading.Lock()

FOLLOWUP_HINTS = {
    "it", "its", "that", "those", "this", "they", "them", "their",
    "more", "else", "another", "also", "again", "explain", "elaborate",
}


def _get_whisper():
    """Load tiny.en int8 capped at 2 CPU threads so any laptop stays cool."""
    global _whisper
    with _whisper_lock:
        if _whisper is None:
            from faster_whisper import WhisperModel

            threads = min(2, os.cpu_count() or 2)
            _whisper = WhisperModel(
                "tiny.en",
                device="cpu",
                compute_type="int8",
                cpu_threads=threads,
                num_workers=1,
            )
    return _whisper


def prewarm_whisper():
    """Load/download the speech model in a background thread on server startup."""
    def _warm():
        try:
            _get_whisper()
        except Exception:
            pass

    threading.Thread(target=_warm, name="sift-voice-prewarm", daemon=True).start()


def transcribe_audio_bytes(audio_bytes: bytes, suffix: str = ".webm") -> str:
    """Transcribe short spoken question audio locally using faster-whisper."""
    if not audio_bytes:
        raise ValueError("Empty audio recording.")
    try:
        model = _get_whisper()
    except ImportError as exc:
        raise RuntimeError(
            "Offline speech-to-text requires faster-whisper (pip install -r agent/requirements-voice.txt)."
        ) from exc

    safe_suffix = suffix if suffix in (".webm", ".wav", ".ogg", ".mp3", ".m4a") else ".webm"
    fd, tmp_path = tempfile.mkstemp(suffix=safe_suffix)
    os.close(fd)
    try:
        Path(tmp_path).write_bytes(audio_bytes)
        segments, _ = model.transcribe(tmp_path, beam_size=1, vad_filter=True)
        return " ".join(seg.text.strip() for seg in segments if seg.text.strip()).strip()
    finally:
        try:
            os.remove(tmp_path)
        except OSError:
            pass


def resolve_followup_query(q: str, history: list[dict], stopwords: set[str]) -> str:
    """Carry topic keywords from prior user turns when current query is a follow-up."""
    words = [w.lower() for w in re.findall(r"[A-Za-z0-9]+", q)]
    has_hint = any(w in FOLLOWUP_HINTS for w in words)
    meaningful_now = [w for w in words if w not in stopwords]
    if not history or (not has_hint and len(meaningful_now) > 2):
        return q

    prior_terms = []
    for turn in reversed(history):
        if turn.get("role") != "user":
            continue
        for w in re.findall(r"[A-Za-z0-9]+", turn.get("text", "")):
            lw = w.lower()
            if lw not in stopwords and lw not in words and lw not in prior_terms:
                prior_terms.append(lw)
        if prior_terms:
            break

    if not prior_terms:
        return q
    return f"{' '.join(prior_terms[:3])} {q}".strip()


def build_grounded_answer(hits: list[dict]) -> dict:
    """Build a concise spoken+written response strictly grounded in matched files."""
    if not hits:
        return {
            "grounded": False,
            "answer": "I could not find any matching evidence in your indexed files for that question.",
            "sources": [],
        }

    parts = []
    for h in hits[:3]:
        name = Path(h["file"]).name
        snip = (h.get("snippet") or "").replace("[", "").replace("]", "").strip()
        if snip:
            parts.append(f"In {name}: {snip}")
        else:
            parts.append(f"Matched file name {name}.")
    return {
        "grounded": True,
        "answer": " ".join(parts),
        "sources": hits,
    }
