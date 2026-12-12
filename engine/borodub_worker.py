#!/usr/bin/env python3
"""BoroDUB local media worker. Optional AI dependencies are loaded only by their stages."""
from __future__ import annotations
import argparse, json, os, shutil, subprocess, sys, wave
from pathlib import Path
from typing import Any

def run(cmd: list[str]) -> str:
    p = subprocess.run(cmd, check=True, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return p.stdout

def executable(name: str, override: str | None = None) -> str:
    candidate = override or os.environ.get(f"BORODUB_{name.upper()}") or shutil.which(name)
    if not candidate:
        raise RuntimeError(f"{name} not found. Install the BoroDUB {name} runtime pack or add it to PATH.")
    return candidate

def probe(media: str) -> dict[str, Any]:
    ffprobe = executable("ffprobe")
    data = json.loads(run([ffprobe, "-v", "error", "-show_format", "-show_streams", "-of", "json", media]))
    streams = data.get("streams", [])
    return {
        "path": str(Path(media).resolve()),
        "format": data.get("format", {}).get("format_name"),
        "duration": float(data.get("format", {}).get("duration", 0) or 0),
        "size_bytes": int(data.get("format", {}).get("size", 0) or 0),
        "video": [{"codec": s.get("codec_name"), "width": s.get("width"), "height": s.get("height"),
                   "fps": s.get("avg_frame_rate"), "index": s.get("index")} for s in streams if s.get("codec_type") == "video"],
        "audio": [{"codec": s.get("codec_name"), "channels": s.get("channels"), "sample_rate": s.get("sample_rate"),
                   "language": s.get("tags", {}).get("language"), "index": s.get("index")} for s in streams if s.get("codec_type") == "audio"]
    }

def extract_audio(media: str, output: str) -> dict[str, Any]:
    ffmpeg = executable("ffmpeg")
    Path(output).parent.mkdir(parents=True, exist_ok=True)
    run([ffmpeg, "-y", "-i", media, "-map", "0:a:0", "-vn", "-ac", "1", "-ar", "16000",
         "-c:a", "pcm_s16le", output])
    with wave.open(output, "rb") as w:
        return {"path": str(Path(output).resolve()), "sample_rate": w.getframerate(),
                "channels": w.getnchannels(), "duration": w.getnframes() / w.getframerate()}

def transcribe(audio: str, model_name: str = "small", device: str = "auto", compute_type: str = "int8") -> dict[str, Any]:
    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise RuntimeError("ASR runtime missing. Install engine requirements: pip install -r engine/requirements-asr.txt") from exc
    model = WhisperModel(model_name, device=device, compute_type=compute_type)
    segments, info = model.transcribe(audio, beam_size=5, vad_filter=True, word_timestamps=True)
    rows = []
    for seg in segments:
        rows.append({"start": float(seg.start), "end": float(seg.end), "text": seg.text.strip(),
                     "language": info.language, "words": [{"start": float(w.start), "end": float(w.end),
                     "word": w.word, "probability": float(w.probability)} for w in (seg.words or [])]})
    return {"language": info.language, "language_probability": float(info.language_probability), "segments": rows}

def translate_ollama(segments: list[dict[str, Any]], model: str = "qwen2.5:7b", endpoint: str = "http://127.0.0.1:11434") -> list[dict[str, Any]]:
    # Local-only endpoint. No remote fallback is permitted.
    import urllib.request
    translated = []
    for item in segments:
        prompt = ("Translate the dialogue into natural spoken Mongolian (Khalkha Cyrillic). "
                  "Preserve meaning, names, tone and speaker intent. Return only the translation.\n\n" + item["text"])
        payload = json.dumps({"model": model, "prompt": prompt, "stream": False,
                              "options": {"temperature": 0.2}}).encode()
        req = urllib.request.Request(endpoint.rstrip("/") + "/api/generate", data=payload,
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=180) as response:
            result = json.loads(response.read().decode("utf-8"))
        translated.append({**item, "translation": result.get("response", "").strip()})
    return translated

def main() -> int:
    parser = argparse.ArgumentParser(description="BoroDUB offline media worker")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("probe"); p.add_argument("media")
    p = sub.add_parser("extract"); p.add_argument("media"); p.add_argument("output")
    p = sub.add_parser("transcribe"); p.add_argument("audio"); p.add_argument("--model", default="small")
    p.add_argument("--device", default="auto"); p.add_argument("--compute-type", default="int8")
    p = sub.add_parser("process"); p.add_argument("media"); p.add_argument("output_dir"); p.add_argument("--model", default="small")\n    p.add_argument("--device", default="auto"); p.add_argument("--compute-type", default="int8")\n    p = sub.add_parser("translate"); p.add_argument("transcript_json"); p.add_argument("--model", default="qwen2.5:7b")
    p.add_argument("--endpoint", default="http://127.0.0.1:11434")
    args = parser.parse_args()
    try:
        if args.command == "probe": result = probe(args.media)
        elif args.command == "extract": result = extract_audio(args.media, args.output)
        elif args.command == "transcribe": result = transcribe(args.audio, args.model, args.device, args.compute_type)
        else:
            with open(args.transcript_json, encoding="utf-8") as f: source = json.load(f)
            result = {"segments": translate_ollama(source["segments"], args.model, args.endpoint)}
        print(json.dumps({"ok": True, "result": result}, ensure_ascii=False))
        return 0
    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2

if __name__ == "__main__":
    raise SystemExit(main())
