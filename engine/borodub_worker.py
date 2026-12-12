#!/usr/bin/env python3
"""BoroDUB local-only media worker. No model is downloaded implicitly."""
from __future__ import annotations
import argparse
import json
import os
import shutil
import subprocess
import sys
import wave
from pathlib import Path
from typing import Any


def run(cmd: list[str]) -> str:
    p = subprocess.run(cmd, check=True, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return p.stdout


def executable(name: str) -> str:
    candidate = os.environ.get(f"BORODUB_{name.upper()}") or shutil.which(name)
    if not candidate:
        raise RuntimeError(f"{name} not found. Install the BoroDUB {name} runtime pack or add it to PATH.")
    return candidate


def probe(media: str) -> dict[str, Any]:
    data = json.loads(run([executable("ffprobe"), "-v", "error", "-show_format", "-show_streams", "-of", "json", media]))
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
    Path(output).parent.mkdir(parents=True, exist_ok=True)
    run([executable("ffmpeg"), "-y", "-i", media, "-map", "0:a:0", "-vn", "-ac", "1", "-ar", "16000",
         "-c:a", "pcm_s16le", output])
    with wave.open(output, "rb") as w:
        return {"path": str(Path(output).resolve()), "sample_rate": w.getframerate(),
                "channels": w.getnchannels(), "duration": w.getnframes() / w.getframerate()}


def transcribe(audio: str, model_path: str | None = None, device: str = "auto",
               compute_type: str = "int8") -> dict[str, Any]:
    local_model = model_path or os.environ.get("BORODUB_ASR_MODEL_PATH")
    if not local_model or not Path(local_model).is_dir():
        raise RuntimeError("ASR model pack local хавтсанд алга. BORODUB_ASR_MODEL_PATH тохируулна уу. Worker автоматаар интернэтээс model татахгүй.")
    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise RuntimeError("ASR runtime missing. Install with: pip install -r engine/requirements-asr.txt") from exc
    model = WhisperModel(str(Path(local_model).resolve()), device=device, compute_type=compute_type)
    segments, info = model.transcribe(audio, beam_size=5, vad_filter=True, word_timestamps=True)
    rows = []
    for seg in segments:
        rows.append({"start": float(seg.start), "end": float(seg.end), "text": seg.text.strip(),
                     "language": info.language, "speaker": None,
                     "words": [{"start": float(word.start), "end": float(word.end), "word": word.word,
                                "probability": float(word.probability)} for word in (seg.words or [])]})
    return {"language": info.language, "language_probability": float(info.language_probability), "segments": rows}


def diarize_audio(audio: str, model_path: str) -> dict[str, Any]:
    if not Path(model_path).exists():
        raise RuntimeError("Diarization model pack local замд олдсонгүй.")
    try:
        from pyannote.audio import Pipeline
        import torch
    except ImportError as exc:
        raise RuntimeError("Diarization pack missing. Install engine/requirements-diarization.txt") from exc
    pipeline = Pipeline.from_pretrained(model_path)
    if torch.cuda.is_available():
        pipeline.to(torch.device("cuda"))
    annotation = pipeline(audio)
    turns = []
    for segment, _, speaker in annotation.itertracks(yield_label=True):
        turns.append({"start": float(segment.start), "end": float(segment.end), "speaker": str(speaker)})
    return {"turns": turns, "speakers": sorted({x["speaker"] for x in turns})}


def assign_speakers(segments: list[dict[str, Any]], turns: list[dict[str, Any]]) -> list[dict[str, Any]]:
    assigned = []
    for seg in segments:
        midpoint = (seg["start"] + seg["end"]) / 2
        candidates = [turn for turn in turns if turn["start"] <= midpoint <= turn["end"]]
        assigned.append({**seg, "speaker": candidates[0]["speaker"] if candidates else None})
    return assigned


def process_media(media: str, output_dir: str, model_path: str | None = None,
                  device: str = "auto", compute_type: str = "int8") -> dict[str, Any]:
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    metadata = probe(media)
    if not metadata["audio"]:
        raise RuntimeError("Энэ видео файлд audio stream алга.")
    audio = extract_audio(media, str(out / "source_16k_mono.wav"))
    result: dict[str, Any] = {"media": metadata, "audio": audio, "transcription": None,
                              "stage": "audio-extracted", "warnings": []}
    try:
        transcript = transcribe(audio["path"], model_path, device, compute_type)
        diarization_model = os.environ.get("BORODUB_DIARIZATION_MODEL")
        if diarization_model:
            diarization = diarize_audio(audio["path"], diarization_model)
            transcript["segments"] = assign_speakers(transcript["segments"], diarization["turns"])
            result["diarization"] = diarization
        result["transcription"] = transcript
        result["stage"] = "transcribed"
        (out / "transcript_source.json").write_text(json.dumps(transcript, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception as exc:
        result["warnings"].append(str(exc))
    return result


def list_vits_voices(model_dir: str) -> list[str]:
    root = Path(model_dir)
    required = [root / "best_model.pth", root / "config.json", root / "speakers.pth"]
    if not all(p.is_file() for p in required):
        raise RuntimeError("VITS model pack-д best_model.pth, config.json, speakers.pth шаардлагатай.")
    try:
        from TTS.utils.synthesizer import Synthesizer
    except ImportError as exc:
        raise RuntimeError("VITS runtime missing. Install engine/requirements-vits.txt") from exc
    import torch
    synth = Synthesizer(str(required[0]), str(required[1]), str(required[2]), use_cuda=torch.cuda.is_available())
    return list(getattr(synth.tts_model.speaker_manager, "speaker_names", None) or [])


def synthesize_vits(text: str, output: str, model_dir: str, speaker: str) -> dict[str, Any]:
    root = Path(model_dir)
    required = [root / "best_model.pth", root / "config.json", root / "speakers.pth"]
    if not all(p.is_file() for p in required):
        raise RuntimeError("VITS model pack-д best_model.pth, config.json, speakers.pth шаардлагатай.")
    try:
        from TTS.utils.synthesizer import Synthesizer
    except ImportError as exc:
        raise RuntimeError("VITS runtime missing. Install engine/requirements-vits.txt") from exc
    import torch
    synth = Synthesizer(str(required[0]), str(required[1]), str(required[2]), use_cuda=torch.cuda.is_available())
    voices = list(getattr(synth.tts_model.speaker_manager, "speaker_names", None) or [])
    if speaker not in voices:
        raise RuntimeError("Тухайн VITS speaker ID model pack-д байхгүй.")
    wav = synth.tts(text, speaker_name=speaker)
    Path(output).parent.mkdir(parents=True, exist_ok=True)
    synth.save_wav(wav, output)
    return {"path": str(Path(output).resolve()), "engine": "mongolian-vits", "speaker": speaker}


def synthesize_oron(text: str, output: str, model_dir: str, voice: str = "female") -> dict[str, Any]:
    root = Path(model_dir)
    if voice not in ("male", "female"):
        raise RuntimeError("OronTTS voice male эсвэл female байх ёстой.")
    checkpoint, vocab = root / "model.safetensors", root / "vocab.txt"
    vocoder = Path(os.environ.get("BORODUB_ORON_VOCODER_PATH", str(root / "vocos-mel-24khz")))
    reference, reference_text = root / "voices" / f"{voice}.wav", root / "voices" / f"{voice}.txt"
    if not all(p.is_file() for p in (checkpoint, vocab, reference, reference_text)) or not vocoder.is_dir():
        raise RuntimeError("OronTTS pack-д model.safetensors, vocab.txt, voices болон local vocos-mel-24khz folder шаардлагатай.")
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
    try:
        import soundfile as sf
        from f5_tts.api import F5TTS
        from oron_tts.text import MongolianNormalizer
    except ImportError as exc:
        raise RuntimeError("OronTTS runtime missing. Install engine/requirements-oron.txt") from exc
    normalized = MongolianNormalizer().normalize(text, strict=True)
    tts = F5TTS(model="F5TTS_v1_Base", ckpt_file=str(checkpoint), vocab_file=str(vocab), use_ema=False, vocoder_local_path=str(vocoder))
    wav, sample_rate, _ = tts.infer(
        ref_file=str(reference), ref_text=reference_text.read_text(encoding="utf-8").strip(),
        gen_text=normalized, nfe_step=32, cfg_strength=2.0, sway_sampling_coef=-1.0, seed=0)
    Path(output).parent.mkdir(parents=True, exist_ok=True)
    sf.write(output, wav, sample_rate)
    return {"path": str(Path(output).resolve()), "engine": "oron-tts", "voice": voice,
            "sample_rate": int(sample_rate), "normalized_text": normalized}


def synthesize(engine: str, text: str, output: str, model_dir: str, speaker: str) -> dict[str, Any]:
    if not text.strip():
        raise RuntimeError("Синтезлэх текст хоосон байна.")
    if engine == "vits":
        return synthesize_vits(text, output, model_dir, speaker)
    if engine == "oron":
        return synthesize_oron(text, output, model_dir, speaker)
    raise RuntimeError("Дэмжигдээгүй TTS engine. vits эсвэл oron сонгоно уу.")


def synthesize_batch(engine: str, segments: list[dict[str, Any]], output_dir: str,
                    model_dir: str, default_voice: str) -> dict[str, Any]:
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    results = []
    if engine == "vits":
        root = Path(model_dir)
        required = [root / "best_model.pth", root / "config.json", root / "speakers.pth"]
        if not all(p.is_file() for p in required):
            raise RuntimeError("VITS model pack дутуу байна.")
        try:
            from TTS.utils.synthesizer import Synthesizer
        except ImportError as exc:
            raise RuntimeError("VITS runtime missing. Install engine/requirements-vits.txt") from exc
        import torch
        synth = Synthesizer(str(required[0]), str(required[1]), str(required[2]), use_cuda=torch.cuda.is_available())
        voices = list(getattr(synth.tts_model.speaker_manager, "speaker_names", None) or [])
        for index, item in enumerate(segments):
            voice = item.get("voice") or default_voice
            if voice not in voices:
                raise RuntimeError(f"VITS voice ID олдсонгүй: {voice}")
            target = out / f"line_{int(item.get('id', index)):05d}.wav"
            synth.save_wav(synth.tts(item["text"], speaker_name=voice), str(target))
            results.append({"id": item.get("id", index), "voice": voice, "path": str(target.resolve())})
    elif engine == "oron":
        root = Path(model_dir)
        checkpoint, vocab = root / "model.safetensors", root / "vocab.txt"
        vocoder = Path(os.environ.get("BORODUB_ORON_VOCODER_PATH", str(root / "vocos-mel-24khz")))
        if not all(p.is_file() for p in (checkpoint, vocab)) or not vocoder.is_dir():
            raise RuntimeError("OronTTS pack-д model.safetensors, vocab.txt болон local vocoder folder шаардлагатай.")
        os.environ["HF_HUB_OFFLINE"] = "1"
        os.environ["TRANSFORMERS_OFFLINE"] = "1"
        os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
        try:
            import soundfile as sf
            from f5_tts.api import F5TTS
            from oron_tts.text import MongolianNormalizer
        except ImportError as exc:
            raise RuntimeError("OronTTS runtime missing. Install engine/requirements-oron.txt") from exc
        normalizer = MongolianNormalizer()
        tts = F5TTS(model="F5TTS_v1_Base", ckpt_file=str(checkpoint), vocab_file=str(vocab), use_ema=False, vocoder_local_path=str(vocoder))
        for index, item in enumerate(segments):
            voice = item.get("voice") or default_voice or "female"
            if voice not in ("male", "female"):
                raise RuntimeError("OronTTS voice male эсвэл female байх ёстой.")
            ref = root / "voices" / f"{voice}.wav"
            ref_text = root / "voices" / f"{voice}.txt"
            if not ref.is_file() or not ref_text.is_file():
                raise RuntimeError(f"OronTTS {voice} reference voice pack дутуу.")
            normalized = normalizer.normalize(item["text"], strict=True)
            wav, sr, _ = tts.infer(ref_file=str(ref), ref_text=ref_text.read_text(encoding="utf-8").strip(),
                gen_text=normalized, nfe_step=32, cfg_strength=2.0, sway_sampling_coef=-1.0, seed=0)
            target = out / f"line_{int(item.get('id', index)):05d}.wav"
            sf.write(str(target), wav, sr)
            results.append({"id": item.get("id", index), "voice": voice, "path": str(target.resolve()), "sample_rate": int(sr)})
    else:
        raise RuntimeError("Дэмжигдээгүй TTS engine.")
    return {"generated": len(results), "items": results}


def translate_ollama(segments: list[dict[str, Any]], model: str = "qwen2.5:1.5b",
                     endpoint: str = "http://127.0.0.1:11434") -> list[dict[str, Any]]:
    """Translate dialogue in short context windows; output remains one row per source segment."""
    import urllib.request
    if not endpoint.startswith(("http://127.0.0.1", "http://localhost", "http://[::1]")):
        raise RuntimeError("Зөвхөн local Ollama endpoint зөвшөөрнө.")
    translated: list[dict[str, Any]] = []
    window_size = 6
    for offset in range(0, len(segments), window_size):
        window = segments[offset:offset + window_size]
        source_rows = [{"id": i, "speaker": row.get("speaker") or "unknown",
                        "time": [round(float(row.get("start", 0)), 2), round(float(row.get("end", 0)), 2)],
                        "text": row.get("text", "")} for i, row in enumerate(window)]
        prompt = (
            "You are a senior Mongolian film dubbing adapter. Translate every dialogue line into "
            "natural spoken Khalkha Mongolian in Cyrillic. This is a film, not a language exercise. "
            "Use the whole batch as context; preserve plot meaning, subtext, humor, relationships, "
            "names and each speaker's consistent voice. Do not translate literally when it sounds "
            "unnatural. Prefer concise performable lines that fit the source timing. Never add facts. "
            "Keep profanity and emotional force equivalent without making it harsher. "
            "For each line also infer emotion from: neutral, joy, sadness, anger, fear, sarcasm, "
            "surprise; and delivery from: normal, whisper, shout, crying, laughing. "
            "Return valid JSON only, exactly as {\"translations\":[{\"id\":0,\"translation\":\"...\","
            "\"emotion\":\"...\",\"delivery\":\"...\"}]}. Include every id once. "
            "Do not include explanations or source-language text.\n\n"
            + json.dumps({"dialogue": source_rows}, ensure_ascii=False)
        )
        payload = json.dumps({"model": model, "prompt": prompt, "stream": False, "format": "json",
                              "options": {"temperature": 0.25, "num_ctx": 4096}}).encode("utf-8")
        req = urllib.request.Request(endpoint.rstrip("/") + "/api/generate", data=payload,
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=300) as response:
                result = json.loads(response.read().decode("utf-8"))
            parsed = json.loads(result.get("response", "{}"))
            rows = parsed.get("translations", [])
            by_id = {int(row["id"]): row for row in rows if "id" in row}
            if len(by_id) != len(window):
                raise ValueError("translation response omitted one or more segment IDs")
            for i, source in enumerate(window):
                item = by_id[i]
                text_out = str(item.get("translation", "")).strip()
                if not text_out:
                    raise ValueError(f"empty translation for segment {i}")
                translated.append({**source, "translation": text_out,
                                   "emotion": str(item.get("emotion", "neutral")),
                                   "delivery": str(item.get("delivery", "normal"))})
        except Exception as exc:
            raise RuntimeError(f"Монгол орчуулгын багц {offset + 1}-{offset + len(window)} амжилтгүй: {exc}") from exc
    return translated

def mix_audio(dialogue: str, output: str, music: str | None = None, effects: str | None = None,
              target_lufs: float = -16.0) -> dict[str, Any]:
    ffmpeg = executable("ffmpeg")
    inputs = ["-i", dialogue]
    filters = ["[0:a]aresample=48000,aformat=channel_layouts=stereo[dialogue]"]
    index = 1
    background = []
    if music:
        inputs += ["-i", music]
        filters.append(f"[{index}:a]aresample=48000,aformat=channel_layouts=stereo,volume=0.22[music]")
        background.append("[music]")
        index += 1
    if effects:
        inputs += ["-i", effects]
        filters.append(f"[{index}:a]aresample=48000,aformat=channel_layouts=stereo[effects]")
        background.append("[effects]")
    if background:
        filters.append("".join(background) + f"amix=inputs={len(background)}:duration=longest:dropout_transition=2[bed]")
        filters.append("[bed][dialogue]sidechaincompress=threshold=0.025:ratio=6:attack=25:release=450[ducked]")
        filters.append(f"[ducked][dialogue]amix=inputs=2:duration=longest:normalize=0,loudnorm=I={target_lufs}:TP=-1.5:LRA=11[master]")
    else:
        filters.append(f"[dialogue]loudnorm=I={target_lufs}:TP=-1.5:LRA=11[master]")
    Path(output).parent.mkdir(parents=True, exist_ok=True)
    run([ffmpeg, "-y", *inputs, "-filter_complex", ";".join(filters), "-map", "[master]",
         "-ar", "48000", "-c:a", "pcm_s24le", output])
    return {"path": str(Path(output).resolve()), "sample_rate": 48000, "bit_depth": 24, "target_lufs": target_lufs}


def atempo_chain(factor: float) -> str:
    filters = []
    while factor > 2.0:
        filters.append("atempo=2.0")
        factor /= 2.0
    while factor < 0.5:
        filters.append("atempo=0.5")
        factor /= 0.5
    filters.append(f"atempo={factor:.6f}")
    return ",".join(filters)


def render_dialogue(segments_json: str, output: str) -> dict[str, Any]:
    with open(segments_json, encoding="utf-8") as handle:
        segments = json.load(handle)
    valid = [item for item in segments if item.get("audio_path") and item.get("end", 0) > item.get("start", 0)]
    if not valid:
        raise RuntimeError("Боловсруулах dialogue stem олдсонгүй. Эхлээд дүрийн аудио үүсгэнэ үү.")
    ffmpeg, ffprobe = executable("ffmpeg"), executable("ffprobe")
    inputs = []
    filters = []
    labels = []
    for index, item in enumerate(valid):
        audio = Path(item["audio_path"])
        if not audio.is_file():
            raise RuntimeError(f"Generated WAV олдсонгүй: {audio}")
        info = json.loads(run([ffprobe, "-v", "error", "-show_entries", "format=duration", "-of", "json", str(audio)]))
        source_duration = float(info.get("format", {}).get("duration", 0) or 0)
        target_duration = float(item["end"]) - float(item["start"])
        if source_duration <= 0 or target_duration <= 0:
            raise RuntimeError("Аудио эсвэл segment-ийн үргэлжлэх хугацаа буруу.")
        tempo = source_duration / target_duration
        delay = max(0, round(float(item["start"]) * 1000))
        inputs += ["-i", str(audio)]
        filters.append(f"[{index}:a]aresample=48000,aformat=channel_layouts=stereo,{atempo_chain(tempo)},apad,atrim=duration={target_duration:.4f},adelay={delay}|{delay}[line{index}]")
        labels.append(f"[line{index}]")
    filters.append("".join(labels) + f"amix=inputs={len(valid)}:duration=longest:normalize=0,alimiter=limit=0.95[dialogue]")
    Path(output).parent.mkdir(parents=True, exist_ok=True)
    run([ffmpeg, "-y", *inputs, "-filter_complex", ";".join(filters), "-map", "[dialogue]",
         "-ar", "48000", "-c:a", "pcm_s24le", output])
    return {"path": str(Path(output).resolve()), "segments": len(valid), "sample_rate": 48000, "bit_depth": 24}


def srt_timestamp(seconds: float) -> str:
    total_ms = max(0, round(seconds * 1000))
    hours, rem = divmod(total_ms, 3_600_000)
    minutes, rem = divmod(rem, 60_000)
    secs, millis = divmod(rem, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"


def write_srt(segments_json: str, output: str) -> dict[str, Any]:
    with open(segments_json, encoding="utf-8") as handle:
        segments = json.load(handle)
    rows = []
    for item in segments:
        text = (item.get("translation") or item.get("text") or "").strip()
        if not text:
            continue
        start, end = float(item.get("start", 0)), float(item.get("end", 0))
        if end <= start:
            continue
        rows.append(f"{len(rows)+1}\n{srt_timestamp(start)} --> {srt_timestamp(end)}\n{text}\n")
    Path(output).parent.mkdir(parents=True, exist_ok=True)
    Path(output).write_text("\n".join(rows), encoding="utf-8-sig")
    return {"path": str(Path(output).resolve()), "subtitles": len(rows)}


def export_video(source: str, master_audio: str, output: str, subtitles: str | None = None,
                 video_codec: str = "libx264") -> dict[str, Any]:
    ffmpeg = executable("ffmpeg")
    cmd = [ffmpeg, "-y", "-i", source, "-i", master_audio]
    if subtitles:
        cmd += ["-i", subtitles]
    cmd += ["-map", "0:v:0", "-map", "1:a:0", "-c:v", video_codec, "-preset", "medium", "-crf", "18",
            "-c:a", "aac", "-b:a", "320k", "-ar", "48000", "-shortest"]
    if subtitles:
        cmd += ["-map", "2:s:0", "-c:s", "mov_text"]
    else:
        cmd += ["-sn"]
    Path(output).parent.mkdir(parents=True, exist_ok=True)
    run([*cmd, "-movflags", "+faststart", output])
    return {"path": str(Path(output).resolve()), "container": "mp4", "video_codec": video_codec, "audio_codec": "aac"}


def main() -> int:
    parser = argparse.ArgumentParser(description="BoroDUB offline media worker")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("probe"); p.add_argument("media")
    p = sub.add_parser("extract"); p.add_argument("media"); p.add_argument("output")
    p = sub.add_parser("transcribe"); p.add_argument("audio"); p.add_argument("--model-path")
    p.add_argument("--device", default="auto"); p.add_argument("--compute-type", default="int8")
    p = sub.add_parser("process"); p.add_argument("media"); p.add_argument("output_dir"); p.add_argument("--model-path")
    p.add_argument("--device", default="auto"); p.add_argument("--compute-type", default="int8")
    p = sub.add_parser("diarize"); p.add_argument("audio"); p.add_argument("model_path")
    p = sub.add_parser("mix"); p.add_argument("dialogue"); p.add_argument("output"); p.add_argument("--music"); p.add_argument("--effects"); p.add_argument("--target-lufs", type=float, default=-16.0)
    p = sub.add_parser("render-dialogue"); p.add_argument("segments_json"); p.add_argument("output")
    p = sub.add_parser("make-srt"); p.add_argument("segments_json"); p.add_argument("output")
    p = sub.add_parser("export"); p.add_argument("source"); p.add_argument("master_audio"); p.add_argument("output"); p.add_argument("--subtitles"); p.add_argument("--video-codec", default="libx264")
    p = sub.add_parser("synthesize"); p.add_argument("engine", choices=["vits", "oron"]); p.add_argument("text"); p.add_argument("output"); p.add_argument("model_dir"); p.add_argument("--speaker", default="female")
    p = sub.add_parser("list-voices"); p.add_argument("model_dir")
    p = sub.add_parser("synthesize-batch"); p.add_argument("engine", choices=["vits", "oron"]); p.add_argument("segments_json"); p.add_argument("output_dir"); p.add_argument("model_dir"); p.add_argument("--speaker", default="female")
    p = sub.add_parser("translate"); p.add_argument("transcript_json"); p.add_argument("--model", default="qwen2.5:1.5b")
    p.add_argument("--endpoint", default="http://127.0.0.1:11434")
    args = parser.parse_args()
    try:
        if args.command == "probe":
            result = probe(args.media)
        elif args.command == "extract":
            result = extract_audio(args.media, args.output)
        elif args.command == "transcribe":
            result = transcribe(args.audio, args.model_path, args.device, args.compute_type)
        elif args.command == "process":
            result = process_media(args.media, args.output_dir, args.model_path, args.device, args.compute_type)
        elif args.command == "diarize":
            result = diarize_audio(args.audio, args.model_path)
        elif args.command == "mix":
            result = mix_audio(args.dialogue, args.output, args.music, args.effects, args.target_lufs)
        elif args.command == "render-dialogue":
            result = render_dialogue(args.segments_json, args.output)
        elif args.command == "make-srt":
            result = write_srt(args.segments_json, args.output)
        elif args.command == "export":
            result = export_video(args.source, args.master_audio, args.output, args.subtitles, args.video_codec)
        elif args.command == "synthesize":
            result = synthesize(args.engine, args.text, args.output, args.model_dir, args.speaker)
        elif args.command == "list-voices":
            result = {"voices": list_vits_voices(args.model_dir)}
        elif args.command == "synthesize-batch":
            with open(args.segments_json, encoding="utf-8") as f:
                batch_segments = json.load(f)
            result = synthesize_batch(args.engine, batch_segments, args.output_dir, args.model_dir, args.speaker)
        else:
            with open(args.transcript_json, encoding="utf-8") as f:
                source = json.load(f)
            result = {"segments": translate_ollama(source["segments"], args.model, args.endpoint)}
        print(json.dumps({"ok": True, "result": result}, ensure_ascii=False))
        return 0
    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
