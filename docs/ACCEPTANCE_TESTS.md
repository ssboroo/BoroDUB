# BoroDUB Lite end-to-end acceptance

## Automated media pipeline test

Run on a machine with FFmpeg and FFprobe installed:

```powershell
python scripts/acceptance_media.py --out .borodub-test
```

This synthetic test verifies media probing, audio extraction, WAV mastering, MP4 export
and stream integrity. It does not validate speech recognition accuracy, Mongolian
translation quality or voice acting.

## Full offline acceptance

After building and installing the Lite bundle on a clean Windows x64 PC, physically
disconnect Wi-Fi and Ethernet and run:

```powershell
python scripts/offline_smoke_test.py --root "<install-dir>\offline-runtime" --media "<rights-cleared-video.mp4>" --output "<acceptance-output>"
```

The script must pass:
- bundled Python, FFmpeg/FFprobe, Ollama and model/license checks;
- local Qwen2.5 1.5B inference;
- faster-whisper Base inference on a real speech video;
- context-window Mongolian translation with non-empty output;
- Mongolian VITS voice discovery and batch synthesis;
- dialogue timeline render, WAV master, SRT and MP4 export;
- final MP4 audio/video stream verification.

## Real dubbing quality review

Use a rights-cleared 2–5 minute film excerpt with at least two speakers, background
music, quiet/loud speech, emotion changes, and natural overlapping turns.

A native Mongolian reviewer must check:
- meaning, subtext, humor, names, register and natural Khalkha phrasing;
- whether each line fits the available duration without rushed or stretched delivery;
- speaker/character consistency and voice suitability;
- pronunciation, stress, pauses and intelligibility;
- subtitle timing and final video/audio synchronization.

The compact Qwen2.5 1.5B model is not assumed to be professional-grade until it passes
this review. The current Mongolian VITS adapter does not guarantee emotional acting
(crying, whispering, shouting or cinematic prosody); do not claim that it does.

## Release blockers

Do not release as fully offline if any model downloads at runtime, any media is sent to
a remote endpoint, license provenance is missing, source video is lost, transcript/timing
edits disappear, or the clean-machine offline test fails.
