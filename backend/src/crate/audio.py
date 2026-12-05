"""Análisis y conversión de audio con ffprobe y ffmpeg."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from crate import proc
from crate.paths import require_program

LOSSLESS = frozenset({".wav", ".aif", ".aiff", ".flac"})
_BITS_BY_FORMAT = {"s16": 16, "s16p": 16, "s32": 24, "s32p": 24, "flt": 32, "fltp": 32}
_PCM_CODEC = {16: "pcm_s16le", 24: "pcm_s24le", 32: "pcm_s32le"}


@dataclass(frozen=True)
class AudioInfo:
    duration: float  # segundos
    codec: str
    sample_rate: int
    bits: int
    kbps: float

    def describe(self, source_ext: str) -> str:
        """«WAV 24-bit 44.1 kHz (de FLAC)»."""
        text = f"WAV {self.bits}-bit {self.sample_rate / 1000:g} kHz"
        if source_ext != ".wav":
            text += f" (de {source_ext.lstrip('.').upper()})"
        return text


def probe(path: Path) -> AudioInfo | None:
    result = proc.run(
        [
            require_program("ffprobe"),
            "-v",
            "error",
            "-select_streams",
            "a:0",
            "-show_entries",
            "format=duration,bit_rate:stream=codec_name,sample_rate,bits_per_raw_sample,"
            "bits_per_sample,sample_fmt,bit_rate",
            "-of",
            "json",
            path,
        ],
        timeout=60,
    )
    if result.returncode != 0:
        return None
    try:
        data = json.loads(result.stdout or "{}")
    except json.JSONDecodeError:
        return None
    if not data.get("streams"):
        return None
    stream = data["streams"][0]
    fmt = data.get("format", {})
    bits = int(stream.get("bits_per_raw_sample") or 0) or int(stream.get("bits_per_sample") or 0)
    bits = bits or _BITS_BY_FORMAT.get(stream.get("sample_fmt", ""), 16)
    return AudioInfo(
        duration=float(fmt.get("duration") or 0),
        codec=stream.get("codec_name", ""),
        sample_rate=int(stream.get("sample_rate") or 0),
        bits=bits,
        kbps=int(stream.get("bit_rate") or fmt.get("bit_rate") or 0) / 1000,
    )


def to_wav(source: Path, target: Path, bits: int) -> bool:
    """Convierte FLAC o AIFF a WAV sin pérdida, con los mismos bits y frecuencia."""
    result = proc.run(
        [
            require_program("ffmpeg"),
            "-v",
            "error",
            "-y",
            "-i",
            source,
            "-map",
            "0:a:0",
            "-map_metadata",
            "0",
            "-c:a",
            _PCM_CODEC.get(bits, "pcm_s24le"),
            target,
        ],
        timeout=600,
    )
    return result.returncode == 0 and target.exists()
