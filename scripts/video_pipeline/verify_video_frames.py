#!/usr/bin/env python3
"""
Keyframe-Extraktion & Focus-Zoom-Verifikator fuer fertige `.webm`-Videos.

Extrahiert je Step zwei native 1280x720-Keyframes aus dem finalen `.webm`
(vor/waehrend des Fokus-Holds) und prueft mathematisch & visuell:
1) Ziel-BBox liegt vollstaendig im 1280x720-Kamerabild und wird aktiv herangezoomt.
2) Callout-/Untertitel-Karte ueberlappt das Zielelement nicht.
3) Orangefarbener Spotlight-/Pfeil-Akzent (#EA580C) liegt direkt um `projectedBbox720p`.
4) Bildbereich besitzt scharfen Kontrast und Textur (kein leeres/kaputtes Frame).
5) Optional: OmniParser V2 HTTP-Check (z. B. NVME2M_1000 via `--omniparser-url`).
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from PIL import Image

PIPELINE_DIR = Path(__file__).resolve().parent
if str(PIPELINE_DIR) not in sys.path:
    sys.path.insert(0, str(PIPELINE_DIR))

from ffmpeg_util import run_ffmpeg


def _rect_intersection_area(a: Dict[str, int], b: Dict[str, int]) -> int:
    x1 = max(a["x"], b["x"])
    y1 = max(a["y"], b["y"])
    x2 = min(a["x"] + a["width"], b["x"] + b["width"])
    y2 = min(a["y"] + a["height"], b["y"] + b["height"])
    if x2 <= x1 or y2 <= y1:
        return 0
    return (x2 - x1) * (y2 - y1)


def _rect_iou(a: Dict[str, int], b: Dict[str, int]) -> float:
    inter = _rect_intersection_area(a, b)
    if inter <= 0:
        return 0.0
    union = (a["width"] * a["height"]) + (b["width"] * b["height"]) - inter
    return inter / float(max(1, union))


def _is_orange_accent(r: int, g: int, b: int) -> bool:
    """Erkennt den #EA580C / #C2410C Spotlight- & SVG-Pfeil-Farbton im gerenderten VP9-Frame."""
    return r >= 165 and 40 <= g <= 155 and b <= 75 and (r - b) >= 110


def inspect_frame_pixels(img_path: Path, bbox: Dict[str, int]) -> Dict[str, Any]:
    """Prueft Spotlight-Ring, Kontrast, Schaerfe und Rahmen-Abdeckung im 720p-Keyframe."""
    with Image.open(img_path) as im:
        rgb = im.convert("RGB")
        w, h = rgb.size
        px = rgb.load()

        # 1) Pruefen, wie stark `bbox` im 1280x720-Frame liegt
        frame_rect = {"x": 0, "y": 0, "width": w, "height": h}
        box_area = max(1, bbox["width"] * bbox["height"])
        inside_ratio = _rect_intersection_area(bbox, frame_rect) / float(box_area)

        # 2) Orangefarbenen Spotlight-Ring im 18px-Saum um `bbox` zaehlen
        pad = 18
        rx1 = max(0, bbox["x"] - pad)
        ry1 = max(0, bbox["y"] - pad)
        rx2 = min(w - 1, bbox["x"] + bbox["width"] + pad)
        ry2 = min(h - 1, bbox["y"] + bbox["height"] + pad)

        inner_x1 = bbox["x"] + 2
        inner_y1 = bbox["y"] + 2
        inner_x2 = bbox["x"] + bbox["width"] - 2
        inner_y2 = bbox["y"] + bbox["height"] - 2

        ring_orange_pixels = 0
        for y in range(ry1, ry2 + 1):
            for x in range(rx1, rx2 + 1):
                if inner_x1 <= x <= inner_x2 and inner_y1 <= y <= inner_y2:
                    continue
                r, g, b = px[x, y]
                if _is_orange_accent(r, g, b):
                    ring_orange_pixels += 1

        # 3) Luminanz-Kontrast & Kanten-Dichte innerhalb von `bbox`
        bx1 = max(0, bbox["x"])
        by1 = max(0, bbox["y"])
        bx2 = min(w - 1, bbox["x"] + bbox["width"])
        by2 = min(h - 1, bbox["y"] + bbox["height"])

        lumas: List[float] = []
        edge_energy = 0.0
        for y in range(by1, by2):
            for x in range(bx1, bx2):
                r, g, b = px[x, y]
                lum = 0.299 * r + 0.587 * g + 0.114 * b
                lumas.append(lum)
                r2, g2, b2 = px[x + 1, y]
                lum2 = 0.299 * r2 + 0.587 * g2 + 0.114 * b2
                edge_energy += abs(lum2 - lum)

        n = max(1, len(lumas))
        mean_luma = sum(lumas) / n
        std_luma = (sum((v - mean_luma) ** 2 for v in lumas) / n) ** 0.5
        mean_edge = edge_energy / n

    return {
        "frameSize": {"width": w, "height": h},
        "insideFrameRatio": round(inside_ratio, 4),
        "ringOrangePixels": ring_orange_pixels,
        "targetLumaStd": round(std_luma, 2),
        "targetEdgeEnergy": round(mean_edge, 2),
    }


