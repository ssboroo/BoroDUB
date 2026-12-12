# BoroDUB local worker

The worker is intentionally separate from the Tauri UI. It is a real media-processing entry point, not a mock inference layer.

## Prerequisites
- Python 3.10–3.12
- FFmpeg + FFprobe available on PATH (or set BORODUB_FFMPEG / BORODUB_FFPROBE)
- Optional ASR pack: `python -m pip install -r engine/requirements-asr.txt`
- Optional translation: local Ollama service with a downloaded model; default endpoint is loopback only.

## Commands
```powershell
python engine/borodub_worker.py probe "D:\Media\film.mp4"
python engine/borodub_worker.py extract "D:\Media\film.mp4" ".borodub\audio\source.wav"
python engine/borodub_worker.py transcribe ".borodub\audio\source.wav" --model small --device auto --compute-type int8
python engine/borodub_worker.py translate transcript.json --model qwen2.5:7b
```

Output is UTF-8 JSON. Errors go to stderr with a non-zero exit code. The ASR model is loaded only for transcription and is not bundled in the core installer.

## Current capability boundary
- Implemented: real FFprobe media inspection, FFmpeg audio extraction to mono 16 kHz PCM WAV, faster-whisper transcription with timestamps and word timestamps when installed, local Ollama translation.
- Not yet implemented: pyannote speaker diarization adapter, Mongolian TTS inference adapter, forced alignment, multitrack mastering, final MP4 mux/export, and Tauri-to-worker job management. These must not be represented as complete until integration and real-media tests pass.
