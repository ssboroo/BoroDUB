# BoroDUB Lite local worker

The worker performs local media processing only. It never downloads models implicitly.

## Lite runtime

- FFmpeg and FFprobe on PATH, or BORODUB_FFMPEG / BORODUB_FFPROBE.
- Python 3.12 core runtime with `engine/requirements-asr.txt`.
- faster-whisper Base multilingual model under
  `%APPDATA%/studio.rainy.borodub/models/asr/faster-whisper-base`.
- Python 3.11 VITS runtime set in BORODUB_PYTHON_VITS with
  `engine/requirements-vits.txt`.
- Mongolian VITS model files: `best_model.pth`, `config.json`, `speakers.pth`.
- Local Ollama with `qwen2.5:1.5b` for Mongolian dialogue translation.

## Commands

```powershell
python engine/borodub_worker.py probe "D:\Media\film.mp4"
python engine/borodub_worker.py process "D:\Media\film.mp4" ".borodub\artifacts"
python engine/borodub_worker.py translate transcript_source.json --model qwen2.5:1.5b
python engine/borodub_worker.py list-voices ".borodub\models\vits"
python engine/borodub_worker.py synthesize-batch vits segments.json ".borodub\dialogue" ".borodub\models\vits" --speaker "spk_0053"
python engine/borodub_worker.py render-dialogue segments.json ".borodub\dialogue-stem.wav"
python engine/borodub_worker.py mix ".borodub\dialogue-stem.wav" ".borodub\master.wav" --music ".borodub\music.wav"
python engine/borodub_worker.py make-srt segments.json ".borodub\subtitles.srt"
python engine/borodub_worker.py export "D:\Media\film.mp4" ".borodub\master.wav" ".borodub\final.mp4" --subtitles ".borodub\subtitles.srt"
```

## Implemented worker stages

- FFprobe inspection and FFmpeg audio extraction.
- Local multilingual faster-whisper ASR with timestamps.
- Context-window Mongolian translation through loopback-only Ollama.
- Mongolian VITS voice discovery, per-line synthesis and batch synthesis.
- Timeline dialogue rendering, audio mixing/mastering, SRT and MP4 export.

## Limits

Speaker identity assignment is manual. Qwen2.5 1.5B needs a real film-dialogue
benchmark for Mongolian fluency. VITS multi-speaker support does not imply controllable
cinematic emotion or voice cloning. The clean Windows offline installer and end-to-end
acceptance must be completed before release.
