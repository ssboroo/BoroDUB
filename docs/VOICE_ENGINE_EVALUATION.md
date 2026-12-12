# Mongolian voice engine bake-off

Do not choose from model cards alone. Current evidence:

- OronTTS (https://huggingface.co/btsee/oron-tts; https://github.com/btseee/oron-tts): released F5-TTS fine-tune, CC-BY-4.0, two fixed voices (male/female), 0.3B F32. The card reports CER 0.056/0.063 and UTMOS ~2.95–2.98, but these are self-reported and it explicitly says no native-speaker listening test has been run. It reports wideband output around 8 kHz, not full-band. Its reference voices derive from public corpora whose contributors did not consent to cloning their individual voices. Treat it as fixed-voice TTS, never as arbitrary voice-cloning permission. Attribution is required. Verify current weights and dependency terms before commercial redistribution.
- Mongolian VITS (https://huggingface.co/Bokhbat/mongolian-vits-tts): Apache-2.0 declared, 78 speaker IDs, 22.05 kHz, best_model.pth about 1.04 GB plus config and speaker map. First candidate to benchmark for multiple stable character presets. Audit speaker-data consent and exact artifact revision before bundling.

## Benchmark protocol
1. Use the same 30–50 Khalkha lines, including names, numbers, long vowels, loan words, questions, emotional dialogue and fast speech.
2. Generate each line 3 times; preserve raw WAV masters.
3. Match file names across engines so reviewers compare identical lines.
4. Run python scripts/benchmark_voice_samples.py --oron samples/oron --vits samples/vits.
5. Conduct a blind review by at least 3 native Mongolian listeners. Score pronunciation, naturalness, prosody/emotion, voice consistency, artifacts and intelligibility from 1–5.
6. Measure real-time factor, peak RAM/VRAM, startup time, cold start and long-run stability on the target Windows PC.
7. Pick the default only after blind listening + objective metrics + license verification.

The script checks duration, RMS, peak, near-silence and clipping. It cannot measure acting, intelligibility or naturalness. No winner is selected until real generated samples are reviewed.
