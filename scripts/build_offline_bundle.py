#!/usr/bin/env python3
"""Validate and stage a complete BoroDUB Windows offline runtime."""
from __future__ import annotations
import argparse, hashlib, json, shutil, sys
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
  p=source/item["path"]
  ok=p.is_dir() if item["kind"]=="directory" else p.is_file()
  if not ok: errors.append("Missing required %s: %s"%(item["id"],p))
  elif p.is_file(): files.append({"id":item["id"],"path":item["path"],"sha256":digest(p)})
 p=source/"python/python.exe"
 if p.is_file():
  pths=list((source/"python").glob("*._pth"))
  if not pths or not any("import site" in x.read_text(encoding="utf-8",errors="ignore") for x in pths):
   errors.append("Python embeddable runtime must enable import site in python*._pth")
  site=source/"python/Lib/site-packages"
  for module in ("faster_whisper","torch","TTS","f5_tts","soundfile"):
   if not (site/module).exists() and not list(site.glob(module+"-*.dist-info")):
    errors.append("Missing offline Python package: "+module)
 else: errors.append("Python runtime missing")
 for rel in spec["license_notices"]:
  if not (source/rel).is_file(): errors.append("Missing model license notice: "+rel)
 if not any((source/"ffmpeg"/n).exists() for n in ("LICENSE","LICENSES","COPYING")):
  errors.append("FFmpeg license notices missing")
 for rel in ("models/translation","models/diarization"):
  d=source/rel
  if d.exists() and not (d/"LICENSE.txt").is_file():
   errors.append("Imported model needs LICENSE.txt and provenance: "+rel)
 return errors,{"schema_version":1,"files":files}
def main():
 ap=argparse.ArgumentParser()
 ap.add_argument("--source",type=Path,default=ROOT/"offline-runtime")
 ap.add_argument("--dest",type=Path,default=ROOT/"src-tauri/offline-runtime")
 ap.add_argument("--validate-only",action="store_true")
 a=ap.parse_args(); src=a.source.resolve()
 if not src.is_dir(): print("Offline payload folder not found:",src,file=sys.stderr); return 2
 errors,integrity=validate(src)
 if errors:
  print("OFFLINE BUNDLE BLOCKED:")
  for e in errors: print(" -",e)
  return 1
 if a.validate_only: print("Offline payload validation passed."); return 0
 if a.dest.exists(): shutil.rmtree(a.dest)
 a.dest.parent.mkdir(parents=True,exist_ok=True); shutil.copytree(src,a.dest)
 (a.dest/"SHA256SUMS.json").write_text(json.dumps(integrity,indent=2)+"\\n",encoding="utf-8")
 print("Staged verified offline payload:",a.dest); return 0
if __name__=="__main__": raise SystemExit(main())
