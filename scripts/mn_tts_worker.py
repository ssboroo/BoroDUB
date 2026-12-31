"""Local-only adapter for RainyDUB research voice models."""
import argparse
import json
import os
from pathlib import Path
import re
import runpy
import sys

os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"
os.environ["HF_DATASETS_OFFLINE"] = "1"
os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"

DIGITS = ("тэг", "нэг", "хоёр", "гурав", "дөрөв", "тав", "зургаа", "долоо", "найм", "ес")
TENS = ("", "арав", "хорь", "гуч", "дөч", "тавь", "жар", "дал", "ная", "ер")
TENS_LINK = ("", "арван", "хорин", "гучин", "дөчин", "тавин", "жаран", "далан", "наян", "ерэн")
SCALES = ((10**12, "их наяд", "их наяд"), (10**9, "тэрбум", "тэрбум"), (10**6, "сая", "сая"), (1000, "мянга", "мянга"))
LETTERS = dict(zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ", (
    "эй", "би", "си", "ди", "и", "эф", "жи", "эйч", "ай", "жэй", "кэй", "эл", "эм",
    "эн", "оу", "пи", "кью", "ар", "эс", "ти", "юү", "ви", "даблью", "экс", "уай", "зэд"
)))

def number_words(n):
    if n < 10:
        return DIGITS[n]
    for scale, final, linked in SCALES:
        if n >= scale:
            q, rem = divmod(n, scale)
            return number_words(q) + " " + (linked + " " + number_words(rem) if rem else final)
    if n >= 100:
        q, rem = divmod(n, 100)
        return DIGITS[q] + (" зуун " + number_words(rem) if rem else " зуу")
    q, rem = divmod(n, 10)
    return TENS_LINK[q] + " " + DIGITS[rem] if rem else TENS[q]

def spoken_mongolian(text):
    # Preserve numeric value rather than dropping digits unsupported by the phoneme vocabulary.
    def number(match):
        raw = match[0]
        negative = raw.startswith("-")
        raw = raw.lstrip("-").replace(",", "")
        whole, dot, fraction = raw.partition(".")
        if len(whole) > 15 or (len(whole) > 1 and whole.startswith("0")):
            words = " ".join(DIGITS[int(d)] for d in whole)
        else:
            words = number_words(int(whole))
        if dot:
            words += " бүхэл " + " ".join(DIGITS[int(d)] for d in fraction)
        return ("хасах " if negative else "") + words
    text = re.sub(r"-?(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]+)?", number, text)
    text = text.replace("₮", " төгрөг").replace("%", " хувь")
    text = re.sub(r"[A-Za-z]+", lambda m: " ".join(LETTERS[c] for c in m[0].upper()), text)
    text = text.replace("мянга төгрөг", "мянган төгрөг")
    return " ".join(text.split())

def validate(request):
    engine = request["engine"]
    if engine not in ("omnivoice", "omnivoice-khalkha", "kitten-mn"):
        raise ValueError("Unknown research voice engine")
    if request["lang"].lower().split("-")[0] != "mn":
        raise ValueError("Research voices are enabled for Mongolian only")
    text = request["text"].strip()
    if not text:
        raise ValueError("Empty Mongolian text")
    if engine in ("omnivoice-khalkha", "kitten-mn"):
        text = spoken_mongolian(text)
    if engine != "omnivoice-khalkha":
        if not request.get("consent"):
            raise ValueError("Use only reference voices with explicit permission")
        if not Path(request["ref_audio"]).is_file():
            raise ValueError("A clean permitted reference WAV is required")
    return text

def run(request, root, output):
    text = validate(request)
    engine = request["engine"]
    if request.get("device") == "cpu":
        os.environ["CUDA_VISIBLE_DEVICES"] = "-1"
    import torch
    import soundfile as sf
    if request.get("device") == "gpu" and not torch.cuda.is_available():
        raise RuntimeError("CUDA was selected but is unavailable")
    device = "cuda:0" if torch.cuda.is_available() else "cpu"
    if engine == "kitten-mn":
        model = root / "kitten-teacher"
        script = model / "code" / "infer.py"
        style = root / "StyleTTS2"
        if not script.is_file() or not style.is_dir():
            raise FileNotFoundError("Install Kitten Teacher first")
        os.chdir(model)
        sys.path.insert(0, str(script.parent))
        sys.argv = [str(script), "--styletts2", str(style), "--ref",
                    request["ref_audio"], "--text", text, "--out", str(output)]
        try:
            runpy.run_path(str(script), run_name="__main__")
        except SystemExit as e:
            if e.code not in (None, 0):
                raise
    else:
        from omnivoice.models.omnivoice import OmniVoice
        base = root / "omnivoice"
        if not all((base / f).is_file() for f in ("config.json", "model.safetensors", "audio_tokenizer/model.safetensors", "audio_tokenizer/preprocessor_config.json")):
            raise FileNotFoundError("Install OmniVoice first")
        model = OmniVoice.from_pretrained(str(base), device_map=device,
                                        dtype=torch.float16 if device.startswith("cuda") else torch.float32, local_files_only=True)
        torch.manual_seed(int(request.get("seed", 0)) % (2**31))
        kwargs = {"text": text, "language": "mn"}
        if engine == "omnivoice-khalkha":
            from omnivoice.utils.lora import load_lora_adapter
            model = load_lora_adapter(model, str(root / "omnivoice-khalkha"))
        else:
            ref_text = request.get("ref_text", "").strip()
            if not ref_text:
                raise ValueError("OmniVoice requires the transcript of the permitted reference clip")
            kwargs.update(ref_audio=request["ref_audio"], ref_text=ref_text)
        audio = model.generate(**kwargs)[0]
        sf.write(str(output), audio, model.sampling_rate)
    import numpy as np
    audio, sr = sf.read(str(output), dtype="float32")
    if sr < 8000 or audio.size == 0 or not np.isfinite(audio).all() or np.max(np.abs(audio)) < 0.0001:
        raise RuntimeError("Voice model returned invalid or silent audio")

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--request", type=Path, required=True)
    p.add_argument("--models", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    run(json.loads(a.request.read_text(encoding="utf-8")), a.models.resolve(), a.output.resolve())

if __name__ == "__main__":
    main()
