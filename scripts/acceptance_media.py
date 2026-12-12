#!/usr/bin/env python3
"""Synthetic media acceptance test for FFmpeg extraction, mastering and MP4 export."""
from __future__ import annotations
import argparse
import json
import shutil
import subprocess
from pathlib import Path


def call(args: list[str]) -> str:
    p = subprocess.run(args, check=True, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return p.stdout


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default=".borodub-test")
    args = parser.parse_args()
    ffmpeg, ffprobe = shutil.which("ffmpeg"), shutil.which("ffprobe")
    if not ffmpeg or not ffprobe:
        raise SystemExit("FFmpeg and FFprobe must be installed and available on PATH.")
    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    source = out / "synthetic-source.mp4"
    extracted = out / "dialogue.wav"
    master = out / "master-24bit.wav"
    final = out / "final.mp4"
    call([ffmpeg, "-y", "-f", "lavfi", "-i", "testsrc2=size=1280x720:rate=25:duration=4",
          "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=4",
          "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(source)])
    call([ffmpeg, "-y", "-i", str(source), "-map", "0:a:0", "-ac", "1", "-ar", "16000",
          "-c:a", "pcm_s16le", str(extracted)])
    call([ffmpeg, "-y", "-i", str(extracted), "-af", "loudnorm=I=-16:TP=-1.5:LRA=11",
          "-ar", "48000", "-c:a", "pcm_s24le", str(master)])
    call([ffmpeg, "-y", "-i", str(source), "-i", str(master), "-map", "0:v:0", "-map", "1:a:0",
          "-c:v", "libx264", "-preset", "ultrafast", "-crf", "22", "-c:a", "aac", "-b:a", "192k",
          "-shortest", "-movflags", "+faststart", str(final)])
    info = json.loads(call([ffprobe, "-v", "error", "-show_format", "-show_streams", "-of", "json", str(final)]))
    streams = info.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video"), None)
    audio = next((s for s in streams if s.get("codec_type") == "audio"), None)
    assert video and audio, "Final MP4 must contain video and audio streams"
    assert video.get("width") == 1280 and video.get("height") == 720, "Unexpected video dimensions"
    assert audio.get("sample_rate") == "48000", "Expected 48 kHz AAC output"
    result = {"passed": True, "source": str(source), "extracted_audio": str(extracted),
              "master_wav": str(master), "final_mp4": str(final),
              "duration_seconds": float(info["format"]["duration"]), "video_codec": video.get("codec_name"),
              "audio_codec": audio.get("codec_name"), "sample_rate": audio.get("sample_rate")}
    (out / "acceptance-result.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
