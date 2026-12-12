# BoroDUB AI model selection — commercial release policy

Last reviewed: 2026-12-12. This is a candidate matrix, not a claim that every model is integrated or production-validated.

## Mongolian speech synthesis

### Primary benchmark candidate: Bokhbat/mongolian-vits-tts
- Model card: https://huggingface.co/Bokhbat/mongolian-vits-tts
- Model card declares Apache-2.0; VITS, Mongolian, multi-speaker, 78 speaker IDs, 22.05 kHz.
- The published checkpoint is about 1.04 GB, so it must be an optional voice pack, not part of the small installer.
- Evaluate speaker identity consistency, pronunciation, prosody, noise, and long-form stability. Fixed training speakers are not equivalent to consent-based arbitrary voice cloning.

### Secondary candidate: OronTTS
- Code: https://github.com/btsee/oron-tts
- Model card: https://huggingface.co/btsee/oron-tts
- Mongolian Khalkha Cyrillic F5-TTS fine-tune; two fixed voices (one male, one female); model card declares CC-BY-4.0.
- Promising Mongolian normalization and evaluation work. Verify model artifact, upstream dependency, attribution and redistribution terms before bundling.
- Public Common Voice 26 MN corpus documentation explicitly says contributors consented to speech research, not cloning of identifiable individual voices. Do not use it to clone named contributors.

### Research-only / reject for paid bundle
- Qwen3-TTS: Apache-2.0 source/model release, strong voice design and cloning, but its published language list is Chinese, English, Japanese, Korean, German, French, Russian, Portuguese, Spanish and Italian — Mongolian is not listed. Do not market it as Mongolian TTS.
- Meta MMS TTS Mongolian checkpoint: model card declares CC-BY-NC-4.0; not eligible for commercial product distribution.
- F5-TTS upstream: inspect exact pretrained checkpoint and dependency licenses; the upstream project's code license alone does not establish the weights' commercial rights.

## Speech recognition

- faster-whisper / CTranslate2 with Whisper multilingual checkpoints is the baseline for quality and broad language coverage; benchmark `small` for lightweight mode and `large-v3-turbo` for quality mode.
- whisper.cpp is a CPU-friendly alternative with quantized GGML/GGUF-style model variants; benchmark memory, speed and word error rate on Mongolian and target source languages.
- Meta Omnilingual ASR (Apache-2.0) is a research candidate for broad language coverage including low-resource languages. Benchmark the 300M/1B families before deciding whether its memory footprint is justified. It is not automatically the default.

## Speaker diarization

- pyannote.audio `speaker-diarization-community-1` is an offline-capable local candidate. The model card declares CC-BY-4.0 and requires acceptance of its access conditions before download. The installer must not silently download it or embed a user token. Provide an explicit model-pack installation flow and preserve attribution/terms.
- Benchmark overlap, background music, scene cuts, short lines and multiple speakers. Always allow manual speaker correction.

## Translation

- Qwen3 Instruct family (Apache-2.0) is a candidate for local context-aware translation. Use a quality profile (larger quantized model) and a fast profile (smaller quantized model). Evaluate source-language → Mongolian pairs with native-speaker review, terminology consistency and scene context.
- Do not use non-commercial NLLB weights in paid builds.
- Translation is always editable; never silently publish a machine translation as human-reviewed.

## Lightweight runtime policy

- Keep Tauri/Rust desktop shell separate from AI worker dependencies.
- Prefer ONNX Runtime, CTranslate2 and native runtimes when they provide validated speed/quality wins.
- Load models on demand; unload after tasks; enforce a configurable RAM/VRAM budget.
- Use quantization only after quality regression tests.
- The Core installer contains no large model weights. Downloadable/offline model packs include checksums and license manifests.

## Release gate

No model becomes a default or bundled artifact until its exact immutable revision, code license, weight license, dataset terms, commercial-use permission, redistribution permission, attribution, language support, model size, RAM/VRAM needs and benchmark results are recorded. If any license field is unknown, status is `manual-review` and the artifact is not bundled.