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

class OronResearch:
    def __init__(self, model, device, speaker):
        from f5_tts.api import F5TTS
        from oron_tts.text import MongolianNormalizer
        self.norm=MongolianNormalizer()
        self.root=model
        self.speaker=speaker or "female"
        if self.speaker not in ("male","female"): raise ValueError("OronTTS speaker: male or female")
        self.model=F5TTS(model="F5TTS_v1_Base",ckpt_file=str(model/"model.safetensors"),vocab_file=str(model/"vocab.txt"),
                         use_ema=False,vocoder_local_path=str(model/"vocos"),device=device)
    def speak(self,text,ref,ref_text):
        text=self.norm.normalize(text,strict=True)
        r=self.root/"voices"/self.speaker
        wav,sr,_=self.model.infer(ref_file=str(r.with_suffix(".wav")),ref_text=r.with_suffix(".txt").read_text(encoding="utf-8").strip(),
                                  gen_text=text,nfe_step=32,cfg_strength=2.0,sway_sampling_coef=-1.0,seed=0)
        return wav,sr

class MMSResearch:
    def __init__(self,model,device):
        import torch
        from transformers import VitsModel,AutoTokenizer
        from oron_tts.text import MongolianNormalizer
        self.torch=torch
        self.device=device
        self.norm=MongolianNormalizer()
        self.tokenizer=AutoTokenizer.from_pretrained(str(model),local_files_only=True)
        self.model=VitsModel.from_pretrained(str(model),local_files_only=True,use_safetensors=True).to(device).eval()
    def speak(self,text,ref,ref_text):
        text=self.norm.normalize(text,strict=True)
        inputs=self.tokenizer(text,return_tensors="pt").to(self.device)
        self.torch.manual_seed(0)
        with self.torch.inference_mode():
            audio=self.model(**inputs).waveform.detach().cpu().numpy()
        return audio,int(self.model.config.sampling_rate)

class VITSResearch:
    def __init__(self,model,device,speaker):
        import tempfile
        from TTS.utils.synthesizer import Synthesizer
        from oron_tts.text import MongolianNormalizer
        self.norm=MongolianNormalizer()
        self.config_temp=tempfile.TemporaryDirectory()
        config=json.loads((model/"config.json").read_text(encoding="utf-8"))
        speakers=str((model/"speakers.pth").resolve())
        config["model_args"]["speakers_file"]=speakers
        if "speakers_file" in config: config["speakers_file"]=speakers
        cfg=Path(self.config_temp.name)/"config.json"
        cfg.write_text(json.dumps(config,ensure_ascii=False),encoding="utf-8")
        self.synth=Synthesizer(tts_checkpoint=str(model/"best_model.pth"),tts_config_path=str(cfg),tts_speakers_file=speakers,use_cuda=device=="cuda")
        names=self.synth.tts_model.speaker_manager.speaker_names
        if not names: raise RuntimeError("VITS has no registered speakers")
        self.speaker=names[int(speaker or "0")] if (speaker or "0").isdigit() else speaker
        if self.speaker not in names: raise ValueError("Unknown VITS speaker")
    def speak(self,text,ref,ref_text):
        text=self.norm.normalize(text,strict=True)
        return self.synth.tts(text,speaker_name=self.speaker),int(self.synth.output_sample_rate)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--engine",choices=["kitten","omnivoice","oron","vits","mms"],required=True)
    p.add_argument("--model",type=Path,required=True)
    p.add_argument("--frontend",type=Path)
    p.add_argument("--device",choices=["cpu","cuda"],default="cpu")
    p.add_argument("--speaker",default="")
    p.add_argument("--input",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    import numpy as np
    import soundfile as sf
    data=json.loads(a.input.read_text(encoding="utf-8"))
    if data.get("research_only") is not True or data.get("consented_reference") is not True:
        raise ValueError("Noncommercial research and authorized reference required")
    start=time.perf_counter()
    if a.engine=="kitten": engine=KittenStudent(a.model,a.frontend)
    elif a.engine=="omnivoice": engine=OmniVoiceResearch(a.model,a.device)
    elif a.engine=="oron": engine=OronResearch(a.model,a.device,a.speaker)
    elif a.engine=="vits": engine=VITSResearch(a.model,a.device,a.speaker)
    else: engine=MMSResearch(a.model,a.device)
    loaded=time.perf_counter()
    audio,sr=engine.speak(data["text"],Path(data["ref"]),data.get("ref_text",""))
    audio=np.asarray(audio,dtype=np.float32).reshape(-1)
    if not len(audio) or not np.isfinite(audio).all() or np.max(np.abs(audio))<0.001:
        raise RuntimeError("Empty, silent or invalid audio")
    sf.write(str(a.output),audio,sr,subtype="PCM_16")
    print(json.dumps({"engine":a.engine,"load_s":loaded-start,"inference_s":time.perf_counter()-loaded,"audio_s":len(audio)/sr,"sample_rate":sr}))
def run_with_recovery():
    import subprocess
    args=sys.argv[1:]
    if '--device' not in args or os.environ.get('RAINYDUB_VOICE_CHILD')=='1':
        return main()
    pos=args.index('--device')+1
    if args[pos:pos+1]!=['cuda']:
        return main()
    env=dict(os.environ,RAINYDUB_VOICE_CHILD='1',PYTHONUTF8='1')
    attempt=subprocess.run([sys.executable,str(Path(__file__).resolve()),*args],env=env,stderr=subprocess.PIPE)
    if not attempt.returncode:
        return
    error=attempt.stderr.decode('utf-8','replace')
    if not any(s in error.lower() for s in ('out of memory','cuda not available','cuda is not available','cuda error: memory allocation','cublas_status_alloc_failed','torch not compiled with cuda enabled','found no nvidia driver')):
        sys.stderr.write(error)
        raise SystemExit(attempt.returncode)
    print('CUDA failed. Retrying on CPU.',file=sys.stderr)
    args[pos]='cpu'
    os.environ['OMP_NUM_THREADS']='2'
    os.environ['MKL_NUM_THREADS']='2'
    sys.argv[1:]=args
    return main()

if __name__=="__main__":
    run_with_recovery()
