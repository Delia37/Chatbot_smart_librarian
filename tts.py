# tts.py
from __future__ import annotations
import os
import io
import sys
import tempfile
import platform
import ctypes
from typing import Optional, Tuple, List

def _win_coinitialize() -> None:
    """On Windows ensure COM is initialized for this thread."""
    if platform.system() == "Windows":
        try:
            ctypes.windll.ole32.CoInitialize(None)  # idempotent-ish; ignore E_CHANGED_MODE
        except Exception:
            pass

def _new_engine():
    """Create a fresh pyttsx3 engine instance, COM-initialized on Windows."""
    _win_coinitialize()
    import pyttsx3  # import here to avoid import-time side effects
    # Explicit driver on Windows helps avoid auto-detect hiccups
    driver = "sapi5" if platform.system() == "Windows" else None
    return pyttsx3.init(driverName=driver)

def list_voices() -> Tuple[List[str], List[str]]:
    """
    Returns (voice_ids, labels). If initialization fails, returns empty lists.
    Call lazily from the UI to avoid Streamlit import-time crashes.
    """
    try:
        eng = _new_engine()
        voices = eng.getProperty("voices") or []
        ids, labels = [], []
        for v in voices:
            vid = getattr(v, "id", "")
            name = getattr(v, "name", "") or "Voice"
            # Try to extract language & gender if available
            try:
                langs = getattr(v, "languages", None)
                lang = ""
                if langs:
                    raw = langs[0]
                    lang = raw.decode("utf-8", "ignore").replace("\x05", "") if isinstance(raw, (bytes, bytearray)) else str(raw)
            except Exception:
                lang = ""
            gender = getattr(v, "gender", "") or ""
            label = " - ".join([x for x in [name, lang, gender] if x]).strip(" -")
            ids.append(vid)
            labels.append(label)
        return ids, labels
    except Exception:
        return [], []

def synthesize_wav(text: str, voice_id: Optional[str] = None, rate: int = 180, volume: float = 1.0) -> bytes:
    """
    Synthesize text to WAV bytes using pyttsx3. Safe for Windows (CoInitialize).
    """
    eng = _new_engine()
    try:
        if voice_id:
            eng.setProperty("voice", voice_id)
    except Exception:
        pass
    try:
        eng.setProperty("rate", int(rate))
    except Exception:
        pass
    try:
        eng.setProperty("volume", float(volume))
    except Exception:
        pass

    with tempfile.NamedTemporaryFile(delete=False, suffix=".wav") as f:
        out_path = f.name
    try:
        eng.save_to_file(text, out_path)
        eng.runAndWait()
        with open(out_path, "rb") as fh:
            return fh.read()
    finally:
        try:
            os.remove(out_path)
        except Exception:
            pass
