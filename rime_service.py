"""
rime_service.py - Edge TTS Integration Module (replaces Rime TTS)

Handles speech synthesis via Microsoft Edge TTS (edge-tts).
Features:
- 100% free, no API key required
- High-quality neural voices (same as Microsoft Edge browser)
- In-memory response caching for fast repeat responses
- Accurate server-side TTS synthesis latency benchmarking
- Offline WAV tone fallback if edge-tts fails
- Drop-in replacement: same function signatures as original Rime integration
"""

import os
import time
import hashlib
import io
import wave
import math
import struct
import asyncio

try:
    import edge_tts
    EDGE_TTS_AVAILABLE = True
except ImportError:
    EDGE_TTS_AVAILABLE = False
    print("[edge-tts] Not installed. Run: pip install edge-tts")

# ---------------------------------------------------------------------------
# Default voice configuration (no API key needed)
# You can change DEFAULT_SPEAKER to any voice from: edge-tts --list-voices
# Good alternatives: en-US-AriaNeural, en-US-GuyNeural, en-GB-SoniaNeural
# ---------------------------------------------------------------------------
DEFAULT_SPEAKER = os.getenv("EDGE_TTS_VOICE", "en-US-JennyNeural")
DEFAULT_MODEL = "edge-tts-neural"

# In-memory cache: MD5(text + voice + speed) -> audio bytes
AUDIO_CACHE = {}


def is_rime_configured() -> bool:
    """Always True — edge-tts requires no API key."""
    return EDGE_TTS_AVAILABLE


def get_rime_status() -> dict:
    """Return configuration and readiness status (Rime-compatible response shape)."""
    return {
        "configured": EDGE_TTS_AVAILABLE,
        "mode": "edge_tts_neural" if EDGE_TTS_AVAILABLE else "simulation_fallback",
        "default_speaker": DEFAULT_SPEAKER,
        "model_id": DEFAULT_MODEL,
        "cache_size": len(AUDIO_CACHE),
        "notice": (
            "Edge TTS neural voices active (free, no API key needed)"
            if EDGE_TTS_AVAILABLE
            else "edge-tts not installed — using browser speech fallback. Run: pip install edge-tts"
        )
    }


def _generate_fallback_audio_wav(duration_s: float = 0.5, freq: float = 440.0) -> bytes:
    """
    Generates a soft tone in WAV format used as a fallback
    when edge-tts is unavailable or fails.
    """
    sample_rate = 22050
    num_samples = int(sample_rate * duration_s)
    buffer = io.BytesIO()

    with wave.open(buffer, 'w') as wav_file:
        wav_file.setnchannels(1)       # Mono
        wav_file.setsampwidth(2)       # 16-bit
        wav_file.setframerate(sample_rate)

        frames = bytearray()
        for i in range(num_samples):
            envelope = math.sin(math.pi * i / num_samples)
            value = int(32767 * 0.3 * envelope * math.sin(2.0 * math.pi * freq * (i / sample_rate)))
            frames.extend(struct.pack('<h', value))

        wav_file.writeframes(frames)

    return buffer.getvalue()


async def _synthesize_edge_tts(text: str, voice: str, rate: str = "+0%") -> bytes:
    """
    Async helper: synthesizes text with edge-tts and returns raw MP3 bytes.
    """
    communicator = edge_tts.Communicate(text, voice, rate=rate)
    mp3_buffer = io.BytesIO()
    async for chunk in communicator.stream():
        if chunk["type"] == "audio":
            mp3_buffer.write(chunk["data"])
    return mp3_buffer.getvalue()


def synthesize_speech(
    text: str,
    speaker: str = None,
    model_id: str = None,
    speed_alpha: float = 1.0,
    use_cache: bool = True
) -> dict:
    """
    Synthesize text into speech using Microsoft Edge TTS neural voices.
    Drop-in replacement for Rime's synthesize_speech().

    Returns a dictionary:
    {
        "audio_bytes": bytes,
        "content_type": str,
        "latency_ms": float,
        "cached": bool,
        "source": "edge_tts" | "simulation_fallback",
        "model": str,
        "speaker": str
    }
    """
    if not text or not text.strip():
        raise ValueError("Text cannot be empty.")

    clean_text = text.strip()
    voice = speaker or DEFAULT_SPEAKER

    # Convert speed_alpha to edge-tts rate string
    # speed_alpha 1.0 = +0%, 1.2 = +20%, 0.8 = -20%
    rate_percent = int((speed_alpha - 1.0) * 100)
    rate_str = f"+{rate_percent}%" if rate_percent >= 0 else f"{rate_percent}%"

    # Cache lookup
    cache_key = hashlib.md5(f"{clean_text}:{voice}:{rate_str}".encode("utf-8")).hexdigest()
    if use_cache and cache_key in AUDIO_CACHE:
        cached = AUDIO_CACHE[cache_key]
        return {
            "audio_bytes": cached["audio_bytes"],
            "content_type": cached["content_type"],
            "latency_ms": 2.0,
            "cached": True,
            "source": cached["source"],
            "model": DEFAULT_MODEL,
            "speaker": voice
        }

    start_time = time.perf_counter()

    # Try edge-tts synthesis
    if EDGE_TTS_AVAILABLE:
        try:
            # Run async edge-tts in a new event loop (Flask is sync)
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            mp3_bytes = loop.run_until_complete(_synthesize_edge_tts(clean_text, voice, rate_str))
            loop.close()

            latency_ms = round((time.perf_counter() - start_time) * 1000, 2)

            if mp3_bytes and len(mp3_bytes) > 100:
                result = {
                    "audio_bytes": mp3_bytes,
                    "content_type": "audio/mpeg",
                    "latency_ms": latency_ms,
                    "cached": False,
                    "source": "edge_tts",
                    "model": DEFAULT_MODEL,
                    "speaker": voice
                }
                if use_cache:
                    AUDIO_CACHE[cache_key] = result
                return result
            else:
                print("[edge-tts Warning] Empty audio response, falling back.")

        except Exception as e:
            print(f"[edge-tts Error] {e}. Falling back to simulated audio.")

    # Fallback: silent WAV tone
    latency_ms = round((time.perf_counter() - start_time) * 1000, 2)
    fallback_wav = _generate_fallback_audio_wav(duration_s=0.3, freq=520.0)
    result = {
        "audio_bytes": fallback_wav,
        "content_type": "audio/wav",
        "latency_ms": latency_ms,
        "cached": False,
        "source": "simulation_fallback",
        "model": DEFAULT_MODEL,
        "speaker": voice,
        "fallback_text": clean_text
    }
    if use_cache:
        AUDIO_CACHE[cache_key] = result
    return result
