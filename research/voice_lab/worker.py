"""RainyDUB Voice Lab — noncommercial research ONLY, not a commercial installer component."""
import argparse
import csv
import json
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")

class KittenStudent:
    def __init__(self, model, frontend):
        import numpy as np
        import onnxruntime as ort
        self.np = np
        sys.path.insert(0, str(frontend / "g2p"))
        from mn_g2p import MnG2P
        self.g2p = MnG2P()
        with (frontend / "word_index_dict_mn.txt").open(encoding="utf-8", newline="") as f:
            self.vocab = {symbol: int(index) for symbol, index in csv.reader(f)}
        if len(self.vocab) != 47 or self.vocab[" "] != 4:
            raise ValueError("Wrong Kitten vocabulary")
        opt = ort.SessionOptions()
        opt.intra_op_num_threads = max(1,min(4,os.cpu_count() or 1))
        opt.inter_op_num_threads = 1
        self.style,self.encoder,self.decoder = [ort.InferenceSession(str(model / "onnx" / (n+".onnx")), sess_options=opt, providers=["CPUExecutionProvider"]) for n in ("style","encoder","decoder")]
    def speak(self, text, ref, _):
        import librosa
        np = self.np
        wav,_ = librosa.load(ref,sr=24000,mono=True,duration=10)
        wav,_ = librosa.effects.trim(wav,top_db=30)
        if len(wav)<24000 or np.max(np.abs(wav))<0.01:
            raise ValueError("Use a clean 3–10 second authorized reference voice")
        # Match the official teacher preprocessing (torchaudio default sample_rate=16000,
        # HTK mel filterbank, periodic Hann, reflect padding, power spectrum).
        mel=librosa.feature.melspectrogram(y=wav,sr=16000,n_fft=2048,win_length=1200,hop_length=300,n_mels=80,htk=True,norm=None,pad_mode="reflect",power=2.0)
        mel=((np.log(1e-5+mel)+4)/4)[None,:,:].astype(np.float32)
        style,pros=self.style.run(None,{"mel":mel})
        phones=self.g2p(text)
        missing=set(phones)-set(self.vocab)
        if missing:
            raise ValueError("Unsupported phonemes (no silent omissions): "+repr(sorted(missing)))
        tokens=[4]+[self.vocab[c] for c in phones]+[4]
        if len(tokens)>512 or len(tokens)<3:
            raise ValueError("Split the text into dialogue lines of 1–510 phonemes")
        t,d,dur=self.encoder.run(None,{"tokens":np.asarray([tokens],dtype=np.int64),"s_style":style})
        if not np.isfinite(dur).all():
            raise RuntimeError("Invalid duration")
        durations=np.maximum(1,np.rint(dur)).astype(np.int64).reshape(-1)
        if durations.sum()>6000:
            raise ValueError("Predicted duration exceeds safety limit")
        audio=self.decoder.run(None,{"t_en":t,"d":d,"pred_dur":durations,"s_style":style,"s_pros":pros})[0].reshape(-1)
        return audio,24000

class OmniVoiceResearch:
    def __init__(self, model, device):
        import torch
        from omnivoice import OmniVoice
        if device=="cuda" and not torch.cuda.is_available():
            raise RuntimeError("CUDA not available")
        self.model=OmniVoice.from_pretrained(str(model),device_map="cuda:0" if device=="cuda" else "cpu",dtype=torch.float16 if device=="cuda" else torch.float32)
    def speak(self,text,ref,ref_text):
        if not ref_text.strip():
            raise ValueError("OmniVoice requires the matching reference transcript for offline mode")
        audio=self.model.generate(text=text,ref_audio=str(ref),ref_text=ref_text)
        return audio[0],24000

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--engine",choices=["kitten","omnivoice"],required=True)
    p.add_argument("--model",type=Path,required=True)
    p.add_argument("--frontend",type=Path)
    p.add_argument("--device",choices=["cpu","cuda"],default="cpu")
    p.add_argument("--input",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    import numpy as np
    import soundfile as sf
    data=json.loads(a.input.read_text(encoding="utf-8"))
    if data.get("research_only") is not True or data.get("consented_reference") is not True:
        raise ValueError("Noncommercial research and authorized reference required")
    start=time.perf_counter()
    engine=KittenStudent(a.model,a.frontend) if a.engine=="kitten" else OmniVoiceResearch(a.model,a.device)
    loaded=time.perf_counter()
    audio,sr=engine.speak(data["text"],Path(data["ref"]),data.get("ref_text",""))
    audio=np.asarray(audio,dtype=np.float32).reshape(-1)
    if not len(audio) or not np.isfinite(audio).all() or np.max(np.abs(audio))<0.001:
        raise RuntimeError("Empty, silent or invalid audio")
    sf.write(str(a.output),audio,sr,subtype="PCM_16")
    print(json.dumps({"engine":a.engine,"load_s":loaded-start,"inference_s":time.perf_counter()-loaded,"audio_s":len(audio)/sr,"sample_rate":sr}))
if __name__=="__main__":
    main()
