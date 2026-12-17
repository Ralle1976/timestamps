#!/usr/bin/env python3
"""
1080p -> 720p Focus-Zoom & Callout-Renderer (FFmpeg VP9 + Opus).

Liest `timeline.json` (aus `record_focus_walkthrough.mjs`) und `audio_timing.json`
(aus `tts_synthesizer.py`), ermittelt den frame-exakten t=0-Ursprung ueber das
#FF00FF-Sync-Beacon in `master_1080p.webm`, interpoliert die 16:9-Kamera weich
(Smoothstep-Crop + Lanczos-Scale auf 1280x720) auf die jeweilige `bbox`,
kompositiert hochaufloesende deutsche Schritt-/Untertitel-Callouts (die das
Zielelement niemals verdecken) und muxed die deutsche Gemini-TTS-Audiospur als
`.webm` (`libvpx-vp9` + `libopus`) nach `frontend/public/videos/`.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from PIL import Image, ImageDraw, ImageFont

PIPELINE_DIR = Path(__file__).resolve().parent
REPO_ROOT = PIPELINE_DIR.parent.parent.parent
if str(PIPELINE_DIR) not in sys.path:
    sys.path.insert(0, str(PIPELINE_DIR))

from ffmpeg_util import resolve_ffmpeg, run_ffmpeg

TARGET_W = 1280
TARGET_H = 720
FPS = 25


def _load_font(bold: bool = False, size: int = 20) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = (
        [
            Path(r"C:\Windows\Fonts\segoeuib.ttf"),
            Path(r"C:\Windows\Fonts\arialbd.ttf"),
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
        ]
        if bold
        else [
            Path(r"C:\Windows\Fonts\segoeui.ttf"),
            Path(r"C:\Windows\Fonts\arial.ttf"),
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        ]
    )
    for path in candidates:
        if path.exists():
            return ImageFont.truetype(str(path), size=size)
    return ImageFont.load_default()


def detect_sync_offset_sec(master_video: Path, max_scan_sec: float = 15.0) -> float:
    """
    Sucht in den ersten `max_scan_sec` Sekunden bei 25 fps das Ende des
    #FF00FF Sync-Beacons oben links -> exakter t=0-Ursprung (immun gegen
    einmaliges Lade-Flimmern vor der Stabilisierung).
    """
    ffmpeg_bin = resolve_ffmpeg()
    cmd = [
        ffmpeg_bin,
        "-hide_banner",
        "-loglevel",
        "error",
        "-t",
        f"{max_scan_sec:.2f}",
        "-i",
        str(master_video),
        "-vf",
        f"fps={FPS},crop=24:24:0:0",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "pipe:1",
    ]
    proc = subprocess.run(cmd, capture_output=True, check=False)
    if proc.returncode != 0:
        raise RuntimeError(f"Sync-Beacon-Scan fehlgeschlagen: {proc.stderr.decode('utf-8', 'replace')}")

    frame_bytes = 24 * 24 * 3
    raw = proc.stdout
    total_frames = len(raw) // frame_bytes
    flags: List[bool] = []
    for idx in range(total_frames):
        chunk = raw[idx * frame_bytes : (idx + 1) * frame_bytes]
        r_sum = g_sum = b_sum = count = 0
        for py in range(6, 18):
            for px in range(6, 18):
                off = (py * 24 + px) * 3
                r_sum += chunk[off]
                g_sum += chunk[off + 1]
                b_sum += chunk[off + 2]
                count += 1
        flags.append((r_sum / count) > 195 and (g_sum / count) < 65 and (b_sum / count) > 195)

    # Letztes Magenta-Frame suchen, dem mindestens 8 Nicht-Magenta-Frames folgen
    for idx in range(len(flags) - 9, -1, -1):
        if flags[idx] and not any(flags[idx + 1 : idx + 9]):
            return round((idx + 1) / float(FPS), 3)

    raise RuntimeError(
        "Sync-Beacon (#FF00FF oben links) im 1080p-Master nicht gefunden oder nie geloescht."
    )


def project_box(
    box: Dict[str, float],
    crop: Dict[str, float],
    out_w: int = TARGET_W,
    out_h: int = TARGET_H,
) -> Dict[str, int]:
    """Projiziert eine 1080p-Bounding-Box exakt durch das Crop-Fenster auf 1280x720."""
    sx = out_w / float(crop["w"])
    sy = out_h / float(crop["h"])
    return {
        "x": int(round((box["x"] - crop["x"]) * sx)),
        "y": int(round((box["y"] - crop["y"]) * sy)),
        "width": int(round(box["width"] * sx)),
        "height": int(round(box["height"] * sy)),
    }


def _wrap_text(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.ImageFont, max_width: int) -> List[str]:
    words = text.split()
    lines: List[str] = []
    cur = ""
    for w in words:
        cand = f"{cur} {w}".strip()
        bbox = draw.textbbox((0, 0), cand, font=font)
        if bbox[2] - bbox[0] <= max_width or not cur:
            cur = cand
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def render_step_callout_overlay(
    out_png: Path,
    *,
    scenario_title: str,
    step_order: int,
    total_steps: int,
    step_title: str,
    narration: str,
    projected_bbox: Dict[str, int],
) -> Dict[str, int]:
    """
    Erzeugt ein transparentes 1280x720-Overlay mit Schritt-Badge und deutscher
    Untertitel-Karte, automatisch so platziert, dass `projected_bbox` frei bleibt.
    """
    img = Image.new("RGBA", (TARGET_W, TARGET_H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    font_badge = _load_font(bold=True, size=16)
    font_title = _load_font(bold=True, size=19)
    font_body = _load_font(bold=False, size=20)

    # Ziel-Box-Vertikalzentrum bestimmen -> Callout gegenueber platzieren
    target_cy = projected_bbox["y"] + projected_bbox["height"] / 2.0
    place_caption_at_top = target_cy > TARGET_H * 0.58

    # Kompaktes Schritt-Pill (oben links oder unten links je nach Zielposition)
    pill_text = f"SCHRITT {step_order}/{total_steps} · {step_title}"
    pill_box = draw.textbbox((0, 0), pill_text, font=font_badge)
    pill_w = min(TARGET_W - 48, (pill_box[2] - pill_box[0]) + 42)
    pill_h = 36
    pill_x = 24
    pill_y = TARGET_H - pill_h - 18 if place_caption_at_top else 16

    # Falls Pill oben links selbst mit target kollidiert, nach rechts schieben
    if (
        not place_caption_at_top
        and projected_bbox["y"] < 70
        and projected_bbox["x"] < pill_x + pill_w + 20
    ):
        pill_x = max(24, TARGET_W - pill_w - 24)

    draw.rounded_rectangle(
        [pill_x, pill_y, pill_x + pill_w, pill_y + pill_h],
        radius=10,
        fill=(15, 23, 42, 232),
        outline=(234, 88, 12, 255),
        width=2,
    )
    draw.ellipse([pill_x + 12, pill_y + 12, pill_x + 24, pill_y + 24], fill=(234, 88, 12, 255))
    draw.text((pill_x + 32, pill_y + 8), pill_text, font=font_badge, fill=(255, 255, 255, 255))

    # Haupt-Erklaerkarte (unten bzw. oben, damit Button/Ziel immer frei bleibt)
    card_w = 1060
    card_x = (TARGET_W - card_w) // 2
    lines = _wrap_text(draw, narration, font_body, card_w - 44)
    line_h = 28
    card_h = 22 + len(lines) * line_h
    card_y = 20 if place_caption_at_top else TARGET_H - card_h - 18

    draw.rounded_rectangle(
        [card_x, card_y, card_x + card_w, card_y + card_h],
        radius=14,
        fill=(15, 23, 42, 232),
        outline=(234, 88, 12, 230),
        width=2,
    )
    # Orange Akzent-Balken links in der Erklaerkarte
    draw.rounded_rectangle(
        [card_x + 8, card_y + 10, card_x + 14, card_y + card_h - 10],
        radius=3,
        fill=(234, 88, 12, 255),
    )
    ty = card_y + 11
    for line in lines:
        draw.text((card_x + 26, ty), line, font=font_body, fill=(248, 250, 252, 255))
        ty += line_h

    # Dezentes Szenario-Wasserzeichen in freier Ecke
    wm_text = scenario_title.split(":")[0].strip()
    wm_box = draw.textbbox((0, 0), wm_text, font=font_title)
    wm_w = wm_box[2] - wm_box[0]
    wm_x = TARGET_W - wm_w - 24
    wm_y = TARGET_H - 42 if place_caption_at_top else 18
    if abs(wm_y - pill_y) < 40 and wm_x < pill_x + pill_w + 16:
        wm_x = 24
    else:
        draw.rounded_rectangle(
            [wm_x - 12, wm_y - 4, wm_x + wm_w + 12, wm_y + 26],
            radius=8,
            fill=(15, 23, 42, 185),
        )
        draw.text((wm_x, wm_y), wm_text, font=font_title, fill=(255, 237, 213, 255))

    out_png.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_png)
    return {"x": card_x, "y": card_y, "width": card_w, "height": card_h}


def _build_piecewise_expr(segments: List[Tuple[float, float, float, float]], default_val: float) -> str:
    """
    Erzeugt einen verschachtelten FFmpeg-Ausdruck ueber (t_start, t_end, val_start, val_end)
    mit Smoothstep-Uebergaengen `p*p*(3-2*p)` fuer butterweiche Kamerafahrten.
    """
    expr = f"{default_val:.2f}"
    for t0, t1, v0, v1 in reversed(segments):
        dt = max(0.01, t1 - t0)
        if abs(v1 - v0) < 0.01:
            seg_expr = f"{v0:.2f}"
        else:
            p = f"clip((t-{t0:.3f})/{dt:.3f},0,1)"
            # Smoothstep: p^2 * (3 - 2*p)
            seg_expr = f"({v0:.2f}+({v1 - v0:.2f})*(pow({p},2)*(3-2*{p})))"
        expr = f"if(between(t,{t0:.3f},{t1:.3f}),{seg_expr},{expr})"
    return expr


def build_camera_segments(
    steps: List[Dict[str, Any]],
    total_duration: float,
    master_w: int = 1920,
    master_h: int = 1080,
) -> List[Tuple[float, float, Dict[str, float], Dict[str, float]]]:
    """Erstellt glatte Kamerafahrt-Segmente (t0, t1, rect0, rect1) ueber das gesamte Video."""
    overview = {"x": 0.0, "y": 0.0, "w": float(master_w), "h": float(master_h)}
    keyframes: List[Tuple[float, float, Dict[str, float], Dict[str, float]]] = []

    prev_rect = overview
    trans_sec = 0.65

    for idx, st in enumerate(steps):
        s = float(st["startSec"])
        e = float(st["endSec"])
        c = {k: float(st["cropRect"][k]) for k in ("x", "y", "w", "h")}
        in_start = max(0.0, s - 0.35) if idx == 0 else max(float(steps[idx - 1]["endSec"]) - 0.25, s - 0.35)
        in_end = min(e - 0.2, in_start + trans_sec)

        if idx == 0 and in_start > 0.0:
            keyframes.append((0.0, in_start, overview, overview))
        keyframes.append((in_start, in_end, prev_rect, c))

        next_s = float(steps[idx + 1]["startSec"]) if idx + 1 < len(steps) else total_duration
        first_click = next(
            (a for a in st.get("actions", []) if a.get("type") == "click"),
            None,
        )
        if st.get("measureBeforeAction") and first_click is not None:
            click_start = float(first_click.get("startedAtSec") or (float(first_click["completedAtSec"]) - 0.95))
            if click_start < e - 0.35:
                # Direkt beim schliessenden Dialog-/Bestaetigungs-Klick weich in die Vollansicht zurueckzoomen
                release_start = max(in_end, click_start - 0.1)
                release_end = min(e, release_start + 0.65)
                keyframes.append((in_end, release_start, c, c))
                keyframes.append((release_start, release_end, c, overview))
                hold_end = max(release_end, min(e, next_s - 0.35) if idx + 1 < len(steps) else e)
                keyframes.append((release_end, hold_end, overview, overview))
                prev_rect = overview
                continue
        hold_end = max(in_end, min(e, next_s - 0.35) if idx + 1 < len(steps) else e)
        keyframes.append((in_end, hold_end, c, c))
        prev_rect = c

    # Sanftes Herauszoomen auf die Vollansicht am Videoende
    last_hold_end = keyframes[-1][1]
    out_end = min(total_duration, last_hold_end + 0.75)
    if out_end > last_hold_end:
        keyframes.append((last_hold_end, out_end, prev_rect, overview))
    if out_end < total_duration:
        keyframes.append((out_end, total_duration + 0.5, overview, overview))
    return keyframes


def eval_camera_rect(
    segments: List[Tuple[float, float, Dict[str, float], Dict[str, float]]],
    t: float,
    master_w: int = 1920,
    master_h: int = 1080,
) -> Tuple[float, float, float, float]:
    """Wertet die Smoothstep-Kameraposition (x, y, w, h) zu Zeitpunkt `t` exakt subpixelgenau aus."""
    for t0, t1, r0, r1 in segments:
        if t0 <= t <= t1:
            dt = max(1e-6, t1 - t0)
            p = max(0.0, min(1.0, (t - t0) / dt))
            s = p * p * (3.0 - 2.0 * p)
            w = r0["w"] + (r1["w"] - r0["w"]) * s
            h = r0["h"] + (r1["h"] - r0["h"]) * s
            x = max(0.0, min(float(master_w) - w, r0["x"] + (r1["x"] - r0["x"]) * s))
            y = max(0.0, min(float(master_h) - h, r0["y"] + (r1["y"] - r0["y"]) * s))
            return x, y, w, h
    return 0.0, 0.0, float(master_w), float(master_h)


def build_camera_crop_expressions(
    steps: List[Dict[str, Any]],
    total_duration: float,
    master_w: int = 1920,
    master_h: int = 1080,
) -> Dict[str, str]:
    """Erstellt glatte per-Frame Crop-Ausdruecke (x, y, w, h) fuer alle Schritte."""
    keyframes = build_camera_segments(steps, total_duration, master_w, master_h)
    seg_x = [(a, b, r0["x"], r1["x"]) for a, b, r0, r1 in keyframes]
    seg_y = [(a, b, r0["y"], r1["y"]) for a, b, r0, r1 in keyframes]
    seg_w = [(a, b, r0["w"], r1["w"]) for a, b, r0, r1 in keyframes]
    seg_h = [(a, b, r0["h"], r1["h"]) for a, b, r0, r1 in keyframes]

    return {
        "x": f"clip(round({_build_piecewise_expr(seg_x, 0.0)}),0,{master_w}-ow)",
        "y": f"clip(round({_build_piecewise_expr(seg_y, 0.0)}),0,{master_h}-oh)",
        "w": f"round({_build_piecewise_expr(seg_w, float(master_w))})",
        "h": f"round({_build_piecewise_expr(seg_h, float(master_h))})",
    }


def _build_synced_narration(
    timeline: Dict[str, Any],
    render_dir: Path,
    fallback_wav: Path,
) -> Path:
    """
    Synchronisiert die einzelnen Step-Audiodateien exakt auf `actualStartSec + 0.15s`
    aus `timeline.json`, sodass Bild und Ton selbst bei CPU-Last exakt deckungsgleich sind.
    """
    audio_dir = Path(timeline["audioTimingPath"]).parent
    steps = timeline["steps"]
    total_duration = float(timeline["totalDurationSec"])
    step_wavs = [audio_dir / st.get("audioFile", "") for st in steps]
    if not all(st.get("audioFile") and p.exists() for st, p in zip(steps, step_wavs)):
        return fallback_wav

    synced_wav = render_dir / "narration_synced.wav"
    ffmpeg_inputs: List[str] = []
    delay_chains: List[str] = []
    mix_labels: List[str] = []
    for idx, (wav_path, st) in enumerate(zip(step_wavs, steps)):
        ffmpeg_inputs.extend(["-i", str(wav_path)])
        start_s = float(st.get("actualStartSec", st["startSec"])) + 0.15
        delay_ms = max(0, int(round(start_s * 1000)))
        delay_chains.append(
            f"[{idx}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,"
            f"adelay={delay_ms}|{delay_ms}[a{idx}]"
        )
        mix_labels.append(f"[a{idx}]")

    filter_complex = (
        f"{';'.join(delay_chains)};"
        f"{''.join(mix_labels)}amix=inputs={len(step_wavs)}:normalize=0:dropout_transition=0,"
        f"loudnorm=I=-16:TP=-1.5:LRA=11,apad=whole_dur={total_duration:.3f}[out]"
    )
    run_ffmpeg(
        [
            *ffmpeg_inputs,
            "-filter_complex",
            filter_complex,
            "-map",
            "[out]",
            "-ar",
            "48000",
            "-ac",
            "2",
            "-t",
            f"{total_duration:.3f}",
            str(synced_wav),
        ]
    )
    return synced_wav


def render_focus_video(
    timeline_path: Path,
    *,
    output_override: Optional[Path] = None,
    work_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    """Rendert das finale 1280x720 VP9+Opus `.webm` samt Callouts und Verifikations-Metadaten."""
    timeline = json.loads(timeline_path.read_text(encoding="utf-8"))
    master_video = Path(timeline["masterVideoPath"])
    render_dir = work_dir if work_dir is not None else timeline_path.parent
    narration_wav = _build_synced_narration(timeline, render_dir, Path(timeline["narrationPath"]))
    out_path = (
        output_override
        if output_override is not None
        else (REPO_ROOT / timeline["outputFile"])
    )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    overlay_dir = render_dir / "_overlays"
    overlay_dir.mkdir(parents=True, exist_ok=True)

    sync_offset_sec = detect_sync_offset_sec(master_video)
    total_duration = float(timeline["totalDurationSec"])
    steps = timeline["steps"]

    # Callout-Overlays + Projektion je Step vorberechnen
    step_overlays: List[Tuple[Path, float, float]] = []
    projected_steps: List[Dict[str, Any]] = []
    for idx, st in enumerate(steps, start=1):
        proj_bbox = project_box(st["bbox"], st["cropRect"])
        proj_arrow_target = project_box(st["arrowTargetBox"], st["cropRect"])
        png_path = overlay_dir / f"callout-step-{idx:02d}.png"
        callout_rect = render_step_callout_overlay(
            png_path,
            scenario_title=timeline["title"],
            step_order=int(st["stepOrder"]),
            total_steps=len(steps),
            step_title=st["title"],
            narration=st["narration"],
            projected_bbox=proj_bbox,
        )
        s = float(st["startSec"])
        e = float(st["endSec"])
        step_overlays.append((png_path, s, e))

        # Keyframes: vor Klick (nach Zoom-In & kurzem Settling-Puffer, mit Spotlight & Pfeil) und vor/bei Aktion
        kf_in = round(min(e - 0.6, s + 1.35), 3)
        first_click = next(
            (a for a in st.get("actions", []) if a.get("type") == "click"),
            None,
        )
        if st.get("measureBeforeAction") and first_click is not None:
            click_start = float(first_click.get("startedAtSec") or (float(first_click["completedAtSec"]) - 0.95))
            kf_mid = round(max(kf_in + 0.35, min(e - 0.55, click_start - 0.35)), 3)
        else:
            kf_mid = round(max(kf_in + 0.4, e - 0.55), 3)
        projected_steps.append(
            {
                "stepOrder": st["stepOrder"],
                "id": st["id"],
                "title": st["title"],
                "bboxSelector": st["bboxSelector"],
                "startSec": s,
                "endSec": e,
                "keyframeTimesSec": [kf_in, kf_mid],
                "cropRect1080p": st["cropRect"],
                "projectedBbox720p": proj_bbox,
                "projectedArrowTarget720p": proj_arrow_target,
                "calloutRect720p": callout_rect,
            }
        )

    segments = build_camera_segments(steps, total_duration)
    loaded_overlays: List[Tuple[Image.Image, Image.Image, float, float]] = []
    for png_path, s, e in step_overlays:
        with Image.open(png_path) as raw_ov:
            rgba = raw_ov.convert("RGBA")
            ov_rgb = rgba.convert("RGB")
            ov_alpha = rgba.getchannel("A")
            loaded_overlays.append((ov_rgb, ov_alpha, s, e))

    # Subpixelgenaues 1080p->720p Smoothstep-Zoom- & Callout-Streaming via FFmpeg-Pipes:
    # stderr geht immer in Logdateien (niemals PIPE!), um Deadlocks unter Windows auszuschliessen.
    ffmpeg_bin = resolve_ffmpeg()
    dec_log = render_dir / "ffmpeg_decode.log"
    enc_log = render_dir / "ffmpeg_encode.log"
    decode_cmd = [
        ffmpeg_bin,
        "-hide_banner",
        "-loglevel",
        "error",
        "-i",
        str(master_video),
        "-vf",
        f"fps={FPS},trim=start={sync_offset_sec:.3f}:duration={total_duration:.3f},setpts=PTS-STARTPTS",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "pipe:1",
    ]
    encode_cmd = [
        ffmpeg_bin,
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        f"{TARGET_W}x{TARGET_H}",
        "-r",
        str(FPS),
        "-i",
        "pipe:0",
        "-i",
        str(narration_wav),
        "-t",
        f"{total_duration:.3f}",
        "-map",
        "0:v",
        "-map",
        "1:a",
        "-c:v",
        "libvpx-vp9",
        "-crf",
        "30",
        "-b:v",
        "0",
        "-row-mt",
        "1",
        "-deadline",
        "good",
        "-cpu-used",
        "5",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "libopus",
        "-b:a",
        "96k",
        "-ar",
        "48000",
        "-ac",
        "2",
        str(out_path),
    ]

    frame_bytes = 1920 * 1080 * 3
    frame_idx = 0

    def _read_exact(stream: Any, size: int) -> bytes:
        chunks: List[bytes] = []
        remaining = size
        while remaining > 0:
            part = stream.read(remaining)
            if not part:
                break
            chunks.append(part)
            remaining -= len(part)
        return b"".join(chunks)

    with dec_log.open("w", encoding="utf-8") as dec_err_f, enc_log.open("w", encoding="utf-8") as enc_err_f:
        dec_proc = subprocess.Popen(
            decode_cmd,
            stdout=subprocess.PIPE,
            stderr=dec_err_f,
            bufsize=frame_bytes * 2,
        )
        enc_proc = subprocess.Popen(
            encode_cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=enc_err_f,
            bufsize=(TARGET_W * TARGET_H * 3) * 2,
        )
        success = False
        try:
            assert dec_proc.stdout is not None and enc_proc.stdin is not None
            while True:
                buf = _read_exact(dec_proc.stdout, frame_bytes)
                if len(buf) < frame_bytes:
                    break
                if enc_proc.poll() is not None:
                    raise RuntimeError(f"Encoder vorzeitig beendet (rc={enc_proc.returncode}).")
                t = frame_idx / float(FPS)
                cx, cy, cw, ch = eval_camera_rect(segments, t, 1920, 1080)
                src_img = Image.frombytes("RGB", (1920, 1080), buf)
                zoomed = src_img.transform(
                    (TARGET_W, TARGET_H),
                    Image.Transform.EXTENT,
                    (cx, cy, cx + cw, cy + ch),
                    resample=Image.Resampling.BICUBIC,
                )
                active_ov = next(((ov_rgb, ov_alpha) for ov_rgb, ov_alpha, s, e in loaded_overlays if s <= t <= e), None)
                if active_ov is not None:
                    zoomed.paste(active_ov[0], (0, 0), active_ov[1])
                enc_proc.stdin.write(zoomed.tobytes())
                frame_idx += 1
                if frame_idx % 250 == 0:
                    print(f"[render_focus_zoom] {timeline['scenarioId']}: {frame_idx} frames ({t:.1f}s)", file=sys.stderr, flush=True)
            success = True
        finally:
            if dec_proc.stdout:
                dec_proc.stdout.close()
            if enc_proc.stdin:
                try:
                    enc_proc.stdin.close()
                except OSError:
                    pass
            if not success:
                if dec_proc.poll() is None:
                    dec_proc.terminate()
                if enc_proc.poll() is None:
                    enc_proc.terminate()
            dec_rc = dec_proc.wait()
            enc_rc = enc_proc.wait()
            for ov_rgb, ov_alpha, _, _ in loaded_overlays:
                ov_rgb.close()
                ov_alpha.close()

    if dec_rc != 0:
        raise RuntimeError(f"1080p-Decode fehlgeschlagen: {dec_log.read_text('utf-8', 'replace').strip()}")
    if enc_rc != 0:
        raise RuntimeError(f"720p-VP9-Encode fehlgeschlagen: {enc_log.read_text('utf-8', 'replace').strip()}")
    if frame_idx == 0:
        raise RuntimeError("Keine Videoframes aus master_1080p.webm dekodiert.")

    meta = {
        "scenarioId": timeline["scenarioId"],
        "outputVideoPath": str(out_path),
        "outputSizeBytes": out_path.stat().st_size,
        "resolution": {"width": TARGET_W, "height": TARGET_H},
        "fps": FPS,
        "syncOffsetSec": sync_offset_sec,
        "totalDurationSec": total_duration,
        "steps": projected_steps,
    }
    meta_path = render_dir / "render_meta.json"
    meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return meta


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="1080p -> 720p Focus-Zoom Video Renderer.")
    parser.add_argument("--timeline", required=True, help="Pfad zu timeline.json aus record_focus_walkthrough.mjs")
    parser.add_argument("--out", default="", help="Optionaler Zielpfad fuer .webm")
    args = parser.parse_args(argv)

    out_override = Path(args.out) if args.out else None
    meta = render_focus_video(Path(args.timeline), output_override=out_override)
    print(json.dumps(meta, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