def query_omniparser(
    img_path: Path,
    omniparser_url: str,
    target_bbox_720p: Dict[str, int],
    *,
    timeout_sec: float = 15.0,
) -> Dict[str, Any]:
    """
    Optionaler HTTP-Client fuer OmniParser V2 (z. B. NVME2M_1000).
    Sendet `{"base64_image": ...}` an den OmniParser-Endpunkt und prueft, ob ein
    erkanntes UI-Element die projizierte Ziel-BBox trifft.
    """
    import requests

    b64 = base64.b64encode(img_path.read_bytes()).decode("ascii")
    resp = requests.post(omniparser_url, json={"base64_image": b64}, timeout=timeout_sec)
    resp.raise_for_status()
    data = resp.json()

    elements = data.get("parsed_content_list") or data.get("elements") or []
    best_iou = 0.0
    best_label = None
    for elem in elements:
        raw_box = elem.get("bbox")
        if not isinstance(raw_box, list) or len(raw_box) != 4:
            continue
        # Normalisierte 0..1 oder absolute Pixelbox unterstuetzen
        x1, y1, x2, y2 = [float(v) for v in raw_box]
        if max(x2, y2) <= 1.5:
            box = {
                "x": int(round(x1 * 1280)),
                "y": int(round(y1 * 720)),
                "width": int(round((x2 - x1) * 1280)),
                "height": int(round((y2 - y1) * 720)),
            }
        else:
            box = {
                "x": int(round(x1)),
                "y": int(round(y1)),
                "width": int(round(x2 - x1)),
                "height": int(round(y2 - y1)),
            }
        iou = _rect_iou(box, target_bbox_720p)
        if iou > best_iou:
            best_iou = iou
            best_label = elem.get("content") or elem.get("label")

    return {
        "status": "ok",
        "elementsDetected": len(elements),
        "bestOverlapIoU": round(best_iou, 4),
        "bestMatchedLabel": best_label,
    }


