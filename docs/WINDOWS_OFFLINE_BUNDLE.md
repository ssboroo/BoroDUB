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
The app worker must launch the matching runtime for each engine. The current automated
packager installs CPU-only PyTorch wheels in all three runtimes for a predictable offline
baseline; NVIDIA CUDA acceleration is not part of this payload yet.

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
1. On Windows 10/11 x64, install host Python 3.12 and ensure at least 24 GiB free disk.
2. Run `py -3.12 scripts/prepare_windows_offline.py`. The packager creates isolated
   Python 3.12/3.11 embeddable runtimes, installs the pinned inference dependencies,
   downloads and revision-locks the ASR/VITS/OronTTS/Vocos Hugging Face snapshots,
   downloads FFmpeg LGPL and portable Ollama, pulls `qwen2.5:7b`, records provenance
   and SHA-256 checksums, then runs the fail-closed validator and stages the payload.
   Re-run the same command to resume Hugging Face/Ollama downloads; use `--skip-python`,
   `--skip-models`, `--skip-ffmpeg`, or `--skip-ollama` only when that component is already
   complete and verified. The package installer can be run from an elevated or normal
   PowerShell window; administrator rights are not required for the embedded runtimes.
3. Review `src-tauri/offline-runtime/models/model-lock.json`, `src-tauri/offline-runtime/SHA256SUMS.json`,
   the package `requirements.lock.txt` files and all upstream model-card terms.
4. Review redistribution terms. Do not include gated weights without approvals or
   non-commercial weights in commercial distribution. The downloader writes provenance
   notices; these do not replace a legal review of every dependency and model license.
5. Build NSIS using `npm run tauri:build` and inspect the installed payload directory.
6. Install on a clean Windows x64 PC, copy a real speech-containing MP4 to that PC,
   physically disconnect Wi-Fi/Ethernet, then run the installed worker acceptance script:
   `python scripts/offline_smoke_test.py --root "<install-dir>\\offline-runtime" --media "<test-video.mp4>" --output "<acceptance-output>"`.
   The test executes bundled Ollama/Qwen inference, faster-whisper ASR, Mongolian translation,
   VITS inference, OronTTS male/female batch synthesis, dialogue rendering, mastering,
   SRT creation and final MP4 export. It writes `acceptance-report.json` and the output MP4.
7. Confirm the final MP4 has both video and audio streams and review the actual Mongolian
   speech, voice assignment and timing. A passing synthetic media test is not a substitute.
8. Complete real Mongolian speech acceptance in docs/ACCEPTANCE_TESTS.md.

## Model and licensing cautions
VITS declares Apache-2.0 but speaker-data provenance/redistribution rights still need
clearance. OronTTS declares CC-BY-4.0 and requires attribution; it does not grant
arbitrary voice cloning rights. Pyannote can be gated, so diarization remains an
optional local import. Ollama and the chosen translation model have separate terms.
Python wheels, PyTorch, FFmpeg and codec builds have independent licenses.

## Status
The repository now includes a Windows x64 payload builder, pinned inference dependency
sets, Hugging Face revision/checksum locking, a fail-closed validator and a manual
GitHub Actions offline-release workflow. The multi-GB payload is intentionally generated
at build time and is not committed to Git. The normal CI installer remains a core installer.
Run the Actions workflow manually with `build_offline=true` to download the payload,
validate it and produce a separate fully offline NSIS artifact. The actual model inference
and final MP4 test still must be performed on a clean Windows PC with networking physically
disconnected; a successful download or installer build is not proof of offline inference.
