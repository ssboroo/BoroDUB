# BoroDUB Lite

**Offline Windows x64 movie dubbing into Mongolian.** The Lite edition is intentionally focused: multilingual speech recognition, context-aware Khalkha Mongolian translation, Mongolian voice synthesis, timeline audio rendering and MP4 export.

## Lite pipeline

1. Import MP4/MKV/MOV/AVI/WEBM.
2. Extract mono 16 kHz dialogue audio with bundled FFmpeg.
3. Recognize multilingual speech with faster-whisper Tiny (local model).
4. Translate dialogue into natural spoken Mongolian using local Ollama + Qwen2.5 0.5B. Translation is processed in six-line context windows and returns emotion/delivery hints.
5. Edit source text, Mongolian translation, timing and speaker voice IDs.
6. Synthesize dialogue with the Mongolian VITS model.
7. Fit generated lines to the source timeline, mix/master WAV, generate SRT and export MP4.

## Lite runtime contents

- Python 3.12 embedded runtime: faster-whisper 1.1.1 (CPU int8).
- Python 3.11 embedded runtime: Coqui TTS 0.22 + CPU PyTorch for Mongolian VITS.
- Whisper Tiny multilingual model.
- Mongolian VITS model (78 speaker IDs declared by the model card).
- Ollama Windows runtime + Qwen2.5 0.5B local model.
- FFmpeg/FFprobe LGPL build and notices.
- No mandatory pyannote diarization, OronTTS, F5-TTS or Vocos runtime in Lite.

The app can use CUDA where the installed inference stack supports it, otherwise CPU fallback is used. The Lite builder currently installs CPU PyTorch as the reproducible baseline.

## Translation and dubbing quality

The translator uses neighboring lines as context and asks for Khalkha Cyrillic dialogue, preserved subtext, character consistency, concise timing-aware phrasing, and per-line emotion/delivery metadata. Qwen2.5 0.5B is a compact candidate, not a proven professional-grade Mongolian film translator: benchmark and human-review real film samples before commercial claims.

Mongolian VITS provides local speech and multiple speaker IDs. The current VITS adapter does **not** guarantee controllable acting such as crying, whispering, shouting or cinematic emotional prosody. Emotion hints are translation/editor metadata, not a claim that VITS performs those emotions. A separate expressive voice pack can be evaluated later.

## 3 GiB size target

The expanded offline payload and final NSIS installer are both gated at 3 GiB. The preparation process recommends 8 GiB of temporary free disk space for downloads, extraction and staging; that temporary workspace requirement is not the installed application size. Whisper Tiny and Qwen2.5 0.5B are selected to reduce size, with a significant translation-quality trade-off. Actual model weights are measured by the packager; if the VITS model or Python runtime pushes the payload over budget, the build fails instead of silently producing an oversized installer.

## Build the Windows Lite payload

Run on Windows x64 with Python 3.12, internet access for initial downloads, and at least 8 GiB free disk space:

```powershell
py -3.12 scripts/prepare_windows_offline.py
```

This downloads and locks the two Python runtimes, Whisper Tiny, Mongolian VITS, Qwen2.5 0.5B, Ollama and FFmpeg, then validates and stages `src-tauri/offline-runtime`. The staged payload is not committed to Git.

Then build the NSIS installer:

```powershell
npm ci
npm run tauri:build
```

Install on a clean Windows x64 machine, disconnect networking, and run the offline smoke test with a real speech-containing MP4. The installer must not be described as fully offline until that clean-machine test passes.

## Development

```powershell
npm ci
npm run dev
npm run tauri:dev
```

The desktop shell and worker can also be tested separately:

```powershell
python engine/borodub_worker.py probe .\sample.mp4
python scripts/acceptance_media.py --out .borodub-test
```

## Model and redistribution notices

- faster-whisper model card declares MIT.
- Mongolian VITS model card declares Apache-2.0; voice/dataset rights still require separate review before commercial redistribution.
- Qwen2.5 0.5B is distributed under Apache-2.0 according to its model card.
- FFmpeg build carries its own LGPL notices.
- Ollama and bundled Python packages carry their upstream notices.

Do not advertise arbitrary voice cloning. Do not redistribute a model until its exact revision, license and underlying voice-data permissions have been reviewed.

## Current release status

The source changes define the Lite profile and packager. A complete installer is **not yet built or verified** in this repository state: the Windows payload must still be assembled on a Windows x64 machine, NSIS must complete, and a clean offline install must pass end-to-end tests with real speech.