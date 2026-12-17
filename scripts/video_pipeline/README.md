# TimeStamps Video-Regie- & Focus-Zoom-Pipeline

Reproduzierbare 1080p→720p-Walkthrough-Videopipeline mit synchronen deutschen
Gemini-TTS-Spuren, exakter `locator.boundingBox()`-Kameraführung, Live-SVG-Pfeilen
und automatisierter Keyframe-Verifikation.

## Bausteine (`scripts/video_pipeline/`)

1. **`scenarios_manifest.json` / `scenarios_manifest.py` / `scenarios_manifest.mjs`**
   - Synchron zum Backend-Seed `backend/app/services/help_scenarios_seed.py`
     (`python scenarios_manifest.py --verify-sync`).
   - Definiert UI-Selektoren (`bboxSelector`, `focusScopeSelector`, `arrowTargetSelector`),
     Pfeilrichtung, Zoom-Padding und deutsche Sprechertexte.
2. **`tts_synthesizer.py`**
   - Kaskade: `prebuilt` (Gemini 3.8 Flash TTS WAVs aus `voice-music-studio` / `vm_gemini_tts`)
     → `gemini` (`google-genai` Interactions API `gemini-3.8-flash-tts` via `GEMINI_API_KEY`)
     → `edge` (`edge-tts`) → `silent` (deterministischer Offline-Fallback).
   - Normiert auf 48 kHz Stereo PCM, mischt `narration.wav` (EBU R128 `loudnorm`) und
     berechnet `audio_timing.json` inkl. Step- und Wort-Zeitstempeln.
3. **`record_focus_walkthrough.mjs`**
   - Startet lokalen statischen Server gegen `frontend/dist`, mockt APIs
     zustandsbehaftet und zeichnet den Walkthrough in Playwright (`1920x1080`) auf.
   - Injiziert `#zr-sync-beacon` (`#FF00FF`, nach Seitenaufbau gesetzt und exakt bei `t=0`
     entfernt), Spotlight-Maske, animierten SVG-Pfeil und Cursor-Ripples.
   - Speichert `master_1080p.webm` + `timeline.json` mit realen Bounding-Boxes und Crop-Fenstern.
4. **`render_focus_zoom.py`**
   - Erkennt den `t=0`-Ursprung framegenau ueber das Sync-Beacon, synchronisiert die Step-WAVs
     auf `actualStartSec + 0.15s`, zoomt weich mit Smoothstep + subpixelgenauem `EXTENT`-Resampling
     (`BICUBIC`) aus 1080p auf `1280x720`, komponiert nicht-ueberlappende Schritt-/Untertitel-Callouts
     und muxed `libvpx-vp9` + `libopus` nach `frontend/public/videos/`.
5. **`verify_video_frames.py`**
   - Extrahiert je Step 2 native `1280x720`-Keyframes und prueft Bounding-Box-Abdeckung,
     Callout-Ueberlappungsfreiheit (`0 px^2`), Spotlight-Ring-Pixel, Kontrast/Schaerfe sowie
     optional OmniParser V2 HTTP (`--omniparser-url` / `OMNIPARSER_URL`, z. B. `NVME2M_1000`).

## Nutzung

```powershell
# 1. Manifest-Sync gegen help_scenarios_seed.py pruefen
python scripts/video_pipeline/scenarios_manifest.py --verify-sync

# 2. Komplettes Szenario erzeugen & verifizieren
python scripts/video_pipeline/run_pipeline.py `
  --scenario planer-wochenplan `
  --work-dir ./tmp-video-work `
  --keyframes-dir ./tmp-keyframes

# 3. Offline-Unit-/Pipeline-Tests ausfuehren
python -m pytest scripts/video_pipeline/tests/test_video_pipeline.py -q
```
