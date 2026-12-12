#!/usr/bin/env python3
"""Objective signal checks for matched OronTTS and Mongolian VITS sample WAVs.
This does not score naturalness or pronunciation; native-speaker blind review is mandatory.
"""
from __future__ import annotations
import argparse, csv, json, math, shutil, subprocess, tempfile, wave
from pathlib import Path
from array import array


def measure(path: Path) -> dict:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("FFmpeg required on PATH")
    with tempfile.TemporaryDirectory() as temp:
        pcm = Path(temp) / "normalized.wav"
        subprocess.run([ffmpeg, "-v", "error", "-y", "-i", str(path), "-ac", "1", "-ar", "48000",
                        "-c:a", "pcm_s16le", str(pcm)], check=True)
        with wave.open(str(pcm), "rb") as wav:
            raw = wav.readframes(wav.getnframes())
            samples = array("h")
            samples.frombytes(raw)
            if __import__("sys").byteorder != "little":
                samples.byteswap()
            n = len(samples)
            peak = max((abs(x) for x in samples), default=0) / 32768
            mean_square = sum(x*x for x in samples) / max(n, 1)
            rms = math.sqrt(mean_square) / 32768
            silence = sum(1 for x in samples if abs(x) < 327) / max(n, 1)
            clipping = sum(1 for x in samples if abs(x) >= 32700) / max(n, 1)
            return {
                "duration_sec": round(n / 48000, 3),
                "sample_rate_hz": 48000,
                "rms_dbfs": round(20 * math.log10(max(rms, 1e-9)), 2),
                "peak_dbfs": round(20 * math.log10(max(peak, 1e-9)), 2),
                "silence_ratio": round(silence, 4),
                "clipping_ratio": round(clipping, 6),
            }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--oron", required=True, help="Folder of OronTTS WAV samples")
    ap.add_argument("--vits", required=True, help="Folder of Mongolian VITS WAV samples")
    ap.add_argument("--out", default="voice-benchmark")
    args = ap.parse_args()
    folders = {"OronTTS": Path(args.oron), "Mongolian-VITS": Path(args.vits)}
    rows = []
    for engine, folder in folders.items():
        for file in sorted(folder.glob("*.wav")):
            rows.append({"engine": engine, "sample": file.name, **measure(file)})
    if not rows:
        raise SystemExit("No WAV samples found.")
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    with (out / "objective-metrics.csv").open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    (out / "objective-metrics.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"samples": len(rows), "csv": str(out / "objective-metrics.csv"),
                      "json": str(out / "objective-metrics.json"),
                      "note": "These metrics do not rank naturalness, pronunciation or acting. Run a blind native-speaker listening panel."}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
