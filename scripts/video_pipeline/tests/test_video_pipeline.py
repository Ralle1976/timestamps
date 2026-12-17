"""
Unit- & Integrations-Tests fuer die Video-Regie- & Focus-Zoom-Pipeline.
Laufen vollstaendig offline (deterministischer TTS-Fallback + PIL/FFmpeg-Check).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw

PIPELINE_DIR = Path(__file__).resolve().parent.parent
if str(PIPELINE_DIR) not in sys.path:
    sys.path.insert(0, str(PIPELINE_DIR))

from ffmpeg_util import resolve_ffmpeg
from render_focus_zoom import (
    build_camera_crop_expressions,
    project_box,
    render_step_callout_overlay,
)
from scenarios_manifest import get_scenario, list_scenarios, verify_seed_sync
from tts_synthesizer import estimate_word_timings, synthesize_scenario_audio
from verify_video_frames import inspect_frame_pixels, _rect_intersection_area


def test_manifest_sync_with_help_scenarios_seed() -> None:
    report = verify_seed_sync()
    assert report["ok"], f"Seed-Sync fehlgeschlagen: {report['errors']}"
    assert report["scenarioCount"] >= 5
    ids = {sc["id"] for sc in list_scenarios()}
    assert {
        "planer-wochenplan",
        "planer-serien-phasen",
        "ersatz-assistent",
        "mitarbeiter-stempeln",
        "schichten-auswertung",
    }.issubset(ids)


def test_ffmpeg_binary_available() -> None:
    ff = Path(resolve_ffmpeg())
    assert ff.exists()


def test_tts_deterministic_fallback_and_word_timings(tmp_path: Path) -> None:
    out_dir = tmp_path / "audio"
    res = synthesize_scenario_audio("planer-wochenplan", out_dir, mode="silent")
    assert Path(res["narrationFile"]).exists()
    assert res["totalDurationSec"] > 10.0
    assert len(res["steps"]) == 4

    for st in res["steps"]:
        assert st["endSec"] > st["startSec"]
        assert len(st["wordTimings"]) >= 5
        assert st["wordTimings"][0]["startSec"] >= st["startSec"]
        assert st["wordTimings"][-1]["endSec"] <= st["endSec"]

    words = estimate_word_timings("Woche, Monat oder Quartal.", 1.0, 0.1, 2.5)
    assert [w["word"] for w in words] == ["Woche,", "Monat", "oder", "Quartal."]
    assert words[0]["startSec"] == 1.1


def test_projection_and_non_overlapping_callout(tmp_path: Path) -> None:
    bbox_1080 = {"x": 1680, "y": 500, "width": 80, "height": 44}
    crop_1080 = {"x": 960, "y": 250, "w": 960, "h": 540}
    proj = project_box(bbox_1080, crop_1080)
    assert 0 <= proj["x"] < 1280
    assert 0 <= proj["y"] < 720
    assert proj["width"] > 80  # Vergroessert in 720p

    overlay_png = tmp_path / "callout.png"
    callout_rect = render_step_callout_overlay(
        overlay_png,
        scenario_title=get_scenario("planer-wochenplan")["title"],
        step_order=4,
        total_steps=4,
        step_title="Live-Konflikte prüfen",
        narration="Die Aktionsleiste prüft Konflikte vor dem Bestätigen.",
        projected_bbox=proj,
    )
    assert overlay_png.exists()
    assert _rect_intersection_area(proj, callout_rect) == 0


def test_camera_crop_expression_and_pixel_verifier(tmp_path: Path) -> None:
    steps = [
        {
            "startSec": 1.0,
            "endSec": 5.0,
            "cropRect": {"x": 100, "y": 50, "w": 960, "h": 540},
        },
        {
            "startSec": 5.0,
            "endSec": 9.0,
            "cropRect": {"x": 640, "y": 300, "w": 1280, "h": 720},
        },
    ]
    exprs = build_camera_crop_expressions(steps, 10.0)
    assert "between(t," in exprs["w"]
    assert "pow(" in exprs["x"]

    # Synthetisiertes 720p-Pruefbild mit Button + orangefarbenem Spotlight-Ring
    frame = Image.new("RGB", (1280, 720), (241, 245, 249))
    draw = ImageDraw.Draw(frame)
    btn = {"x": 500, "y": 240, "width": 160, "height": 58}
    draw.rounded_rectangle(
        [btn["x"] - 8, btn["y"] - 8, btn["x"] + btn["width"] + 8, btn["y"] + btn["height"] + 8],
        radius=12,
        outline=(234, 88, 12),
        width=4,
    )
    draw.rounded_rectangle(
        [btn["x"], btn["y"], btn["x"] + btn["width"], btn["y"] + btn["height"]],
        radius=8,
        fill=(194, 65, 12),
    )
    draw.rectangle([btn["x"] + 24, btn["y"] + 18, btn["x"] + 136, btn["y"] + 38], fill=(255, 255, 255))
    frame_path = tmp_path / "kf.png"
    frame.save(frame_path)

    metrics = inspect_frame_pixels(frame_path, btn)
    assert metrics["insideFrameRatio"] == 1.0
    assert metrics["ringOrangePixels"] >= 400
    assert metrics["targetLumaStd"] > 20.0
