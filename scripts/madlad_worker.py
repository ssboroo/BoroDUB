"""Bounded offline CPU MADLAD inference. No network or torch."""
import argparse
import json
import os
from pathlib import Path
import ctranslate2
from tokenizers import Tokenizer

def translate_lines(model, source, target, lines, cinema=False):
    if not cinema and (source, target) not in {("en", "mn"), ("mn", "en")}:
        raise ValueError("Only validated English/Mongolian directions are exposed")
    tok = Tokenizer.from_file(str(model / "tokenizer.json"))
    tr = ctranslate2.Translator(str(model), device="cpu", compute_type="int8",
                              intra_threads=max(1, min(4, os.cpu_count() or 1)))
    result = [""] * len(lines)
    pending = []
    for index, text in enumerate(lines):
        if not text.strip():
            continue
        tokens = tok.encode("<2" + target + "> " + text.strip(), add_special_tokens=True).tokens
        if cinema:tokens=[source]+tok.encode(text.strip(),add_special_tokens=False).tokens+['</s>']
        if len(tokens) > 450:
            raise ValueError(f"Segment {index + 1}: split long text before translating")
        pending.append((index, tokens))
    for start in range(0, len(pending), 2):
        batch = pending[start:start+2]
        try:
            outputs = tr.translate_batch([tokens for _, tokens in batch], target_prefix=[[target] for _ in batch] if cinema else None, beam_size=5 if cinema else 4, num_hypotheses=3 if cinema else 1, max_decoding_length=256)
        except (MemoryError, RuntimeError) as exc:
            if not isinstance(exc, MemoryError) and not any(msg in str(exc).lower() for msg in ("memory", "allocation", "bad_alloc")):
                raise
            outputs = [tr.translate_batch([tokens], target_prefix=[[target]] if cinema else None, beam_size=1, max_decoding_length=256)[0] for _, tokens in batch]
        for (index, _), output in zip(batch, outputs, strict=True):
            tokens = output.hypotheses[0]
            if cinema and len(output.hypotheses)>1:
                import re
                from difflib import SequenceMatcher
                def decode(seq):
                    return tok.decode([tok.token_to_id(t) for t in seq if t not in {"</s>","<s>","<2mn>","<2en>",source if cinema else "",target if cinema else ""}],skip_special_tokens=True).strip()
                def words(s):
                    return re.findall(r"\w+",s.casefold())
                src=lines[index]
                def quality(rank,seq):
                    mn=decode(seq)
                    if not re.search('[А-Яа-яӨөҮүЁё]',mn):return -10
                    rev=[target]+tok.encode(mn,add_special_tokens=False).tokens+['</s>']
                    try:
                        back=decode(tr.translate_batch([rev],target_prefix=[[source]],beam_size=1,max_decoding_length=256)[0].hypotheses[0])
                    except (MemoryError,RuntimeError):
                        return -rank
                    repeated=sum(a==b for a,b in zip(words(mn),words(mn)[1:]))
                    missing=len(set(re.findall(r'\d+',src))-set(re.findall(r'\d+',mn)))
                    return SequenceMatcher(None,words(src),words(back)).ratio()-.06*rank-.2*repeated-.25*missing-.14*(src.endswith('?')!=mn.endswith('?'))
                tokens=max(enumerate(output.hypotheses),key=lambda pair:quality(*pair))[1]
            if len(tokens) >= 256:
                raise ValueError(f"Segment {index + 1}: output exceeds decoding limit")
            ids = [tok.token_to_id(t) for t in tokens if t not in {"</s>", "<s>", "<2mn>", "<2en>",source if cinema else "",target if cinema else ""}]
            if any(i is None for i in ids):
                raise ValueError(f"Segment {index + 1}: unknown output token")
            text = tok.decode(ids, skip_special_tokens=True).strip()
            if not text:
                raise ValueError(f"Segment {index + 1}: empty output")
            result[index] = text
    return result

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--model", type=Path, required=True)
    p.add_argument("--input", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    data = json.loads(a.input.read_text(encoding="utf-8"))
    rows = translate_lines(a.model, data["source"], data["target"], data["lines"])
    temp = a.output.with_suffix(".tmp")
    temp.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    temp.replace(a.output)

if __name__ == "__main__":
    main()
