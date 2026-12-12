# BoroDUB architecture

## Runtime boundaries
- React UI talks to a typed Tauri command boundary.
- Rust owns filesystem safety, process supervision, hardware discovery and native dialogs.
- AI workers run out-of-process so model faults do not crash the desktop UI.
- A scheduler loads only required models, releases memory after jobs and supports CPU fallback.
- SQLite stores project metadata; media and intermediate artifacts remain in user-selected local folders.

## Pipeline
Media probe → audio extraction → VAD → multilingual ASR → diarization → word alignment → context-aware translation → human review → voice assignment → Mongolian TTS → duration/prosody matching → dialogue/music/effects mix → loudness/peak checks → export.

## Model manifest
Every model pack must record immutable version, supported languages, SHA-256, byte size, code license, weight license, dataset terms, commercial-use status, redistribution rights, attribution, hardware requirements and validation results. Never infer weights licensing from the repository license.

## Quality gates
Native Mongolian listening review; speaker consistency; intelligibility; synchronization; clipping/loudness checks; 90-minute stability test; CPU and supported NVIDIA GPU tests; fully offline test; commercial license audit.