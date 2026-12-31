"""Bounded offline CPU MADLAD inference. No network or torch."""
import argparse
import json
import os
from pathlib import Path
import ctranslate2
from tokenizers import Tokenizer

def translate_lines(model, source, target, lines, on_progress=None):
    if (source, target) not in {("en", "mn"), ("mn", "en")}:
        raise ValueError("Only validated English/Mongolian directions are exposed")
    tok = Tokenizer.from_file(str(model / "tokenizer.json"))
    tr = ctranslate2.Translator(str(model), device="cpu", compute_type="int8",
                              intra_threads=max(1, min(6, os.cpu_count() or 1)))
    result = [""] * len(lines)
    pending = []
    for index, text in enumerate(lines):
        if not text.strip():
            continue
        tokens = tok.encode("<2" + target + "> " + text.strip(), add_special_tokens=True).tokens
        if len(tokens) > 450:
            raise ValueError(f"Segment {index + 1}: split long text before translating")
        pending.append((index, tokens))
    if on_progress:
        on_progress(0, len(pending))
    for start in range(0, len(pending), 8):
        batch = pending[start:start+8]
        outputs = tr.translate_batch([tokens for _, tokens in batch], beam_size=4, max_decoding_length=256)
        for (index, _), output in zip(batch, outputs, strict=True):
            tokens = output.hypotheses[0]
            if len(tokens) >= 256:
                raise ValueError(f"Segment {index + 1}: output exceeds decoding limit")
            ids = [tok.token_to_id(t) for t in tokens if t not in {"</s>", "<s>", "<2mn>", "<2en>"}]
            if any(i is None for i in ids):
                raise ValueError(f"Segment {index + 1}: unknown output token")
            text = tok.decode(ids, skip_special_tokens=True).strip()
            if not text:
                raise ValueError(f"Segment {index + 1}: empty output")
            result[index] = text
        if on_progress:
            on_progress(start + len(batch), len(pending))
    return result

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--model", type=Path, required=True)
    p.add_argument("--input", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--progress-dir", type=Path)
    a = p.parse_args()
    data = json.loads(a.input.read_text(encoding="utf-8"))
    def report(done, total):
        if a.progress_dir is not None:
            target = a.progress_dir / f"{done:09d}.json"
            temp = target.with_suffix(".tmp")
            temp.write_text(json.dumps({"done": done, "total": total}), encoding="utf-8")
            temp.replace(target)
    rows = translate_lines(a.model, data["source"], data["target"], data["lines"], report)
    temp = a.output.with_suffix(".tmp")
    temp.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    temp.replace(a.output)

if __name__ == "__main__":
    main()
