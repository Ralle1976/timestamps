"""
Deutscher TTS-Synthesizer & Timing-Generator fuer die Video-Regie-Pipeline.

Unterstuetzte Backends (Kaskade im Modus `auto`):
1. `prebuilt`: Vorproduzierte Studio-WAVs (z. B. ueber MCP `voice-music-studio`
   `vm_gemini_tts` mit `gemini-3.8-flash-tts`, Stimme `Orus`).
2. `gemini`: Live-Synthese ueber Google GenAI Interactions API
   (`gemini-3.8-flash-tts`) via `GEMINI_API_KEY`.
3. `edge`: `python -m edge_tts` (`de-DE-ChristophNeural`, `--rate=-3%`) als
   kostenfreier Online-Fallback.
4. `silent`: Deterministische Offline-Fallback-Spur (Lesetempo 14,5 Zeichen/s
   + dezenter Schritt-Signalton) fuer Offline-CI und Unit-Tests.

Erzeugt je Step normierte 48-kHz-Stereo-WAVs, mischt `narration.wav`
(EBU R128 `loudnorm`) und schreibt `audio_timing.json` inkl. exakter
Step- und Wort-Zeitstempel.
"""
from __future__ import annotations

import argparse
import base64
import json
import math
import os
import re
import struct
import subprocess
import sys
import wave
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

PIPELINE_DIR = Path(__file__).resolve().parent
if str(PIPELINE_DIR) not in sys.path:
    sys.path.insert(0, str(PIPELINE_DIR))

from ffmpeg_util import run_ffmpeg
from scenarios_manifest import get_scenario

SAMPLE_RATE = 48000
CHANNELS = 2
LEAD_IN_SEC = 1.0
STEP_GAP_SEC = 0.55
TAIL_SEC = 1.2
FALLBACK_CHARS_PER_SEC = 14.5


def wav_duration_sec(wav_path: Path) -> float:
    """Liest die exakte Dauer einer PCM-WAV-Datei in Sekunden."""
    with wave.open(str(wav_path), "rb") as wf:
        frames = wf.getnframes()
        rate = wf.getframerate()
        return frames / float(rate or SAMPLE_RATE)


