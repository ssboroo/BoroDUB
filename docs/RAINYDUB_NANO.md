# RainyDUB Nano
Default translation uses the owner's RAINY LLM Qwen3-4B Q4_K_M GGUF (2,497,288,544 bytes, pinned revision and SHA-256), through the existing local llama.cpp engine. Text-only: do not attach a Gemma projector to Qwen. Default audio synthesis uses Higgs Q4_K_M (4.09 GB) pending a smaller Mongolian voice-cloning engine. Existing previously downloaded files remain intact; larger models are optional legacy quality choices. No cloud upload.

## Further model migration
- Rainydive's Blgn94/whisper-small-mn-v3 Q5_0 (Apache-2.0) and Moonshine MN are candidates for Mongolian **source** speech; keep multilingual recognition for other source languages. Need timestamp, segmentation, speaker and real audio regression tests.
- Rainy Lens Argos Mongolian FP16 (132 MB per direction, GPL-3.0 model card) is a candidate for EN↔MN only; do not ship until license compliance and dialogue quality benchmarks are completed.
- Rainydive Sonur ONNX voice (~3.2 MB) is a candidate for fixed Mongolian narration; redistribution rights must be verified. Does not replace speaker cloning without testing.
- OronTTS CC-BY-4.0 voice cloning (~1.35 GB weights) is a candidate for a separate local inference worker. Validate dependencies, voice rights, pronunciation, and RAM before adopting.
- Keep the existing per-stage checkpoints and only load one heavy model at a time. Measure peak physical RAM, Windows commit, VRAM, and total install size on 8 GB VRAM/16 GB RAM and CPU-only hardware. No claim of these candidates being integrated or benchmarked yet.
