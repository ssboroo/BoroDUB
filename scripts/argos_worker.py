"""Pinned Argos Mongolian v2 inference, shared by the app and CI benchmark."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import tempfile
import urllib.request
import zipfile

MODELS = {
    ("en", "mn"): ("2e486eae3d28c034e809ba4a3a3a327a92a9d98e", "en-mn-fp16.argosmodel", "cca076db2f9b18a9500bb62ad3d239c513230c6bd95f5442200f0bbea10b65e2"),
    ("mn", "en"): ("3ddeae8", "mn-en-fp16.argosmodel", "466878ca1703adbd259fcb67bbb8f55c4606deed3f820aeb217c77c73fc04731"),
}

def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def prepare(root, source, target, allow_download=False):
    if (source, target) not in MODELS:
        raise ValueError("Argos Mongolian only supports English and Mongolian")
    rev, filename, sha = MODELS[source, target]
    root.mkdir(parents=True, exist_ok=True)
    archive = root / filename
    if not archive.is_file():
        if not allow_download:
            raise FileNotFoundError(f"Model not installed: {filename}")
        with tempfile.NamedTemporaryFile(dir=root, suffix=".part", delete=False) as tmp:
            part = Path(tmp.name)
        try:
            url = f"https://huggingface.co/Tsengel-mn/argos-mongolian/resolve/{rev}/{filename}"
            with urllib.request.urlopen(url, timeout=90) as response, part.open("wb") as out:
                total = 0
                while chunk := response.read(1024 * 1024):
                    total += len(chunk)
                    if total > 512 * 1024 * 1024:
                        raise ValueError("Unexpected archive size")
                    out.write(chunk)
            if digest(part) != sha:
                raise ValueError("Argos archive checksum mismatch")
            os.replace(part, archive)
        finally:
            part.unlink(missing_ok=True)
    if digest(archive) != sha:
        raise ValueError(f"Invalid cached archive: remove {archive.name} and retry")
    dest = root / sha
    if not (dest / "sentencepiece.model").is_file() or not (dest / "model/model.bin").is_file():
        with tempfile.TemporaryDirectory(dir=root) as tmp:
            staging = Path(tmp)
            with zipfile.ZipFile(archive) as z:
                if sum(i.file_size for i in z.infolist()) > 1024 * 1024 * 1024:
                    raise ValueError("Unexpected extracted size")
                for i in z.infolist():
                    p = PurePosixPath(i.filename)
                    if p.is_absolute() or ".." in p.parts or "\\" in i.filename or ":" in i.filename or ((i.external_attr >> 16) & 0o170000) == 0o120000:
                        raise ValueError("Unsafe model archive path")
                z.extractall(staging)
            candidates = [p.parent for p in staging.rglob("sentencepiece.model") if (p.parent / "model/model.bin").is_file()]
            if len(candidates) != 1:
                raise ValueError("Unexpected Argos package layout")
            if dest.exists():
                shutil.rmtree(dest)
            os.replace(candidates[0], dest)
    return dest

def translate_lines(root, source, target, lines, on_progress=None, allow_download=False):
    import ctranslate2
    import sentencepiece
    folder = prepare(root, source, target, allow_download)
    sp = sentencepiece.SentencePieceProcessor(model_file=str(folder / "sentencepiece.model"))
    tr = ctranslate2.Translator(str(folder / "model"), device="cpu", compute_type="float32",
                                intra_threads=max(1, min(6, os.cpu_count() or 1)))
    out = [""] * len(lines)
    pending = [(i, sp.encode(s.strip(), out_type=str)) for i, s in enumerate(lines) if s.strip()]
    if on_progress:
        on_progress(0, len(pending))
    for start in range(0, len(pending), 8):
        batch = pending[start:start+8]
        if any(len(tokens) > 450 for _, tokens in batch):
            raise ValueError("Split long transcript segments before translating")
        rows = tr.translate_batch([tokens for _, tokens in batch], beam_size=4, max_decoding_length=256)
        for (i, _), row in zip(batch, rows, strict=True):
            tokens = row.hypotheses[0]
            if len(tokens) >= 256:
                raise ValueError(f"Segment {i+1}: decoding limit")
            out[i] = sp.decode(tokens).strip()
            if not out[i]:
                raise ValueError(f"Segment {i+1}: empty translation")
        if on_progress:
            on_progress(start + len(batch), len(pending))
    return out

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--model", type=Path, required=True)
    p.add_argument("--input", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--progress-dir", type=Path)
    p.add_argument("--allow-download", action="store_true")
    a = p.parse_args()
    data = json.loads(a.input.read_text(encoding="utf-8"))
    def report(done, total):
        if a.progress_dir:
            target = a.progress_dir / f"{done:09d}.json"
            tmp = target.with_suffix(".tmp")
            tmp.write_text(json.dumps({"done":done,"total":total}), encoding="utf-8")
            tmp.replace(target)
    rows = translate_lines(a.model, data["source"], data["target"], data["lines"], report, a.allow_download)
    tmp = a.output.with_suffix(".tmp")
    tmp.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    tmp.replace(a.output)

if __name__ == "__main__":
    main()
