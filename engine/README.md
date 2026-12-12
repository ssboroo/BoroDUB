# BoroDUB local worker

The Python worker is a separate local process. It does not download models implicitly.

## Runtime prerequisites
- FFmpeg and FFprobe on PATH, or BORODUB_FFMPEG / BORODUB_FFPROBE environment variables.
- Python 3.10–3.12 for the base media worker.
- Optional ASR pack: install engine/requirements-asr.txt and place a CTranslate2 faster-whisper model directory at %APPDATA%/studio.rainy.borodub/models/asr/faster-whisper-small.
- Optional diarization pack: install engine/requirements-diarization.txt and place an accepted local pyannote model at %APPDATA%/studio.rainy.borodub/models/pyannote/speaker-diarization-community-1.
- Optional translation: install Ollama and pre-download a suitable local model. The worker accepts loopback endpoints only.
- Optional VITS: isolated Python 3.10/3.11 runtime set in BORODUB_PYTHON_VITS, engine/requirements-vits.txt, and local best_model.pth/config.json/speakers.pth under %APPDATA%/studio.rainy.borodub/models/vits.
- Optional OronTTS: Python 3.12 set in BORODUB_PYTHON_ORON, engine/requirements-oron.txt, model.safetensors, vocab.txt, male/female WAV+TXT references and a local Vocos vocoder folder under %APPDATA%/studio.rainy.borodub/models/oron.

## Pinned model revisions\n- Mongolian VITS: `Bokhbat/mongolian-vits-tts` revision `61ec0fb022be472719954a2ee29949da33c32cfd`; checkpoint SHA-256 `3b58dc4f2481a9338a0679e9bb15c22d5c5ad785deb270796cc4abe7f58f47b4`.\n- OronTTS: `btsee/oron-tts` revision `86946b23a59753dc6a074f59a81dc717b4d18535`; model.safetensors SHA-256 `7c5c9f86c92ef22d62e9ca8e3d169e6f15c48d15f8fc7c517590091347d8997a`. Attribution and speaker-consent limits apply.\n\n## Commands
```powershell
python engine/borodub_worker.py probe "D:\Media\film.mp4"
python engine/borodub_worker.py process "D:\Media\film.mp4" ".borodub\artifacts"
python engine/borodub_worker.py translate transcript_source.json --model qwen2.5:7b
python engine/borodub_worker.py synthesize-batch vits segments.json ".borodub\dialogue" ".borodub\models\vits" --speaker "spk_0053"
python engine/borodub_worker.py render-dialogue segments.json ".borodub\dialogue-stem.wav"
python engine/borodub_worker.py mix ".borodub\dialogue-stem.wav" ".borodub\master.wav" --music ".borodub\music.wav"
python engine/borodub_worker.py make-srt segments.json ".borodub\subtitles.srt"
python engine/borodub_worker.py export "D:\Media\film.mp4" ".borodub\master.wav" ".borodub\final.mp4" --subtitles ".borodub\subtitles.srt"
```

## Implemented worker stages
- FFprobe media inspection.
- FFmpeg audio extraction to mono 16 kHz PCM WAV.
- Optional local faster-whisper ASR with segment/word timestamps.
- Optional local pyannote diarization and speaker-turn assignment.
- Loopback-only local Ollama translation.
- Local Mongolian VITS and OronTTS inference adapters; model weights are not included.
- Batch TTS loads the selected model once for multiple transcript lines.
- Timeline-based dialogue stem rendering with pitch-preserving atempo adjustment.
- Dialogue/music/effects mixing, side-chain ducking and 48 kHz 24-bit WAV master.
- SRT generation and H.264 MP4 mux/export.

## Known release gaps
- The UI's speaker and voice labels still require manual mapping; speaker-to-character identity is not inferred reliably.
- OronTTS has two fixed voices only. VITS has 78 speaker IDs; voice-data consent and quality must be audited.
- Forced alignment, per-word timing repair, source dialogue/music separation, project persistence/resume, model pack installer, and clean Windows end-to-end acceptance are not finished.
- The core Windows installer does not yet bundle Python, FFmpeg, model weights or all worker dependencies. Do not call the installer self-contained.
