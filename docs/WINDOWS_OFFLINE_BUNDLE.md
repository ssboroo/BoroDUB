# Windows fully offline bundle

## Release contract
The final installer contains isolated Windows embeddable Python runtimes, FFmpeg and
FFprobe, Mongolian ASR, Mongolian VITS, OronTTS plus Vocos, Ollama plus a local
Mongolian translation model. Speaker diarization is optional and user-imported.
No model may download at runtime.

## Why three Python runtimes
The current VITS and OronTTS dependency stacks target different Python versions and
can conflict. Bundle separate embeddable environments: python/ (3.12 base + ASR),
python-vits/ (3.11 + Coqui TTS/PyTorch), and python-oron/ (3.12 + F5-TTS/soundfile).
Each must include its own Lib/site-packages and python*._pth with import site enabled.
The app worker must launch the matching runtime for each engine.

## Payload layout
Use packaging/windows/offline-pack.example.json as the required file checklist:
- python/, python-vits/, python-oron/: separate pinned runtimes and offline packages.
- ffmpeg/bin/: ffmpeg.exe, ffprobe.exe, runtime DLLs and complete license notices.
- models/asr/faster-whisper-small/: complete local CTranslate2 model and tokenizer.
- models/vits/: best_model.pth, config.json, speakers.pth and model license.
- models/oron/: model.safetensors, vocab.txt, local Vocos vocoder and male/female
  reference WAV/TXT with attribution and rights clearance.
- ollama/: portable Ollama Windows runtime.
- models/translation/: local Ollama model manifest and complete model blobs. Manifest
  must identify model, tag, digest, license and source.
- models/diarization/: optional user-imported model with license and source revision.

## Build procedure
1. Assemble the payload on Windows x64 from official sources and pin all versions,
   revisions and SHA-256 hashes.
2. Review redistribution terms. Do not include gated weights without approvals or
   non-commercial weights in commercial distribution.
3. Add all model cards, license notices, attribution and voice-data consent records.
4. Run python scripts/build_offline_bundle.py --validate-only, then run it without
   that flag to stage into src-tauri/offline-runtime/.
5. Build NSIS and inspect the installed payload directory.
6. Disconnect networking on a clean Windows PC and run
   python scripts/offline_smoke_test.py --root "<install-dir>\\offline-runtime".
7. Complete real Mongolian speech acceptance in docs/ACCEPTANCE_TESTS.md.

## Model and licensing cautions
VITS declares Apache-2.0 but speaker-data provenance/redistribution rights still need
clearance. OronTTS declares CC-BY-4.0 and requires attribution; it does not grant
arbitrary voice cloning rights. Pyannote can be gated, so diarization remains an
optional local import. Ollama and the chosen translation model have separate terms.
Python wheels, PyTorch, FFmpeg and codec builds have independent licenses.

## Status
This repository contains packaging contracts and validation tools, not the multi-GB
runtime/model payload. The existing CI installer is not yet a fully offline installer.
