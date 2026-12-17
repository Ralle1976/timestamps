"""
Gemeinsamer FFmpeg-/Audio-Helfer fuer die Video-Regie-Pipeline.

Findet `ffmpeg` entweder ueber `FFMPEG_BIN`, das System-`PATH` oder das in
Python 3.12 gebundelte `imageio_ffmpeg`-Binary (kein harter System-PATH noetig).
"""
from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path
from typing import Sequence


def resolve_ffmpeg() -> str:
    """Gibt den ausfuehrbaren Pfad zur `ffmpeg`-Binary zurueck."""
    env_bin = os.environ.get("FFMPEG_BIN", "").strip()
    if env_bin and Path(env_bin).exists():
        return env_bin

    path_bin = shutil.which("ffmpeg")
    if path_bin:
        return path_bin

    try:
        import imageio_ffmpeg  # type: ignore

        bundled = imageio_ffmpeg.get_ffmpeg_exe()
        if bundled and Path(bundled).exists():
            return bundled
    except Exception:
        pass

    raise FileNotFoundError(
        "Keine ffmpeg-Binary gefunden (weder FFMPEG_BIN noch PATH noch imageio_ffmpeg)."
    )


def run_ffmpeg(args: Sequence[str], *, check: bool = True) -> subprocess.CompletedProcess[str]:
    """Fuehrt ffmpeg ohne Shell-Wrapper und ohne Konsolen-Spam aus."""
    ffmpeg_bin = resolve_ffmpeg()
    cmd = [ffmpeg_bin, "-hide_banner", "-loglevel", "error", "-y", *args]
    proc = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if check and proc.returncode != 0:
        raise RuntimeError(f"ffmpeg fehlgeschlagen ({' '.join(cmd[:6])}): {proc.stderr.strip()}")
    return proc
