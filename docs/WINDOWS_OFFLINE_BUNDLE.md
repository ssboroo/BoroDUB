# BoroDUB Lite — Windows offline bundle

## Release contract

The Lite installer is designed to contain two isolated Windows Python runtimes,
multilingual Whisper Tiny ASR, Mongolian VITS, local Ollama + Qwen2.5 0.5B,
FFmpeg/FFprobe and all required notices. No inference stage may download models at
runtime. OronTTS/F5-TTS/Vocos and pyannote are not part of Lite.

## Runtime layout

- `python/`: Python 3.12 embedded + faster-whisper 1.1.1; no PyTorch or diarization.
- `python-vits/`: Python 3.11 embedded + Coqui TTS 0.22 and CPU PyTorch.
- `models/asr/faster-whisper-tiny/`: multilingual CTranslate2 model.
- `models/vits/`: Mongolian VITS checkpoint, config, speaker map and provenance.
- `ollama/`: portable Windows Ollama runtime and local Qwen2.5 0.5B model blobs.
- `ffmpeg/bin/`: ffmpeg.exe, ffprobe.exe and LGPL notices.
- `models/translation/`: exact Ollama tag manifest, digest and license provenance.

## Size limit

The expanded payload and generated NSIS installer must each remain at or below 3 GiB. The builder checks the expanded payload; CI checks the final installer. The 8 GiB free-disk recommendation is temporary workspace for downloads and staging, not the final app size. If the actual VITS checkpoint and runtime exceed the budget, the build stops and must be optimized further.

## Build procedure

On Windows 10/11 x64, install host Python 3.12, internet access for the initial download,
and at least 8 GiB free disk space:

```powershell
py -3.12 scripts/prepare_windows_offline.py
npm ci
npm run tauri:build
```

The packager downloads pinned dependencies and current model revisions, writes lock
files and checksums, then validates and stages `src-tauri/offline-runtime`. The payload
is generated at build time and is not committed to Git. Re-running the preparation
command reuses valid downloads and installed runtimes. Use `--skip-python`,
`--skip-models`, `--skip-ffmpeg` or `--skip-ollama` only when the corresponding
payload component is already complete.

## Acceptance on a clean PC

1. Install the generated NSIS installer on a clean Windows x64 PC.
2. Copy a rights-cleared 2–5 minute video with speech to that PC.
3. Disconnect Wi-Fi and Ethernet physically.
4. Run the installed app: import video, transcribe, translate to Mongolian, select
   VITS speaker IDs, synthesize all dialogue, render dialogue stem, master audio,
   generate SRT and export MP4.
5. Confirm the final MP4 decodes, contains video and audio, retains source duration,
   and the Mongolian dialogue is audible and correctly synchronized.
6. Inspect `SHA256SUMS.json`, `models/model-lock.json`, dependency lock files and
   all upstream licenses.

A successful download, CI build or synthetic media test is not proof of full offline
inference. Do not call the installer release-ready until this clean-machine test passes.

## Quality limitations

Qwen2.5 0.5B is selected to reduce installer size. It has not yet been proven to produce
professional-grade Khalkha film adaptation; human review and a benchmark set are required.
VITS supports multiple speaker IDs but the current adapter does not guarantee expressive
crying, whispering, shouting or cinematic prosody. Emotion/delivery labels from translation
are editorial hints, not proof of expressive TTS. Evaluate a separate voice pack before
making professional-dubbing quality claims.

## Licensing

Whisper Tiny declares MIT; Qwen2.5 0.5B declares Apache-2.0; the Mongolian VITS model
card declares Apache-2.0. Voice dataset permissions remain separate from model code and
must be reviewed before commercial redistribution. FFmpeg, Ollama and Python packages
have their own licenses and notices.
