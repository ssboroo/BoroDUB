# Mongolian voice quality and research edition

## Distribution boundary

RainyDUB commercial installers must not include Kitten Student/Teacher or OmniVoice model weights, runtimes, auto-download entries or research-only features. Their model licenses are noncommercial. Higgs Audio v3 also requires a separate commercial license; do not advertise a paid offline voice feature based on it without that authorization. Its existing local engine is retained for evaluation, not certified for commercial distribution. No ElevenLabs parity is claimed.

## Candidates

- Kitten Student v2: Mongolian-specific ONNX, reported 587 MB portable core and ~539 MB RSS on the author's CPU; plain ONNX, not INT8. G2P is mandatory. Emotion is inherited from an authorized reference, not set by text.
- OmniVoice: 0.6B multilingual diffusion model; research-only weights. Use short, consented voice references with matching transcripts; compare CPU and CUDA. Test actual Khalkha pronunciation.
- Bokhbat/mongolian-vits-tts: Apache-2.0 model card, 78 fixed voices, 22.05 kHz; 1.04 GB training checkpoint. Evaluate native speech and verify data rights before adding to paid builds. No zero-shot/emotion capability demonstrated.
- OronTTS: model card CC-BY-4.0 but F5-TTS base weights have a noncommercial license. Resolve rights before shipping.
- Existing Higgs compact profile: per-line clean reference transfer already exists. Prior GPU allocation recovery does not prove Mongolian voice quality.

## Native listening gate

Use the same authorized speaker and source clip per comparison, with equal loudness. Grade pronunciation, meaning, emotion, timing and similarity separately on a 1–5 scale. Include numeral/date/currency expansion, negative statements, questions and emotional contrast. Check peak VRAM/RAM, RTF, failure rate and absence of dropped words. Do not report vendor benchmark numbers as RainyDUB measurements. Require original-language speakers, not just transcript matching.

Original held-out text:
- Calm: Сайн байна уу. Өнөөдөр тантай уулзсандаа баяртай байна.
- Joy: Үнэхээр гайхалтай! Бид чадлаа!
- Sadness: Би чамайг дахиж харахгүй гэж бодсонгүй.
- Anger: Яагаад надад үнэнээ хэлээгүй юм бэ?
- Fear: Чимээгүй байгаарай. Хэн нэгэн ирж байна.
- Surprise: Юу гэнэ ээ? Энэ үнэн гэж үү?
- Whisper: Надад ойртоод аяархан хэлээрэй.
- Numbers: Маргааш долоон цагт уулзъя. Үнэ нь зуун дөчин есөн мянган төгрөг.
- Negation: Би тэр мөнгийг аваагүй. Битгий буруу ойлгоорой.
- Dialogue: Тийм ээ, би ойлгосон. Харин чи өөрөө яах гэж байна?

Sources:
- https://huggingface.co/sergei10a/mongolian-tts-voice-clone-kitten-student
- https://huggingface.co/k2-fsa/OmniVoice
- https://huggingface.co/Bokhbat/mongolian-vits-tts
- https://huggingface.co/btsee/oron-tts
- https://github.com/SWivid/F5-TTS
- https://github.com/boson-ai/higgs-audio
