"""Pinned research-only models. Run under a dedicated environment; nothing is staged by the paid installer."""
import argparse, hashlib, json, shutil
from pathlib import Path
from huggingface_hub import snapshot_download

KITTEN="sergei10a/mongolian-tts-voice-clone-kitten-student"
KITTEN_REV="a104752657020595ddb935a839e3f7e0a16cb372"
FRONTEND="sergei10a/mongolian-tts-voice-clone-kitten-teacher"
FRONTEND_REV="1fe42c2f7755dd8d9588b24e3d481b2effde4aa2"
OMNI="k2-fsa/OmniVoice"
OMNI_REV="3fc979d1cd72492cd679c5ac2611e0d7ac047ba1"
KIT_HASH={
 "onnx/decoder.onnx":"96c954f31fc8bd61c21d851fec6fa794558ef861cdb89dc88cbc2101a09a8d8c",
 "onnx/encoder.onnx":"63d5c9ae771e15cd37e29a34f0b3170c335ca06f4fba8dff29de6cd049046b48",
 "onnx/style.onnx":"eaa177a616fd9cf1e85da01e8ac26bb2a2be2a572d14bedb08accca0df7a1a7e"}
OMNI_HASH={
 "model.safetensors":"730839316de585f4c8298ec0e1712efc10fb19c6fa4e36eb741cb8d51ebcf6aa",
 "audio_tokenizer/model.safetensors":"fe7c5e8785e0a05833e1bfc3e002ec7f55af21e306b2e7154a448c1f54ccfb0d"}
def verify(root, hashes):
 for name,expected in hashes.items():
  with (root/name).open("rb") as f:
   if hashlib.file_digest(f,"sha256").hexdigest()!=expected: raise RuntimeError("checksum mismatch: "+name)
def main():
 p=argparse.ArgumentParser();p.add_argument("--engine",choices=["kitten","omnivoice"],required=True);p.add_argument("--root",type=Path,required=True);p.add_argument("--noncommercial",action="store_true");a=p.parse_args()
 if not a.noncommercial: raise SystemExit("These models are for noncommercial research only")
 root=a.root.resolve();root.mkdir(parents=True,exist_ok=True)
 if a.engine=="kitten":
  snapshot_download(KITTEN,revision=KITTEN_REV,local_dir=root/"kitten",allow_patterns=["onnx/*.onnx","README.md"])
  verify(root/"kitten",KIT_HASH)
  snapshot_download(FRONTEND,revision=FRONTEND_REV,local_dir=root/"kitten-frontend",allow_patterns=["code/*","code/g2p/*","code/g2p/tests/*","README.md"])
  directory=root/"kitten-frontend"
  checks={}
  for line in (directory/"code/MANIFEST.sha256").read_text().splitlines():
   digest,name=line.split(maxsplit=1)
   if name.startswith("code/g2p/") or name=="code/word_index_dict_mn.txt": checks[name]=digest
  verify(directory,checks)
 else:
  snapshot_download(OMNI,revision=OMNI_REV,local_dir=root/"omnivoice",allow_patterns=["*.json","*.txt","*.safetensors","audio_tokenizer/*","README.md","LICENSE*","*.model"])
  verify(root/"omnivoice",OMNI_HASH)
 shutil.copyfile(Path(__file__).with_name("worker.py"),root/"worker.py")
 print("Pinned noncommercial model prepared:",a.engine)
if __name__=="__main__":main()
