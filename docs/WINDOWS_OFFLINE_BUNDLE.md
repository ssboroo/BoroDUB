# Windows fully offline bundle

## Release contract
The final Windows installer is intended to contain the Python embeddable runtime and
offline site-packages, FFmpeg and FFprobe, Mongolian ASR, Mongolian VITS, OronTTS plus
Vocos, and a local Mongolian translation model. It must not download models at runtime.
Speaker diarization is an optional user-imported pack.

Do not label an installer offline-ready until payload validation and the post-install
smoke test both pass. The current small CI installer does not meet this contract.

## Payload layout
Populate offline-runtime/ using packaging/windows/offline-pack.example.json:
- python/: Windows embeddable Python, python.exe, enabled import site in python*._pth,
  and all pinned wheels in Lib/site-packages.
- ffmpeg/bin/: ffmpeg.exe, ffprobe.exe, runtime DLLs, and complete redistribution notices.
- models/asr/faster-whisper-small/: complete local CTranslate2 model and tokenizer.
- models/vits/: best_model.pth, config.json, speakers.pth, model card and license.
- models/oron/: model.safetensors, vocab.txt, local Vocos vocoder, male/female reference
  WAV/TXT files and attribution.
- models/translation/: local model weights, compatible serving runtime and license.
- models/diarization/: optional user-imported local model, license and source revision.

## Build procedure
1. Assemble the payload on Windows x64 from official upstream releases with exact
   versions and revisions. Pin Python wheels and model file SHA-256 values.
2. Review redistribution terms. Do not include gated weights without required access
   approval and redistribution permission. Do not include non-commercial models in
   a commercial installer.
3. Include model cards, LICENSE.txt, attribution and voice-data consent records.
4. Run python scripts/build_offline_bundle.py --validate-only.
5. Run python scripts/build_offline_bundle.py to stage the payload into
   src-tauri/offline-runtime/.
6. Build NSIS and inspect the installed offline-runtime folder.
7. Disconnect networking on a clean Windows machine and run
   python scripts/offline_smoke_test.py --root "<install-dir>\\offline-runtime".
8. Run the real speech acceptance tests in docs/ACCEPTANCE_TESTS.md.

## Model and licensing cautions
- Mongolian VITS declares Apache-2.0; speaker-data provenance and commercial
  redistribution consent must still be cleared.
- OronTTS declares CC-BY-4.0 and requires attribution. Its model card describes two
  fixed voices and does not grant arbitrary voice-cloning permission.
- Pyannote models can be gated and may require accepting model terms. Keep diarization
  optional and importable; never silently fetch it.
- The local translation model and serving runtime still need a specific redistribution-
  compatible selection and pinned license.
- Python wheels, PyTorch, FFmpeg binaries and codec builds have independent licenses.

## Current status
This change adds the packaging contract and fail-closed validation tools. It does not
contain multi-gigabyte third-party model weights or establish redistribution rights.
The existing CI installer remains a small app installer until the payload is assembled.
