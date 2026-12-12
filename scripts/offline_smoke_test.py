#!/usr/bin/env python3
"""Post-install offline runtime smoke test. Run with networking disconnected."""
from __future__ import annotations
import argparse,json,os,subprocess,tempfile,time,urllib.request
from pathlib import Path
def run(cmd,env):
 return subprocess.run(cmd,env=env,capture_output=True,text=True,timeout=180)
def main():
 ap=argparse.ArgumentParser(); ap.add_argument("--root",type=Path,required=True); ap.add_argument("--worker",type=Path); a=ap.parse_args()
 root=a.root.resolve(); worker=(a.worker.resolve() if a.worker else root.parent/"engine/borodub_worker.py"); ff=root/"ffmpeg/bin/ffmpeg.exe"; fp=root/"ffmpeg/bin/ffprobe.exe"; ollama=root/"ollama/ollama.exe"; results=[]
 def ck(n,ok,d=""):
  results.append({"name":n,"passed":bool(ok),"detail":d}); print(("PASS " if ok else "FAIL ")+n+(" — "+d if d else ""))
 for n,p in (("ffmpeg",ff),("ffprobe",fp),("ollama-runtime",ollama)): ck(n,p.is_file(),str(p))
 runtimes=[("python-core",root/"python/python.exe","import faster_whisper; import pyannote.audio; import torch"),
 ("python-vits",root/"python-vits/python.exe","import torch; import TTS"),
 ("python-oron",root/"python-oron/python.exe","import f5_tts; import oron_tts; import torch; import torchaudio; import vocos; import soundfile")]
 for name,exe,code in runtimes:
  ck(name+"-runtime",exe.is_file(),str(exe))
  if exe.is_file():
   p=run([str(exe),"-I","-c",code],os.environ.copy()); ck(name+"-offline-packages",p.returncode==0,(p.stdout+p.stderr)[-900:])
 if ff.is_file() and fp.is_file():
  env=os.environ.copy(); env.update({"PATH":str(ff.parent)+os.pathsep+env.get("PATH",""),"HF_HUB_OFFLINE":"1","TRANSFORMERS_OFFLINE":"1","HF_DATASETS_OFFLINE":"1","HF_HUB_DISABLE_TELEMETRY":"1","NO_PROXY":"*","no_proxy":"*"})
  with tempfile.TemporaryDirectory(prefix="borodub-offline-") as td:
   wav=Path(td)/"tone.wav"; g=run([str(ff),"-hide_banner","-loglevel","error","-y","-f","lavfi","-i","sine=frequency=440:duration=1","-ar","16000","-ac","1",str(wav)],env); ck("ffmpeg-audio-generation",g.returncode==0,g.stderr[-500:])
   q=run([str(fp),"-v","error","-show_entries","format=duration","-of","json",str(wav)],env); ck("ffprobe-audio-inspection",q.returncode==0 and "duration" in q.stdout,q.stdout[-400:]+q.stderr[-400:])
  ck("worker-script",worker.is_file(),str(worker))
  if worker.is_file():
   worker_env=env.copy(); worker_env.update({"BORODUB_FFMPEG":str(ff),"BORODUB_FFPROBE":str(fp),"BORODUB_ASR_MODEL_PATH":str(root/"models/asr/faster-whisper-small"),"HF_HUB_OFFLINE":"1","TRANSFORMERS_OFFLINE":"1"})
   asr=run([str(root/"python/python.exe"),str(worker),"transcribe",str(wav),"--model-path",str(root/"models/asr/faster-whisper-small"),"--device","cpu","--compute-type","int8"],worker_env)
   ck("offline-asr-inference",asr.returncode==0 and '"ok": true' in asr.stdout,(asr.stdout+asr.stderr)[-1000:])
   voices=run([str(root/"python-vits/python.exe"),str(worker),"list-voices",str(root/"models/vits")],worker_env)
   try:
    names=json.loads(voices.stdout)["result"]["voices"]; voice=names[0] if names else ""
   except Exception: voice=""
   ck("vits-voice-catalog",bool(voice),(voices.stdout+voices.stderr)[-800:])
   if voice:
    out=Path(tempfile.gettempdir())/"borodub-vits-smoke.wav"
    synth=run([str(root/"python-vits/python.exe"),str(worker),"synthesize","vits","Сайн байна уу.",str(out),str(root/"models/vits"),"--speaker",voice],worker_env)
    ck("offline-vits-inference",synth.returncode==0 and out.is_file() and out.stat().st_size>1000,(synth.stdout+synth.stderr)[-1000:])
   for gender in ("male","female"):
    out=Path(tempfile.gettempdir())/("borodub-oron-"+gender+"-smoke.wav")
    synth=run([str(root/"python-oron/python.exe"),str(worker),"synthesize","oron","Сайн байна уу.",str(out),str(root/"models/oron"),"--speaker",gender],worker_env)
    ck("offline-oron-"+gender+"-inference",synth.returncode==0 and out.is_file() and out.stat().st_size>1000,(synth.stdout+synth.stderr)[-1000:])
   diar=root/"models/diarization"
   if diar.is_dir() and (diar/"LICENSE.txt").is_file():
    result=run([str(root/"python/python.exe"),str(worker),"diarize",str(wav),str(diar)],worker_env)
    ck("offline-diarization-inference",result.returncode==0,(result.stdout+result.stderr)[-1000:])
 asr=root/"models/asr/faster-whisper-small"; vits=root/"models/vits"; oron=root/"models/oron"
 trmeta=root/"models/translation/manifest.json"
 qwen_manifest=root/"ollama/models/manifests/registry.ollama.ai/library/qwen2.5/7b"
 ck("asr-model",asr.is_dir(),"local faster-whisper model")
 ck("vits-model",all((vits/x).is_file() for x in ("best_model.pth","config.json","speakers.pth")),"local Mongolian VITS")
 ck("oron-model",all((oron/x).is_file() for x in ("model.safetensors","vocab.txt","voices/male.wav","voices/male.txt","voices/female.wav","voices/female.txt")) and (oron/"vocos-mel-24khz").is_dir(),"OronTTS, both voice references and Vocos")
 ck("translation-model-manifest",trmeta.is_file() and qwen_manifest.is_file(),"Ollama Qwen2.5 7B model manifest")
 ck("translation-model-blobs",(root/"ollama/models/blobs").is_dir() and any((root/"ollama/models/blobs").iterdir()),"local Ollama model blobs")
 ck("diarization-import-slot",(root/"models/diarization").is_dir(),"optional user-imported model")
 # Run an actual local translation request. No external host is used.
 if ollama.is_file() and qwen_manifest.is_file():
  ollama_env=os.environ.copy(); ollama_env.update({"OLLAMA_HOST":"127.0.0.1:11434","OLLAMA_MODELS":str(root/"ollama/models")})
  proc=None
  try:
   proc=subprocess.Popen([str(ollama),"serve"],env=ollama_env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
   ready=False
   for _ in range(90):
    try:
     with urllib.request.urlopen("http://127.0.0.1:11434/api/tags",timeout=2) as response:
      ready=response.status==200
     if ready: break
    except Exception: time.sleep(1)
   if ready:
    payload=json.dumps({"model":"qwen2.5:7b","prompt":"Translate into Mongolian: Hello, how are you?","stream":False}).encode()
    req=urllib.request.Request("http://127.0.0.1:11434/api/generate",data=payload,headers={"Content-Type":"application/json"})
    with urllib.request.urlopen(req,timeout=240) as response: data=json.loads(response.read().decode("utf-8"))
    ck("offline-translation-inference",bool(data.get("response","").strip()),"Qwen2.5 7B local inference")
   else: ck("offline-translation-inference",False,"Ollama did not become ready")
  except Exception as e: ck("offline-translation-inference",False,str(e))
  finally:
   if proc and proc.poll() is None: proc.terminate()
 report={"release_ready":all(x["passed"] for x in results if x["name"]!="diarization-import-slot"),"checks":results}; print(json.dumps(report,indent=2))
 return 0 if report["release_ready"] else 1
if __name__=="__main__": raise SystemExit(main())
