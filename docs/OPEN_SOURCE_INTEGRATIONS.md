# Open-source integration decisions

Reviewed: 2026-12-12. Upstream projects are dependencies or references, not proof that BoroDUB itself has integrated or validated them.

| Project | Upstream | Planned BoroDUB role | Decision / caveat |
|---|---|---|---|
| Dublaro | https://github.com/dngrs-dev/dublaro | Pipeline workflow reference: resumable jobs, timing repair, speaker voice routing, subtitles and audio mix | MIT. Reuse concepts; keep BoroDUB's typed pipeline and adapters independent. |
| OpenDub | https://github.com/estebanstifli/OpenDub | Windows desktop and media workflow reference | MIT application code; each bundled runtime/model keeps its own license. IndexTTS model terms need separate review. |
| faster-whisper | https://github.com/SYSTRAN/faster-whisper | Primary multilingual ASR adapter | CTranslate2 backend; benchmark small/int8 and large-v3-turbo on actual target hardware and Mongolian source audio. |
| whisper.cpp | https://github.com/ggml-org/whisper.cpp | CPU/quantized ASR fallback | Keep as optional fallback if faster-whisper packaging is too heavy. |
| pyannote.audio | https://github.com/pyannote/pyannote-audio | Speaker diarization | Optional pack; gated model access/terms, no embedded HF token. Manual speaker correction remains required. |
| OronTTS | https://github.com/btseee/oron-tts | Two fixed Mongolian Khalkha voices; local F5-TTS inference adapter | CC-BY-4.0 model card; attribution required. Two voices only; no native-speaker listening test reported and output bandwidth about 8 kHz. Contributors did not consent to cloning their individual voices. Not arbitrary voice cloning. |
| Bokhbat Mongolian VITS | https://huggingface.co/Bokhbat/mongolian-vits-tts | Multi-speaker Mongolian VITS local adapter | Model card says Apache-2.0; 78 speaker IDs, 22.05 kHz, about 1.04 GB checkpoint. Audit speaker-data consent and benchmark the actual checkpoint. |
| Omnilingual ASR | https://github.com/facebookresearch/omnilingual-asr | Low-resource-language ASR benchmark | Optional research path; measure accuracy and RAM before default use. |
| FFmpeg | https://ffmpeg.org/ | Probe, decode, resample, mix, encode and mux | Pin builds, record build configuration and license obligations; use LGPL-compatible build unless GPL components are deliberately enabled. |
| Ollama / llama.cpp | https://github.com/ollama/ollama / https://github.com/ggml-org/llama.cpp | Local translation runtime | Loopback-only by default; model weights must have commercial redistribution permission or be user-downloaded. |

| Coqui TTS | https://github.com/coqui-ai/TTS | Mongolian VITS inference runtime | Pin 0.22.0 in an isolated Python 3.10/3.11 environment; weights/config/speaker map remain separate. |\n\n## Recommended profiles

- **Lite / CPU:** FFmpeg + faster-whisper small/int8; local 3B–7B quantized translation only if RAM allows; fixed Mongolian voices; sequential inference and explicit model unload.
- **Balanced / NVIDIA:** faster-whisper small or medium on CUDA; local 7B–8B quantized translation; optional diarization; Mongolian TTS model pack.
- **Quality:** large-v3-turbo or benchmarked multilingual ASR, diarization + manual review, stronger local translation, best validated Mongolian TTS pack, 48 kHz mastering.

Never claim all languages are equally supported: report tested language pairs and confidence. Character voice assignment is currently manual. Do not claim arbitrary voice cloning. Any future cloning feature must require user-supplied/authorized reference audio and explicit consent.
