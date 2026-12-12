# BoroDUB pipeline contract

A project is a resumable directed acyclic graph of jobs. Each stage writes immutable artifacts into the project workspace and records input hashes, engine/model revision, settings, duration, warnings and output hashes in a manifest.

## Stages
1. `media.probe` — FFprobe stream/codec/duration metadata.
2. `audio.extract` — FFmpeg mono 16 kHz ASR WAV plus preserved original audio.
3. `speech.transcribe` — multilingual ASR with segment and optional word timestamps.
4. `speaker.diarize` — speaker turns, overlap intervals and confidence; editable by the user.
5. `speech.align` — word/phoneme timing and segment boundary repair.
6. `text.translate` — context/glossary-aware Mongolian translation, never overwriting source transcript.
7. `voice.assign` — stable character-to-voice mapping and authorized reference assets.
8. `speech.synthesize` — one isolated speech stem per speaker/segment, target duration and prosody metadata.
9. `audio.fit` — pitch-preserving time fit; no destructive truncation.
10. `audio.mix` — dialogue, original ambience/music/effects stems, side-chain ducking and loudness targets.
11. `media.export` — H.264 MP4 + optional original-language audio track, SRT/VTT, WAV master.
12. `quality.validate` — duration, clipping, silence, loudness, missing segments, subtitle sync and output decode checks.

## Artifact conventions
- `project.json`: schema version, media fingerprint, project settings.
- `transcript/source.json`: source segments and word timestamps.
- `transcript/mn.json`: editable target segments, glossary and review status.
- `speakers/speakers.json`: diarization results and voice assignments.
- `audio/source.wav`, `audio/dialogue/`, `audio/music.wav`, `audio/effects.wav`, `audio/master.wav`.
- `renders/final.mp4`, `renders/subtitles.srt`, `renders/master.wav`.
- `manifest.json`: stage state, hashes, engine revisions, timings, warnings and resumability metadata.

## Engineering requirements
- Never run model inference on the UI thread.
- One GPU model resident at a time by default; configurable VRAM/RAM budget.
- Cancellation and checkpoint/resume for every long-running stage.
- CPU fallback must be explicit and report expected slowdown.
- Stage outputs are atomic: write temp artifact, validate, then rename.
- Never send media or transcript to a remote endpoint. Local translation must use loopback endpoints unless a future cloud mode is explicitly enabled by the user.
- Final export is blocked when required speaker, translation or audio segments are unresolved.
