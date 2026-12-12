# BoroDUB release gates

## Product quality
- Native Mongolian pronunciation reviewed by multiple native listeners.
- At least 10 distinct licensed voice profiles validated for speaker consistency before advertising a 10+ voice pack.
- Speaker diarization reviewed on multi-speaker, overlap and music-heavy scenes.
- Translation checked for context, names, idiom and Mongolian grammar.
- Dialogue timing checked against source speech; no extreme time-stretch artifacts.
- Master export checked for clipping, loudness, sample rate, channel layout and A/V sync.

## Performance
- Cold start and idle memory measured on clean Windows 10/11 systems.
- CPU-only and NVIDIA GPU profiles measured separately.
- Peak RAM/VRAM tracked per model pack.
- 90-minute source test, pause/resume and recovery after worker crash.
- Model loading/unloading and cache eviction verified.

## Offline and security
- Disable network after model installation and rerun every core workflow.
- Verify model SHA-256 before loading.
- No tokens or credentials embedded in application or model pack.
- Projects stay local unless user explicitly exports or shares them.
- Voice cloning requires recorded consent and a visible permission record.

## Distribution
- Windows installer tested on clean VM.
- Third-party notices, SBOM, model manifests and licenses included.
- No artifact with unknown or non-commercial terms is bundled.
- Installer size and model-pack sizes measured and published separately.