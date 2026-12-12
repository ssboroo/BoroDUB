# BoroDUB end-to-end acceptance

## Automated media pipeline test
Run on a machine with FFmpeg and FFprobe installed:
```powershell
python scripts/acceptance_media.py --out .borodub-test
```
The test creates a synthetic video/audio fixture, probes it, extracts a 16 kHz WAV, creates a 48 kHz 24-bit master, exports MP4 and verifies the final streams. It does not validate ASR accuracy or Mongolian TTS quality.

## Real speech acceptance fixture
A release candidate must also be tested with a rights-cleared 2–5 minute Mongolian dialogue clip:
- at least 2 speakers, one overlap, background music, quiet and loud speech;
- transcript manually verified by a native speaker;
- WER/CER and timestamp drift measured against ground truth;
- speaker diarization checked per turn, including overlap;
- all edits saved/reloaded without timing loss;
- dubbed speech does not clip, truncate or exceed target duration;
- SRT/VTT timestamps stay within ±100 ms after export;
- final MP4 fully decodes and matches source duration within one frame/audio packet;
- 24-bit 48 kHz WAV master passes loudness, true-peak and silence checks;
- repeat on CPU-only and NVIDIA GPU profiles;
- disconnect network and repeat to confirm no inference/download request occurs.

## Release blockers
No release if any model silently downloads, a remote endpoint receives media, license provenance is unknown, the export drops source video, or any stage silently loses transcript/timing edits.