def verify_rendered_video(
    meta_path: Path,
    keyframes_dir: Path,
    *,
    omniparser_url: Optional[str] = None,
) -> Dict[str, Any]:
    """Extrahiert Keyframes aus dem gerenderten `.webm` und prueft Fokus & Treffgenauigkeit."""
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    video_path = Path(meta["outputVideoPath"])
    if not video_path.exists() or video_path.stat().st_size < 10_000:
        raise FileNotFoundError(f"Video fehlt oder ist zu klein: {video_path}")

    keyframes_dir.mkdir(parents=True, exist_ok=True)
    for old_png in keyframes_dir.glob(f"{meta['scenarioId']}-s*.png"):
        old_png.unlink()

    step_reports: List[Dict[str, Any]] = []
    failures: List[str] = []

    for st in meta["steps"]:
        step_num = int(st["stepOrder"])
        proj_bbox = st["projectedBbox720p"]
        callout_rect = st["calloutRect720p"]
        crop_rect = st["cropRect1080p"]
        times = st["keyframeTimesSec"]

        extracted: List[Dict[str, Any]] = []
        for tag, ts in zip(["a", "b"], times):
            png_path = keyframes_dir / f"{meta['scenarioId']}-s{step_num:02d}-{tag}.png"
            run_ffmpeg(["-ss", f"{ts:.3f}", "-i", str(video_path), "-frames:v", "1", str(png_path)])
            if not png_path.exists() or png_path.stat().st_size < 5_000:
                failures.append(f"Step {step_num} ({tag}): Keyframe {png_path} fehlt/zu klein.")
                continue

            metrics = inspect_frame_pixels(png_path, proj_bbox)
            entry: Dict[str, Any] = {
                "tag": tag,
                "timestampSec": ts,
                "path": str(png_path),
                "sizeBytes": png_path.stat().st_size,
                **metrics,
            }

            if tag == "a" and omniparser_url:
                try:
                    entry["omniparser"] = query_omniparser(png_path, omniparser_url, proj_bbox)
                except Exception as exc:
                    entry["omniparser"] = {"status": "error", "detail": str(exc)}
            elif tag == "a":
                entry["omniparser"] = {"status": "skipped", "detail": "no OMNIPARSER_URL configured"}

            extracted.append(entry)

            # Harte Pruefungen auf dem Keyframe-Bild
            if metrics["frameSize"] != {"width": 1280, "height": 720}:
                failures.append(f"Step {step_num} ({tag}): Unerwartete Aufloesung {metrics['frameSize']}.")
            if metrics["insideFrameRatio"] < 0.85:
                failures.append(
                    f"Step {step_num} ({tag}): Ziel-BBox liegt nur zu {metrics['insideFrameRatio']:.1%} im 720p-Frame."
                )
            if metrics["targetLumaStd"] < 8.0:
                failures.append(
                    f"Step {step_num} ({tag}): Zielbereich wirkt leer/einfarbig (std={metrics['targetLumaStd']})."
                )
            if tag == "a" and metrics["ringOrangePixels"] < 35:
                failures.append(
                    f"Step {step_num} ({tag}): Spotlight/Pfeil-Ring nicht um Ziel-BBox erkannt (orange_px={metrics['ringOrangePixels']})."
                )

        # Geometrie-Pruefungen pro Step
        overlap_area = _rect_intersection_area(proj_bbox, callout_rect)
        if overlap_area > 0:
            failures.append(
                f"Step {step_num}: Callout-Box verdeckt Ziel-BBox um {overlap_area} px^2."
            )
        if crop_rect["w"] >= 1920:
            failures.append(f"Step {step_num}: Kein aktiver Focus-Zoom (crop w={crop_rect['w']}).")

        step_reports.append(
            {
                "stepOrder": step_num,
                "id": st["id"],
                "title": st["title"],
                "cropRect1080p": crop_rect,
                "projectedBbox720p": proj_bbox,
                "calloutOverlapAreaPx": overlap_area,
                "keyframes": extracted,
            }
        )

    report = {
        "ok": len(failures) == 0,
        "scenarioId": meta["scenarioId"],
        "videoPath": str(video_path),
        "videoSizeBytes": video_path.stat().st_size,
        "failures": failures,
        "steps": step_reports,
    }
    report_path = keyframes_dir / f"{meta['scenarioId']}-verify.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return report


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Keyframe-Extraktion & Focus-Zoom Verifikation.")
    parser.add_argument("--meta", required=True, help="Pfad zu render_meta.json aus render_focus_zoom.py")
    parser.add_argument("--keyframes-dir", required=True, help="Zielverzeichnis fuer Keyframes + Verify-Report")
    parser.add_argument(
        "--omniparser-url",
        default=os.environ.get("OMNIPARSER_URL", ""),
        help="Optionaler OmniParser V2 HTTP-Endpunkt (z. B. http://<host>:8000/parse/)",
    )
    args = parser.parse_args(argv)

    report = verify_rendered_video(
        Path(args.meta),
        Path(args.keyframes_dir),
        omniparser_url=args.omniparser_url.strip() or None,
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
