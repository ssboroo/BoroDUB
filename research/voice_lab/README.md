# RainyDUB Voice Lab — NONCOMMERCIAL RESEARCH ONLY

This branch is deliberately separate from main, website sale and public production installer. No Kitten/OmniVoice weight or runtime is staged by build-rainydub.ps1. The research Rust adapter selects an external, separately prepared local worker via environment variables. Do not merge it into the paid branch. Use only recordings of your own voice or voices with explicit permission.

## Windows 11

From a checkout of research/voice-lab, with Python 3.12 installed:

```powershell
.\research\voice_lab\prepare.ps1 -Engine kitten -Root C:\RainyVoiceLab -NonCommercial
.\research\voice_lab\prepare.ps1 -Engine omnivoice -Root C:\RainyVoiceLab -Device cuda -NonCommercial
```

Kitten is ONNX CPU-only. OmniVoice can use CPU or CUDA (RTX 4060, 8 GB VRAM: benchmark required). Both use a separate venv, and model downloads are pinned and verified. A research build of the application is needed for the next command:

```powershell
.\research\voice_lab\launch.ps1 -Engine kitten -Root C:\RainyVoiceLab -Exe C:\RainyVoiceLab\RainyDUB.exe -NonCommercial -ConsentedReferences
```

Switch engine by closing RainyDUB and launching with the other engine. Select the ordinary local voice mode, Mongolian output and source voice cloning, not a cloud voice. The experimental Rust path is only enabled when the explicit environment variables are set. A research-only worker process exits after each line to bound memory; startup per line is slower than a persistent inference server. The worker has a 10-minute line timeout. A failed line remains a failure, not a silent replacement.

## Actual local Kitten smoke test

All three pinned ONNX files were downloaded and SHA-256 verified (613,377,809 bytes). An original artificial Flite voice reference (not an identifiable person's voice) was used solely for functional testing. Five separate Mongolian clips were successfully rendered (24 kHz mono, PCM16):
- Calm: 4.675 s (8.01 s first inference, 4.27 s model load)
- Joy text: 3.325 s (4.39 s)
- Sad text: 3.850 s (3.85 s)
- Anger text: 3.900 s (2.73 s)
- Number/currency text: 3.925 s (3.04 s)

Measured peak RSS for four clips using a reused model: 840.65 MiB. These are smoke tests, not emotion or pronunciation scores; the synthetic reference is not emotional. OmniVoice local adapter uses the official API but has not yet been run end-to-end. Windows Rust/installer and human listener evaluation are pending. No ElevenLabs equivalence claimed.

Model weights: CC-BY-NC-4.0. See docs/MONGOLIAN_VOICE_QUALITY.md. Commercial export is not authorized by these licenses.

## Additional Mongolian research voices

- OronTTS (1.35 GB weights plus 54 MB Vocos): two fixed voices; choose -Speaker female or male. Strict Mongolian normalization and use_ema=False. F5 base rights must be verified before commercial deployment.
- Mongolian VITS (1.04 GB checkpoint): 78 registered speakers; choose -Speaker 0 through 77 (index). Apache-2.0 on model card; training-data and speaker rights still need verification. No voice cloning claim.
- Meta MMS (145 MB safetensors): single fixed Mongolian voice, CC-BY-NC-4.0. Not a paid model.

Use prepare.ps1 and launch.ps1 with -Engine oron, vits, or mms. For these three models the original speaker reference is not copied: fixed voice synthesis is intentional. CI generates a real WAV from each engine independently. The new models are unverified until respective smoke jobs pass; listening tests are separate.
