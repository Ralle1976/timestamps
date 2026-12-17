#!/usr/bin/env python3
"""
End-to-End Orchestrator fuer die TimeStamps Video-Regie- & Focus-Zoom-Pipeline.

Fuehrt pro Szenario automatisch alle vier Stufen aus:
  1. `tts_synthesizer.py` -> deutsche TTS-Spur + `audio_timing.json`
  2. `record_focus_walkthrough.mjs` -> 1080p-Playwright-Capture + `timeline.json`
  3. `render_focus_zoom.py` -> 1080p->720p Smooth-Zoom + Callouts -> `.webm` (VP9/Opus)
  4. `verify_video_frames.py` -> Keyframe-Extraktion + Spotlight-/BBox-Verifikation
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

PIPELINE_DIR = Path(__file__).resolve().parent
if str(PIPELINE_DIR) not in sys.path:
    sys.path.insert(0, str(PIPELINE_DIR))

from render_focus_zoom import render_focus_video
from scenarios_manifest import list_scenarios, verify_seed_sync
from tts_synthesizer import synthesize_scenario_audio
from verify_video_frames import verify_rendered_video


def run_scenario_pipeline(
    scenario_id: str,
    *,
    work_root: Path,
    keyframes_dir: Path,
    tts_mode: str = "auto",
    prebuilt_root: Optional[Path] = None,
    omniparser_url: Optional[str] = None,
) -> Dict[str, Any]:
    """Fuehrt alle 4 Pipeline-Stufen fuer ein Szenario aus."""
    scenario_work = work_root / scenario_id
    scenario_work.mkdir(parents=True, exist_ok=True)
    prebuilt_dir = (prebuilt_root / scenario_id) if prebuilt_root else None

    audio_meta = synthesize_scenario_audio(
        scenario_id,
        scenario_work,
        mode=tts_mode,
        prebuilt_dir=prebuilt_dir,
    )
    timing_json = scenario_work / "audio_timing.json"

    recorder = PIPELINE_DIR / "record_focus_walkthrough.mjs"
    proc = subprocess.run(
        [
            "node",
            str(recorder),
            "--scenario",
            scenario_id,
            "--timing-json",
            str(timing_json),
            "--out-dir",
            str(scenario_work),
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(
            f"Playwright-Aufnahme fuer '{scenario_id}' fehlgeschlagen:\n{proc.stderr}\n{proc.stdout}"
        )

    timeline_json = scenario_work / "timeline.json"
    render_meta = render_focus_video(timeline_json)
    meta_json = scenario_work / "render_meta.json"
    verify_report = verify_rendered_video(
        meta_json,
        keyframes_dir,
        omniparser_url=omniparser_url,
    )
    if not verify_report["ok"]:
        raise RuntimeError(
            f"Keyframe-Verifikation fuer '{scenario_id}' fehlgeschlagen: {verify_report['failures']}"
        )

    return {
        "scenarioId": scenario_id,
        "ttsEngine": audio_meta["engine"],
        "outputVideoPath": render_meta["outputVideoPath"],
        "outputSizeBytes": render_meta["outputSizeBytes"],
        "totalDurationSec": render_meta["totalDurationSec"],
        "verifyReport": verify_report,
    }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="TimeStamps Focus-Zoom Video-Pipeline Runner.")
    parser.add_argument("--scenario", action="append", help="Szenario-ID (mehrfach moeglich) oder 'all'")
    parser.add_argument("--work-dir", required=True, help="Arbeitsverzeichnis fuer Master/Audio/Timelines")
    parser.add_argument("--keyframes-dir", required=True, help="Zielverzeichnis fuer Keyframes + Verify-Reports")
    parser.add_argument("--tts-mode", choices=["auto", "prebuilt", "gemini", "edge", "silent"], default="auto")
    parser.add_argument("--prebuilt-dir", default="", help="Wurzelverzeichnis fuer prebuilt WAVs (<dir>/<scenario>/step-NN.wav)")
    parser.add_argument("--omniparser-url", default=os.environ.get("OMNIPARSER_URL", ""))
    args = parser.parse_args(argv)

    sync = verify_seed_sync()
    if not sync["ok"]:
        print(json.dumps(sync, ensure_ascii=False, indent=2), file=sys.stderr)
        return 1

    targets = args.scenario or ["planer-wochenplan", "planer-serien-phasen"]
    if "all" in targets:
        targets = [s["id"] for s in list_scenarios()]

    results = []
    for sid in targets:
        res = run_scenario_pipeline(
            sid,
            work_root=Path(args.work_dir),
            keyframes_dir=Path(args.keyframes_dir),
            tts_mode=args.tts_mode,
            prebuilt_root=Path(args.prebuilt_dir) if args.prebuilt_dir else None,
            omniparser_url=args.omniparser_url.strip() or None,
        )
        results.append(res)

    print(json.dumps({"ok": True, "results": results}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
