#!/usr/bin/env python3
"""Post-install offline runtime smoke test. Run with networking disconnected."""
from __future__ import annotations
import argparse,json,os,subprocess,tempfile
from pathlib import Path
def run(cmd,env):
 return subprocess.run(cmd,env=env,capture_output=True,text=True,timeout=180)
def main():
 ap=argparse.ArgumentParser(); ap.add_argument("--root",type=Path,required=True); a=ap.parse_args()
 root=a.root.resolve(); py=root/"python/python.exe"; ff=root/"ffmpeg/bin/ffmpeg.exe"; fp=root/"ffmpeg/bin/ffprobe.exe"
 results=[]
 def ck(name,ok,detail=""):
  results.append({"name":name,"passed":bool(ok),"detail":detail})
  print(("PASS " if ok else "FAIL ")+name+(" — "+detail if detail else ""))
 ck("python-runtime",py.is_file(),str(py)); ck("ffmpeg",ff.is_file(),str(ff)); ck("ffprobe",fp.is_file(),str(fp))
 if not all(x.is_file() for x in (py,ff,fp)): return 1
 env=os.environ.copy(); env.update({"PATH":str(ff.parent)+os.pathsep+env.get("PATH",""),"HF_HUB_OFFLINE":"1","TRANSFORMERS_OFFLINE":"1","HF_DATASETS_OFFLINE":"1","HF_HUB_DISABLE_TELEMETRY":"1","NO_PROXY":"*","no_proxy":"*","BORODUB_FFMPEG":str(ff),"BORODUB_FFPROBE":str(fp)})
 code="import faster_whisper,torch,soundfile; import TTS; import f5_tts; print('imports-ok')"
 p=run([str(py),"-I","-c",code],env); ck("offline-python-dependencies",p.returncode==0,(p.stdout+p.stderr)[-1200:])
 with tempfile.TemporaryDirectory(prefix="borodub-offline-") as td:
  wav=Path(td)/"tone.wav"; g=run([str(ff),"-hide_banner","-loglevel","error","-y","-f","lavfi","-i","sine=frequency=440:duration=1","-ar","16000","-ac","1",str(wav)],env)
  ck("ffmpeg-audio-generation",g.returncode==0,g.stderr[-500:])
  q=run([str(fp),"-v","error","-show_entries","format=duration","-of","json",str(wav)],env)
  ck("ffprobe-audio-inspection",q.returncode==0 and "duration" in q.stdout,q.stdout[-500:]+q.stderr[-500:])
 checks=[
  ("asr-model",(root/"models/asr/faster-whisper-small").is_dir()),
  ("vits-model",all((root/"models/vits"/n).is_file() for n in ("best_model.pth","config.json","speakers.pth"))),
  ("oron-model",all((root/"models/oron"/n).is_file() for n in ("model.safetensors","vocab.txt")) and (root/"models/oron/vocos-mel-24khz").is_dir()),
  ("translation-model",(root/"models/translation").is_dir() and any((root/"models/translation").iterdir())),
  ("diarization-import-folder",(root/"models/diarization").is_dir())
 ]
 for n,ok in checks: ck(n,ok,"Diarization is optional; import a separately licensed pack.")
 print(json.dumps({"release_ready":all(x["passed"] for x in results if x["name"]!="diarization-import-folder"),"checks":results},indent=2))
 return 0 if all(x["passed"] for x in results if x["name"]!="diarization-import-folder") else 1
if __name__=="__main__": raise SystemExit(main())
