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

def validate(request):
    engine = request["engine"]
    if engine not in ("omnivoice", "omnivoice-khalkha", "kitten-mn"):
        raise ValueError("Unknown research voice engine")
    if request["lang"].lower().split("-")[0] != "mn":
        raise ValueError("Research voices are enabled for Mongolian only")
    text = request["text"].strip()
    if not text:
        raise ValueError("Empty Mongolian text")
    if engine in ("omnivoice-khalkha", "kitten-mn") and re.search(r"[A-Za-z0-9]", text):
        raise ValueError("Write numbers and Latin abbreviations as Mongolian words before synthesis")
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
        from omnivoice import OmniVoice
        base = root / "omnivoice"
        if not (base / "config.json").is_file():
            raise FileNotFoundError("Install OmniVoice first")
        model = OmniVoice.from_pretrained(str(base), device_map=device,
                                        dtype=torch.float16 if device.startswith("cuda") else torch.float32)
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
