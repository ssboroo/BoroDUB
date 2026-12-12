#!/usr/bin/env python3
"""Validate and stage a complete BoroDUB Windows offline runtime."""
from __future__ import annotations
import argparse,hashlib,json,shutil,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
MANIFEST=ROOT/"packaging/windows/offline-pack.example.json"
def digest(p):
 h=hashlib.sha256()
 with p.open("rb") as f:
  for chunk in iter(lambda:f.read(1024*1024),b""): h.update(chunk)
 return h.hexdigest()
def validate(source):
 spec=json.loads(MANIFEST.read_text(encoding="utf-8")); errors=[]; files=[]
 for item in spec["required"]:
  p=source/item["path"]; ok=p.is_dir() if item["kind"]=="directory" else p.is_file()
  if not ok: errors.append("Missing required %s: %s"%(item["id"],p))
  elif p.is_file(): files.append({"id":item["id"],"path":item["path"],"sha256":digest(p)})
 for runtime in ("python","python-vits","python-oron"):
  home=source/runtime; exe=home/"python.exe"
  if not exe.is_file(): continue
  pths=list(home.glob("*._pth"))
  if not pths or not any("import site" in x.read_text(encoding="utf-8",errors="ignore") for x in pths):
   errors.append(runtime+": enable import site in python*._pth")
  site=home/"Lib/site-packages"
  packages={"python":["faster_whisper","pyannote","torch"],"python-vits":["TTS","torch"],"python-oron":["f5_tts","oron_tts","soundfile","torch","torchaudio","vocos"]}[runtime]
  for module in packages:
   if not (site/module).exists() and not list(site.glob(module+"-*.dist-info")):
    errors.append(runtime+": missing package "+module)
 # Model packs must contain their actual weight/tokenizer files, not just empty folders.
 asr=source/"models/asr/faster-whisper-small"
 for rel in ("model.bin","config.json","tokenizer.json","vocabulary.txt"):
  if not (asr/rel).is_file(): errors.append("ASR model file missing: "+str(asr/rel))
 oron=source/"models/oron"
 for rel in ("model.safetensors","vocab.txt","voices/male.wav","voices/male.txt","voices/female.wav","voices/female.txt"):
  if not (oron/rel).is_file(): errors.append("OronTTS asset missing: "+str(oron/rel))
 vocoder=oron/"vocos-mel-24khz"
 for rel in ("config.json","model.safetensors","preprocessor_config.json"):
  if not (vocoder/rel).is_file(): errors.append("Vocos model file missing: "+str(vocoder/rel))
 model_lock=source/"models/model-lock.json"
 if not model_lock.is_file():
  errors.append("Missing models/model-lock.json with upstream revisions and file checksums")
 else:
  try:
   lock=json.loads(model_lock.read_text(encoding="utf-8"))
   for key in ("asr","vits","oron","vocos"):
    if key not in lock or not lock[key].get("revision"): errors.append("Model lock missing revision: "+key)
    else:
     folder={"asr":source/"models/asr/faster-whisper-small","vits":source/"models/vits",
             "oron":source/"models/oron","vocos":vocoder}[key]
     for item in lock[key].get("files",[]):
      f=folder/item["path"]
      if not f.is_file(): errors.append("Locked model file missing: "+str(f))
      elif f.stat().st_size != int(item.get("size",-1)) or digest(f) != item.get("sha256"):
       errors.append("Locked model file integrity mismatch: "+str(f))
  except Exception as e: errors.append("Invalid model-lock.json: "+str(e))
 for rel in spec["license_notices"]:
  if not (source/rel).is_file(): errors.append("Missing model license notice: "+rel)
 if not any((source/"ffmpeg"/n).exists() for n in ("LICENSE","LICENSES","LICENSES.txt","COPYING")):
  errors.append("FFmpeg redistribution notices missing")
 translation=source/"models/translation/manifest.json"
 if translation.is_file():
  try:
   meta=json.loads(translation.read_text(encoding="utf-8"))
   for key in ("model","tag","digest","license","source"):
    if not meta.get(key): errors.append("Translation manifest missing field: "+key)
   if meta.get("model") != "qwen2.5" or meta.get("tag") != "7b":
    errors.append("Bundled translation model must match worker default qwen2.5:7b")
   ollama_manifest=source/"ollama/models/manifests/registry.ollama.ai/library/qwen2.5/7b"
   if ollama_manifest.is_file():
    om=json.loads(ollama_manifest.read_text(encoding="utf-8"))
    layers=[om.get("config",{})]+om.get("layers",[])
    digests=[]
    for layer in layers:
     dg=layer.get("digest","")
     if dg.startswith("sha256:"):
      digests.append(dg)
      blob=source/"ollama/models/blobs"/("sha256-"+dg.split(":",1)[1])
      if not blob.is_file(): errors.append("Ollama model blob missing: "+dg)
      elif digest(blob) != dg.split(":",1)[1]: errors.append("Ollama model blob SHA-256 mismatch: "+dg)
    expected=str(meta.get("digest","")).strip()
    if expected and expected.removeprefix("sha256:") != digest(ollama_manifest):
     errors.append("Translation manifest digest does not match the bundled Ollama tag manifest SHA-256")
  except Exception as e: errors.append("Invalid translation model manifest: "+str(e))
 diar=source/"models/diarization"
 if diar.exists() and not (diar/"LICENSE.txt").is_file():
  errors.append("Imported diarization pack requires LICENSE.txt and provenance")
 files=[{"path":p.relative_to(source).as_posix(),"sha256":digest(p),"size":p.stat().st_size} for p in sorted(source.rglob("*")) if p.is_file() and p.name != "SHA256SUMS.json"]
 return errors,{"schema_version":1,"files":files}
def main():
 ap=argparse.ArgumentParser(); ap.add_argument("--source",type=Path,default=ROOT/"offline-runtime"); ap.add_argument("--dest",type=Path,default=ROOT/"src-tauri/offline-runtime"); ap.add_argument("--validate-only",action="store_true"); a=ap.parse_args()
 src=a.source.resolve()
 if not src.is_dir(): print("Offline payload folder not found:",src,file=sys.stderr); return 2
 errors,integrity=validate(src)
 if errors:
  print("OFFLINE BUNDLE BLOCKED:")
  for e in errors: print(" -",e)
  return 1
 if a.validate_only: print("Offline payload validation passed."); return 0
 if src == a.dest.resolve():
  a.dest.mkdir(parents=True,exist_ok=True)
  (a.dest/"SHA256SUMS.json").write_text(json.dumps(integrity,indent=2)+"\n",encoding="utf-8")
 else:
  if a.dest.exists(): shutil.rmtree(a.dest)
  a.dest.parent.mkdir(parents=True,exist_ok=True); shutil.copytree(src,a.dest)
  (a.dest/"SHA256SUMS.json").write_text(json.dumps(integrity,indent=2)+"\n",encoding="utf-8")
 print("Staged verified offline payload:",a.dest); return 0
if __name__=="__main__": raise SystemExit(main())
