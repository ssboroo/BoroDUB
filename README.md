# BoroDUB

**Professional Local AI Dubbing Studio** — offline-first Windows desktop software for multilingual video dubbing with Mongolian voice output.

## Product principles
- Small desktop shell; AI model packs are modular and installed separately.
- Native Mongolian voice quality and speaker consistency are core differentiators.
- CPU fallback with optional GPU acceleration.
- Local-first projects; no cloud inference or mandatory account.
- Each model's code, weights, dataset, commercial-use and redistribution licenses are audited independently.

## Current implementation
- Tauri 2 + Rust + React + TypeScript desktop shell.
- Real media probe through FFprobe invoked from the desktop UI.
- Python worker: FFmpeg audio extraction, optional faster-whisper transcription with timestamps, local Ollama translation.
- Worker dependencies are optional and not bundled in the core installer.
- The full production chain (speaker diarization, Mongolian TTS, mastering, final MP4 export and resumable UI jobs) is still under implementation; do not treat it as finished.

## Pipeline target
Import → probe → audio extract → multilingual ASR → speaker diarization → alignment → context-aware Mongolian translation → human review → character voice assignment → Mongolian TTS → timing/prosody → dialogue/music/effects mix → mastering checks → WAV/MP4 export.

## Development
Requirements: Node.js LTS, Rust stable, Python 3.10–3.12, FFmpeg/FFprobe. See [engine README](engine/README.md).

```bash
npm install
npm run dev
npm run tauri:dev
python engine/borodub_worker.py probe ./sample.mp4
```

See `docs/ARCHITECTURE.md`, `docs/PIPELINE_CONTRACT.md`, `docs/OPEN_SOURCE_INTEGRATIONS.md` and `THIRD_PARTY_NOTICES.md`.
