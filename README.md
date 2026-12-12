# BoroDUB

**Professional Local AI Dubbing Studio** — lightweight, offline-capable desktop software for multilingual film dubbing with natural Mongolian voices and professional media export.

## Product principles
- Small application shell; AI model packs are modular and independently installed.
- Native Mongolian voice quality and speaker consistency are core product differentiators.
- CPU fallback with optional GPU acceleration.
- Local-first projects; no cloud inference or mandatory account.
- Every shipped model requires separate code, weights, dataset, commercial-use and redistribution license checks.

## Stack
Tauri 2 + Rust + React + TypeScript + Vite; isolated local AI workers; SQLite project metadata; FFmpeg media pipeline; ONNX Runtime/CTranslate2/PyTorch only where justified.

## Pipeline
Import → media probe → VAD/ASR → speaker diarization → alignment → context-aware translation → human review → voice assignment → Mongolian TTS → timing/prosody → dialogue/music/effects mix → mastering checks → WAV/MP4 export.

## Development
Requirements: Node.js LTS, Rust stable, Windows Tauri prerequisites.

```bash
npm install
npm run dev
npm run tauri:dev
```

Build: `npm run build` and `npm run tauri:build`.

## Status
This is the initial desktop foundation and UI prototype. AI inference, real file import, voice generation and final export are not yet connected. The interface must clearly distinguish demo data from completed processing.

See `docs/ARCHITECTURE.md` and `THIRD_PARTY_NOTICES.md`.