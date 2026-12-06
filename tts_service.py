"""
tts_service.py - Text-to-speech for the interviewer's voice.

Uses Microsoft Edge neural voices through the free `edge-tts` package
(no API key). Results are cached in a bounded LRU cache, so repeated
phrases and prefetched questions play instantly.

If synthesis fails, the API answers 503 and the browser falls back to
its built-in speechSynthesis voice.
"""

import asyncio
import hashlib
import os
import threading
import time
from collections import OrderedDict

try:
    import edge_tts
    EDGE_TTS_AVAILABLE = True
except ImportError:
    EDGE_TTS_AVAILABLE = False

DEFAULT_VOICE = os.getenv("EDGE_TTS_VOICE", "en-US-AriaNeural")
MAX_TEXT_CHARS = 1200
CACHE_SIZE = 300

_cache = OrderedDict()
_lock = threading.Lock()


def status():
    return {"available": EDGE_TTS_AVAILABLE, "voice": DEFAULT_VOICE, "cached": len(_cache)}


async def _synthesize(text, voice, rate):
    buf = bytearray()
    async for chunk in edge_tts.Communicate(text, voice, rate=rate).stream():
        if chunk["type"] == "audio":
            buf.extend(chunk["data"])
    return bytes(buf)


def synthesize(text, speed=1.0, voice=None):
    """Return (mp3_bytes, latency_ms, cached). Raises on failure."""
    if not EDGE_TTS_AVAILABLE:
        raise RuntimeError("edge-tts is not installed")
    text = (text or "").strip()[:MAX_TEXT_CHARS]
    if not text:
        raise ValueError("No text to speak")
    speed = min(1.5, max(0.6, float(speed)))
    rate = f"{round((speed - 1) * 100):+d}%"
    voice = voice or DEFAULT_VOICE

    key = hashlib.sha1(f"{voice}|{rate}|{text}".encode()).hexdigest()
    with _lock:
        if key in _cache:
            _cache.move_to_end(key)
            return _cache[key], 0, True

    start = time.perf_counter()
    audio = asyncio.run(_synthesize(text, voice, rate))
    if len(audio) < 100:
        raise RuntimeError("Empty audio from TTS")
    latency = round((time.perf_counter() - start) * 1000)

    with _lock:
        _cache[key] = audio
        while len(_cache) > CACHE_SIZE:
            _cache.popitem(last=False)
    return audio, latency, False
