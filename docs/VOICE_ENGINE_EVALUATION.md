# Mongolian voice engine bake-off

Do not choose OronTTS or Mongolian VITS from a model card alone. Run both on the same 30–50 Mongolian Khalkha lines, including names, numbers, long vowels, loan words, questions, emotional dialogue and fast speech.

## Candidates
- OronTTS: https://github.com/btsee/oron-tts — two fixed Khalkha voices; audit F5-TTS upstream and exact checkpoint license/redistribution before bundling.
- Mongolian VITS: https://huggingface.co/Bokhbat/mongolian-vits-tts — multi-speaker checkpoint; model card declares Apache-2.0. Confirm actual checkpoint revision and artifact rights.

## Benchmark protocol
1. Use the same normalized text, punctuation, voice gender/role and target speaking rate.
2. Generate each line 3 times; preserve raw 24/48 kHz WAV masters.
3. Match file names across engines so reviewers compare identical lines.
4. Run `python scripts/benchmark_voice_samples.py --oron samples/oron --vits samples/vits`.
5. Conduct a blind review by at least 3 native Mongolian listeners. Score pronunciation, naturalness, prosody/emotion, voice consistency, artifacts and intelligibility from 1–5.
6. Measure real-time factor (generation seconds / audio seconds), peak RAM/VRAM, startup time, cold start and long-run stability on the target Windows PC.
7. Pick the default only after blind listening + objective metrics + license verification. Do not claim one is best without these results.

The included script checks duration, RMS, peak, near-silence and clipping. Those are technical checks only; they cannot measure acting, intelligibility or naturalness.
