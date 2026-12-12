# BoroDUB

**Professional Local AI Dubbing Studio** — offline-first Windows desktop software for multilingual video dubbing with Mongolian voice output.

## Current implementation
- Tauri 2 + Rust + React + TypeScript desktop shell.
- Real FFprobe video metadata import and FFmpeg audio extraction.
- Optional local faster-whisper ASR with segment and word timestamps.
- Editable transcript rows with start/end timestamp controls and speaker labels.
- Local Ollama translation adapter (loopback only).
- Optional pyannote diarization adapter using a local model pack.
- Mongolian VITS (78 speaker IDs) and OronTTS (two fixed voices) local synthesis adapters.
- Batch TTS loads the selected model once and writes per-line WAV stems.
- Timeline-based dialogue stem rendering with pitch-preserving atempo adjustment.
- Dialogue/music/effects mixing, side-chain ducking and 48 kHz / 24-bit WAV mastering.
- SRT generation and H.264 MP4 export.

## Offline and commercial-use policy
- Models are never downloaded implicitly by the worker. Place model packs in the documented local folders.
- OronTTS requires attribution (CC-BY-4.0) and has two fixed voices; its model card says Common Voice contributors did not consent to cloning their individual voices. Do not advertise arbitrary voice cloning.
- Mongolian VITS model card declares Apache-2.0 and lists 78 speaker IDs; clear speaker-data rights before commercial redistribution.
- Model weights are optional and are not part of the small core installer.
- VITS and OronTTS use separate Python environments because their upstream requirements differ.
- The current Windows installer is not yet self-contained: Python, FFmpeg, model packs and optional AI dependencies still need to be installed separately.

## Pipeline
Import → probe → extract → multilingual ASR → speaker diarization → editable transcript/timestamps → Mongolian translation → per-line character voice assignment → batch TTS → dialogue stem fit → music/SFX ducking and mastering → SRT + MP4 export.

## Windows fully offline packaging
See [Windows offline bundle guide](docs/WINDOWS_OFFLINE_BUNDLE.md). The repository now includes a fail-closed payload validator and a post-install offline smoke test. A complete installer requires the full Windows runtime/model payload to be assembled and license-cleared before staging; the current CI installer is not yet fully offline.

## Development
Requirements: Node.js LTS, Rust stable, Python, FFmpeg/FFprobe. See [engine README](engine/README.md) for runtime/model-pack setup.

```bash
npm install
npm run dev
npm run tauri:dev
python engine/borodub_worker.py probe ./sample.mp4
python scripts/acceptance_media.py --out .borodub-test
```

See `docs/ARCHITECTURE.md`, `docs/PIPELINE_CONTRACT.md`, `docs/OPEN_SOURCE_INTEGRATIONS.md`, `docs/VOICE_ENGINE_EVALUATION.md` and `docs/ACCEPTANCE_TESTS.md`.

## Status
The worker stages and UI controls are integrated, but the entire product is not yet release-ready. Speaker-to-character mapping remains manual, forced alignment and project resume are not complete, TTS quality has not yet been benchmarked with matched real samples, and a real Mongolian dialogue clip has not passed end-to-end acceptance.

## Automated Windows x64 offline payload builder

On Windows x64 with host Python 3.12 and at least 24 GiB free disk space:

```powershell
py -3.12 scripts/prepare_windows_offline.py
```

The builder prepares isolated Python runtimes, installs pinned inference dependencies,
downloads and revision-locks Mongolian ASR/VITS/OronTTS/Vocos models, obtains FFmpeg
and portable Ollama, pulls Qwen2.5 7B, records SHA-256 checksums, validates the full
payload and stages it for NSIS. The multi-GB payload is generated at build time and is
not committed to Git. GitHub Actions also has a manual `build_offline=true` workflow
input to run the packager and publish a separate offline installer artifact.

See [Windows offline bundle instructions](docs/WINDOWS_OFFLINE_BUNDLE.md).
