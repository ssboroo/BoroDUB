# BoroDUB AI model selection — commercial release policy

Last reviewed: 2026-12-12. Candidate matrix only; integration does not imply production validation.

## Mongolian speech synthesis

### Multi-speaker benchmark candidate: Bokhbat/mongolian-vits-tts
- Model card: https://huggingface.co/Bokhbat/mongolian-vits-tts
- Model card declares Apache-2.0; Mongolian VITS, 78 speaker IDs, 22.05 kHz.
- Checkpoint is about 1.04 GB. Keep it as an optional model pack, never in the small core installer.
- Speaker-data provenance and consent are not fully documented in the card. Do not market arbitrary speaker cloning or redistribute until the data/voice rights are cleared.
- The adapter expects a local pack containing best_model.pth, config.json and speakers.pth.

### Fixed-voice benchmark candidate: OronTTS
- Source: https://github.com/btseee/oron-tts
- Model card: https://huggingface.co/btsee/oron-tts
- The current model card declares CC-BY-4.0 and describes a 0.3B F32 F5-TTS fine-tune with two fixed voices (male/female).
- The card reports self-reported CER 0.056/0.063 and UTMOS about 2.95–2.98, but explicitly says no native-speaker listening test has been run; it also reports output bandwidth around 8 kHz rather than full-band. Do not treat these scores as independent quality certification.
- The model card says Common Voice contributors consented to speech research, not cloning their individual voices. Treat OronTTS as two fixed TTS presets only; never present it as permission to clone arbitrary people.
- CC-BY-4.0 requires attribution. Before commercial redistribution, pin the exact weight revision, audit F5-TTS and Vocos dependencies, and retain attribution. The fully local pack must include model.safetensors, vocab.txt, male/female reference WAV+TXT, and a local Vocos vocoder folder.

### Not a Mongolian default
- Qwen3-TTS: its published language list does not include Mongolian. Do not market it as Mongolian TTS without a separately validated fine-tune.
- Meta MMS TTS Mongolian: model card declares CC-BY-NC-4.0; exclude from paid commercial bundle.

## Speech recognition

- faster-whisper / CTranslate2 with multilingual Whisper checkpoints is the baseline. The worker accepts only a local model directory via BORODUB_ASR_MODEL_PATH; it never downloads a model implicitly.
- whisper.cpp is a CPU/quantized fallback candidate; benchmark memory, speed and Mongolian CER before choosing.
- Meta Omnilingual ASR is a broad-coverage research candidate. Benchmark the 300M/1B families before deciding whether the memory footprint is justified.

## Speaker diarization

- pyannote.audio speaker-diarization-community-1 is an optional local pack. Its model card requires acceptance of access conditions; do not embed user tokens or silently download it.
- Benchmark overlap, background music, scene cuts, short lines and multiple speakers. Always allow manual speaker correction.

## Translation

- Local Ollama is currently supported as a loopback-only adapter. The model itself must be pre-downloaded and have commercial redistribution rights before inclusion in a paid pack.
- Translation is editable; never silently publish machine translation as human-reviewed.

## Runtime policy

- Keep Tauri/Rust desktop shell separate from AI worker dependencies.
- Load models on demand; unload after tasks; enforce configurable RAM/VRAM budgets.
- The core installer contains no large model weights. Optional model packs are installed locally with immutable revisions, checksums and license manifests.
- VITS runtime uses an isolated Python 3.10/3.11 environment. OronTTS currently requires Python 3.12 according to its upstream package metadata. Do not combine conflicting runtimes.

## Release gate

No model becomes a default or bundled artifact until exact revision, code and weight licenses, dataset terms, commercial-use and redistribution permissions, attribution, tested language support, model size, RAM/VRAM requirements and benchmark results are recorded. Unknown rights mean manual review and no bundling.
