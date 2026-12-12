#!/usr/bin/env python3
"""Post-install offline runtime smoke test. Run with networking disconnected."""
from __future__ import annotations
import argparse,json,os,subprocess,tempfile
from pathlib import Path
def run(cmd,env):
 return subprocess.run(cmd,env=env,capture_output=True,text=True,timeout=180)
def main():
 ap=argparse.ArgumentParser(); ap.add_argument("--root",type=Path,required=True); a=ap.parse_args()
 root=a.root.resolve(); ff=root/"ffmpeg/bin/ffmpeg.exe"; fp=root/"ffmpeg/bin/ffprobe.exe"; ollama=root/"ollama/ollama.exe"; results=[]
 def ck(n,ok,d=""):
  results.append({"name":n,"passed":bool(ok),"detail":d}); print(("PASS " if ok else "FAIL ")+n+(" — "+d if d else ""))
 for n,p in (("ffmpeg",ff),("ffprobe",fp),("ollama-runtime",ollama)): ck(n,p.is_file(),str(p))
 runtimes=[("python-core",root/"python/python.exe","import faster_whisper"),
 ("python-vits",root/"python-vits/python.exe","import torch; import TTS"),
 ("python-oron",root/"python-oron/python.exe","import f5_tts; import soundfile")]
 for name,exe,code in runtimes:
  ck(name+"-runtime",exe.is_file(),str(exe))
  if exe.is_file():
   p=run([str(exe),"-I","-c",code],os.environ.copy()); ck(name+"-offline-packages",p.returncode==0,(p.stdout+p.stderr)[-900:])
 if ff.is_file() and fp.is_file():
  env=os.environ.copy(); env.update({"PATH":str(ff.parent)+os.pathsep+env.get("PATH",""),"HF_HUB_OFFLINE":"1","TRANSFORMERS_OFFLINE":"1","HF_DATASETS_OFFLINE":"1","HF_HUB_DISABLE_TELEMETRY":"1","NO_PROXY":"*","no_proxy":"*"})
  with tempfile.TemporaryDirectory(prefix="borodub-offline-") as td:
   wav=Path(td)/"tone.wav"; g=run([str(ff),"-hide_banner","-loglevel","error","-y","-f","lavfi","-i","sine=frequency=440:duration=1","-ar","16000","-ac","1",str(wav)],env); ck("ffmpeg-audio-generation",g.returncode==0,g.stderr[-500:])
   q=run([str(fp),"-v","error","-show_entries","format=duration","-of","json",str(wav)],env); ck("ffprobe-audio-inspection",q.returncode==0 and "duration" in q.stdout,q.stdout[-400:]+q.stderr[-400:])
 for n,p in [("asr-model",root/"models/asr/faster-whisper-small"),("vits-model",root/"models/vits"),("oron-model",root/"models/oron"),("translation-model-manifest",root/"models/translation/manifest.json")]:
  ok=p.is_file() if p.is_file() else p.is_dir()
  if n=="vits-model": ok=all((p/x).is_file() for x in ("best_model.pth","config.json","speakers.pth"))
  if n=="oron-model": ok=all((p/x).is_file() for x in ("model.safetensors","vocab.txt")) and (p/"vocos-mel-24khz").is_dir()
  ck(n,ok,"required offline model payload")
 ck("diarization-import-slot",(root/"models/diarization").is_dir(),"optional user-imported model")
 report={"release_ready":all(x["passed"] for x in results if x["name"]!="diarization-import-slot"),"checks":results}; print(json.dumps(report,indent=2))
 return 0 if report["release_ready"] else 1
if __name__=="__main__": raise SystemExit(main())