def _detect_speech_bounds(wav_path: Path, threshold_ratio: float = 0.03) -> Tuple[float, float]:
    """Ermittelt Beginn und Ende der aktiven Sprache im WAV per RMS-Fenster (10 ms)."""
    with wave.open(str(wav_path), "rb") as wf:
        rate = wf.getframerate()
        channels = wf.getnchannels()
        sampwidth = wf.getsampwidth()
        raw = wf.readframes(wf.getnframes())

    if sampwidth != 2 or not raw:
        dur = wav_duration_sec(wav_path)
        return 0.0, dur

    sample_count = len(raw) // 2
    samples = struct.unpack(f"<{sample_count}h", raw)
    step = max(1, (rate // 100) * channels)
    rms_values: List[float] = []
    for idx in range(0, sample_count, step):
        chunk = samples[idx : idx + step]
        if not chunk:
            continue
        sq = sum(s * s for s in chunk) / float(len(chunk))
        rms_values.append(math.sqrt(sq))

    if not rms_values:
        dur = wav_duration_sec(wav_path)
        return 0.0, dur

    peak = max(rms_values)
    if peak <= 1.0:
        dur = wav_duration_sec(wav_path)
        return 0.0, dur

    thresh = peak * threshold_ratio
    active = [i for i, val in enumerate(rms_values) if val >= thresh]
    if not active:
        dur = wav_duration_sec(wav_path)
        return 0.0, dur

    start = max(0.0, active[0] * 0.01 - 0.04)
    end = min(wav_duration_sec(wav_path), (active[-1] + 1) * 0.01 + 0.08)
    return round(start, 3), round(max(start + 0.1, end), 3)


def estimate_word_timings(
    text: str,
    step_start_sec: float,
    speech_offset_sec: float,
    speech_end_sec: float,
) -> List[Dict[str, Any]]:
    """
    Ordnet jedem gesprochenen Wort anhand von Silben-/Zeichengewicht und
    Satzzeichenpausen ein Zeitfenster im finalen Video zu.
    """
    tokens = [tok for tok in re.split(r"\s+", text.strip()) if tok]
    if not tokens:
        return []

    weights: List[float] = []
    for tok in tokens:
        clean = re.sub(r"[^\wäöüÄÖÜß-]", "", tok)
        base = max(1.8, float(len(clean)) + 1.2)
        if tok.endswith((",", ";", ":")):
            base += 2.6
        elif tok.endswith((".", "!", "?")):
            base += 4.2
        weights.append(base)

    total_weight = sum(weights) or 1.0
    speech_span = max(0.25, speech_end_sec - speech_offset_sec)
    cursor = step_start_sec + speech_offset_sec
    timings: List[Dict[str, Any]] = []
    for tok, w in zip(tokens, weights):
        dur = speech_span * (w / total_weight)
        timings.append(
            {
                "word": tok,
                "startSec": round(cursor, 3),
                "endSec": round(cursor + dur, 3),
            }
        )
        cursor += dur
    return timings


def _normalize_to_48k_stereo_wav(src_audio: Path, dest_wav: Path) -> None:
    """Konvertiert beliebige Audioquelle (24kHz WAV/MP3) verlustfrei zu 48kHz Stereo WAV."""
    dest_wav.parent.mkdir(parents=True, exist_ok=True)
    run_ffmpeg(
        [
            "-i",
            str(src_audio),
            "-ar",
            str(SAMPLE_RATE),
            "-ac",
            str(CHANNELS),
            "-c:a",
            "pcm_s16le",
            str(dest_wav),
        ]
    )


def _synth_gemini_api(
    text: str,
    dest_raw_wav: Path,
    *,
    voice: str = "Orus",
    style: str = "ruhig, klar, freundlich, wie ein professioneller deutscher Software-Erklaerer",
    model: str = "gemini-3.8-flash-tts",
) -> bool:
    """Synthetisiert einen Step ueber `google.genai` Interactions API, falls GEMINI_API_KEY gesetzt ist."""
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        return False
    try:
        from google import genai  # type: ignore
    except Exception:
        return False

    client = genai.Client(api_key=api_key)
    interaction = client.interactions.create(
        model=model,
        input=[
            {
                "type": "text",
                "text": text,
                "annotations": [
                    {
                        "type": "speech_metadata",
                        "speaker": "Erklaerer",
                        "style": style,
                    }
                ],
            }
        ],
        response_modalities=["audio"],
        generation_config={
            "speech_config": {
                "voice_config": {
                    "prebuilt_voice_config": {"voice_name": voice}
                }
            }
        },
        store=False,
    )
    audio_obj = getattr(interaction, "output_audio", None)
    if audio_obj is None or not getattr(audio_obj, "data", None):
        return False
    dest_raw_wav.parent.mkdir(parents=True, exist_ok=True)
    raw_bytes = (
        base64.b64decode(audio_obj.data)
        if isinstance(audio_obj.data, str)
        else bytes(audio_obj.data)
    )
    dest_raw_wav.write_bytes(raw_bytes)
    return True


def _synth_edge_tts(
    text: str,
    dest_mp3: Path,
    *,
    voice: str = "de-DE-ChristophNeural",
    rate: str = "-3%",
) -> bool:
    """Fallback ueber python -m edge_tts."""
    try:
        proc = subprocess.run(
            [
                sys.executable,
                "-m",
                "edge_tts",
                "--voice",
                voice,
                f"--rate={rate}",
                "--text",
                text,
                "--write-media",
                str(dest_mp3),
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=45,
            check=False,
        )
        return proc.returncode == 0 and dest_mp3.exists() and dest_mp3.stat().st_size > 100
    except Exception:
        return False


def _synth_deterministic_fallback_wav(text: str, dest_wav: Path) -> None:
    """
    Erzeugt eine deterministische 48kHz-Stereo-WAV-Spur mit realistischer
    Sprechdauer und sanftem Schritt-Markerton (fuer Offline-CI/Tests).
    """
    duration = max(1.8, len(text.strip()) / FALLBACK_CHARS_PER_SEC + 0.45)
    total_frames = int(duration * SAMPLE_RATE)
    dest_wav.parent.mkdir(parents=True, exist_ok=True)

    frames = bytearray(total_frames * CHANNELS * 2)
    # Kurzer sanfter 528Hz/660Hz Hinweis-Klang auf den ersten 140 ms (-26 dB)
    chime_frames = min(total_frames, int(0.14 * SAMPLE_RATE))
    for i in range(chime_frames):
        t = i / float(SAMPLE_RATE)
        env = math.sin(math.pi * (i / float(chime_frames)))
        sample = int(900 * env * (0.65 * math.sin(2 * math.pi * 528 * t) + 0.35 * math.sin(2 * math.pi * 660 * t)))
        offset = i * 4
        struct.pack_into("<hh", frames, offset, sample, sample)

    with wave.open(str(dest_wav), "wb") as wf:
        wf.setnchannels(CHANNELS)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(bytes(frames))


def synthesize_scenario_audio(
    scenario_id: str,
    out_dir: Path,
    *,
    mode: str = "auto",
    prebuilt_dir: Optional[Path] = None,
    voice: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Synthetisiert alle Schritt-Audiodateien eines Szenarios, mischt `narration.wav`
    und schreibt `audio_timing.json`.
    """
    scenario = get_scenario(scenario_id)
    steps = scenario["steps"]
    voice_name = voice or scenario.get("voice") or "Orus"
    style = scenario.get("voiceStyle") or "ruhig, klar, freundlich"
    out_dir.mkdir(parents=True, exist_ok=True)
    raw_dir = out_dir / "_raw_tts"
    raw_dir.mkdir(parents=True, exist_ok=True)

    default_prebuilt = PIPELINE_DIR / "audio_cache" / scenario["id"]
    cache_dir = prebuilt_dir if prebuilt_dir is not None else default_prebuilt

    used_engines: List[str] = []
    step_files: List[Path] = []
    step_durations: List[float] = []
    speech_bounds: List[Tuple[float, float]] = []

    for idx, step in enumerate(steps, start=1):
        tag = f"step-{idx:02d}"
        norm_wav = out_dir / f"{tag}.wav"
        prebuilt_wav = cache_dir / f"{tag}.wav"
        text = step["narration"]

        chosen_engine: Optional[str] = None

        if mode in ("auto", "prebuilt") and prebuilt_wav.exists() and prebuilt_wav.stat().st_size > 1000:
            _normalize_to_48k_stereo_wav(prebuilt_wav, norm_wav)
            chosen_engine = "gemini-3.8-flash-tts (prebuilt)"
        elif mode == "prebuilt":
            raise FileNotFoundError(
                f"Prebuilt Gemini TTS WAV fehlt: {prebuilt_wav}. "
                "Nutze MCP `vm_gemini_tts` oder `--mode auto`."
            )

        if chosen_engine is None and mode in ("auto", "gemini"):
            raw_gemini = raw_dir / f"{tag}.gemini.wav"
            if _synth_gemini_api(text, raw_gemini, voice=voice_name, style=style):
                _normalize_to_48k_stereo_wav(raw_gemini, norm_wav)
                chosen_engine = f"gemini-3.8-flash-tts ({voice_name})"
            elif mode == "gemini":
                raise RuntimeError(
                    "Gemini TTS Live-Synthese fehlgeschlagen (GEMINI_API_KEY/google-genai pruefen)."
                )

        if chosen_engine is None and mode in ("auto", "edge"):
            raw_mp3 = raw_dir / f"{tag}.edge.mp3"
            if _synth_edge_tts(text, raw_mp3):
                _normalize_to_48k_stereo_wav(raw_mp3, norm_wav)
                chosen_engine = "edge-tts (de-DE-ChristophNeural)"
            elif mode == "edge":
                raise RuntimeError("edge-tts Synthese fehlgeschlagen.")

        if chosen_engine is None:
            _synth_deterministic_fallback_wav(text, norm_wav)
            chosen_engine = "offline-deterministic-fallback"

        used_engines.append(chosen_engine)
        dur = wav_duration_sec(norm_wav)
        sp_start, sp_end = _detect_speech_bounds(norm_wav)
        step_files.append(norm_wav)
        step_durations.append(dur)
        speech_bounds.append((sp_start, sp_end))

    cursor = LEAD_IN_SEC
    timing_steps: List[Dict[str, Any]] = []
    for step, wav_path, dur, (sp_start, sp_end) in zip(steps, step_files, step_durations, speech_bounds):
        start_sec = round(cursor, 3)
        end_sec = round(start_sec + dur + STEP_GAP_SEC, 3)
        word_timings = estimate_word_timings(step["narration"], start_sec, sp_start, sp_end)
        timing_steps.append(
            {
                "stepOrder": step["stepOrder"],
                "id": step["id"],
                "title": step["title"],
                "narration": step["narration"],
                "audioFile": wav_path.name,
                "startSec": start_sec,
                "endSec": end_sec,
                "audioDurationSec": round(dur, 3),
                "speechActiveStartSec": round(start_sec + sp_start, 3),
                "speechActiveEndSec": round(start_sec + sp_end, 3),
                "wordTimings": word_timings,
            }
        )
        cursor = end_sec

    total_duration = round(cursor + TAIL_SEC, 3)
    narration_wav = out_dir / "narration.wav"

    ffmpeg_inputs: List[str] = []
    delay_chains: List[str] = []
    mix_labels: List[str] = []
    for idx, (wav_path, st) in enumerate(zip(step_files, timing_steps)):
        ffmpeg_inputs.extend(["-i", str(wav_path)])
        delay_ms = int(round(st["startSec"] * 1000))
        delay_chains.append(
            f"[{idx}:a]aresample={SAMPLE_RATE},aformat=sample_fmts=fltp:channel_layouts=stereo,"
            f"adelay={delay_ms}|{delay_ms}[a{idx}]"
        )
        mix_labels.append(f"[a{idx}]")

    is_silent = all(eng.startswith("offline") for eng in used_engines)
    post_filter = "apad=whole_dur=" + f"{total_duration:.3f}"
    if not is_silent:
        post_filter = f"loudnorm=I=-16:TP=-1.5:LRA=11,{post_filter}"

    filter_complex = (
        f"{';'.join(delay_chains)};"
        f"{''.join(mix_labels)}amix=inputs={len(step_files)}:normalize=0:dropout_transition=0,"
        f"{post_filter}[out]"
    )
    run_ffmpeg(
        [
            *ffmpeg_inputs,
            "-filter_complex",
            filter_complex,
            "-map",
            "[out]",
            "-ar",
            str(SAMPLE_RATE),
            "-ac",
            str(CHANNELS),
            "-t",
            f"{total_duration:.3f}",
            str(narration_wav),
        ]
    )

    manifest_out = {
        "scenarioId": scenario["id"],
        "title": scenario["title"],
        "engine": used_engines[0] if len(set(used_engines)) == 1 else ", ".join(used_engines),
        "voice": voice_name,
        "sampleRate": SAMPLE_RATE,
        "channels": CHANNELS,
        "leadInSec": LEAD_IN_SEC,
        "stepGapSec": STEP_GAP_SEC,
        "tailSec": TAIL_SEC,
        "totalDurationSec": total_duration,
        "narrationFile": str(narration_wav),
        "steps": timing_steps,
    }
    timing_json = out_dir / "audio_timing.json"
    timing_json.write_text(json.dumps(manifest_out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return manifest_out


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Deutscher Gemini-TTS & Timing-Generator.")
    parser.add_argument("--scenario", required=True, help="Szenario-ID aus scenarios_manifest.json")
    parser.add_argument("--out-dir", required=True, help="Zielverzeichnis fuer Audio + audio_timing.json")
    parser.add_argument(
        "--mode",
        choices=["auto", "prebuilt", "gemini", "edge", "silent"],
        default="auto",
        help="TTS-Backend (Standard: auto).",
    )
    parser.add_argument("--prebuilt-dir", type=str, default="", help="Optionales Verzeichnis mit step-NN.wav")
    parser.add_argument("--voice", type=str, default="", help="Stimme (Standard aus Manifest, z. B. Orus)")
    args = parser.parse_args(argv)

    prebuilt = Path(args.prebuilt_dir) if args.prebuilt_dir else None
    result = synthesize_scenario_audio(
        args.scenario,
        Path(args.out_dir),
        mode=args.mode,
        prebuilt_dir=prebuilt,
        voice=args.voice or None,
    )
    print(
        json.dumps(
            {
                "scenarioId": result["scenarioId"],
                "engine": result["engine"],
                "totalDurationSec": result["totalDurationSec"],
                "narrationFile": result["narrationFile"],
                "steps": len(result["steps"]),
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
