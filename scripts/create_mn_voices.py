"""Create synthetic Mongolian reference voices without personal recordings."""
import argparse
import json
import os
from pathlib import Path
import tempfile

os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"
os.environ["HF_DATASETS_OFFLINE"] = "1"
REFERENCE = "Сайн байна уу. Танд энэ өдрийн мэнд хүргэе."
SOURCE = "rainydub-synthetic-mn"

def make_bank(models, voices, device="cpu", count=2):
    if device == "cpu":
        os.environ["CUDA_VISIBLE_DEVICES"] = "-1"
    import numpy as np
    import torch
    import soundfile as sf
    from omnivoice.models.omnivoice import OmniVoice
    voices.mkdir(parents=True, exist_ok=True)
    if device == "gpu" and not torch.cuda.is_available():
        raise RuntimeError("GPU runtime is unavailable. Install CUDA runtime or select CPU.")
    target = "cuda:0" if device == "gpu" else "cpu"
    print("Loading OmniVoice:", target, flush=True)
    model = OmniVoice.from_pretrained(str(models / "omnivoice"), device_map=target,
              dtype=torch.float16 if device == "gpu" else torch.float32, local_files_only=True)
    for gender, seed in (("male", 51), ("female", 173)):
        for i in range(count):
            base = f"Rainy MN {gender.title()} {i+1}"
            name = base
            suffix = 1
            while any((voices / (name + ext)).exists() for ext in (".wav", ".mp3", ".json", ".txt")):
                try:
                    old = json.loads((voices / (name + ".json")).read_text(encoding="utf-8"))
                    if old.get("source") == SOURCE and (voices / (name + ".wav")).is_file() and (voices / (name + ".txt")).is_file():
                        break
                except (OSError, ValueError):
                    pass
                suffix += 1
                name = f"{base} - {suffix}"
            else:
                print("Creating:", name, flush=True)
                torch.manual_seed(seed + i * 37)
                audio = np.asarray(model.generate(text=REFERENCE, language="mn", instruct=gender)[0], dtype=np.float32)
                if audio.size == 0 or not np.isfinite(audio).all() or np.max(np.abs(audio)) < 0.0001:
                    raise RuntimeError(f"Invalid or silent reference: {name}")
                with tempfile.TemporaryDirectory(dir=voices) as tmp:
                    tmp = Path(tmp)
                    sf.write(str(tmp / "voice.wav"), audio, model.sampling_rate)
                    (tmp / "voice.txt").write_text(REFERENCE, encoding="utf-8")
                    (tmp / "voice.json").write_text(json.dumps({"gender":gender,"lang":"mn","source":SOURCE,
                        "consent":"synthetic","kind":"clone","license":"CC-BY-NC-4.0","description":"Synthetic reference; noncommercial use only"},ensure_ascii=False), encoding="utf-8")
                    for ext in ("txt","json","wav"):
                        os.rename(tmp / ("voice." + ext), voices / (name + "." + ext))
                print("Ready:", name, flush=True)
                continue
            print("Already available:", name, flush=True)

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--models", type=Path, required=True)
    p.add_argument("--voices", type=Path, required=True)
    p.add_argument("--device", choices=("cpu","gpu"), default="cpu")
    p.add_argument("--count", type=int, choices=(1,2), default=2)
    a = p.parse_args()
    make_bank(a.models.resolve(), a.voices.resolve(), a.device, a.count)
