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
 p=argparse.ArgumentParser();p.add_argument("--engine",choices=["kitten","omnivoice","oron","vits","mms"],required=True);p.add_argument("--root",type=Path,required=True);p.add_argument("--noncommercial",action="store_true");a=p.parse_args()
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
 elif a.engine=="omnivoice":
  snapshot_download(OMNI,revision=OMNI_REV,local_dir=root/"omnivoice",allow_patterns=["*.json","*.txt","*.safetensors","audio_tokenizer/*","README.md","LICENSE*","*.model"])
  verify(root/"omnivoice",OMNI_HASH)
 elif a.engine=="oron":
  folder=root/"oron"
  snapshot_download("btsee/oron-tts",revision="86946b23a59753dc6a074f59a81dc717b4d18535",local_dir=folder,allow_patterns=["model.safetensors","vocab.txt","voices/*","README.md"])
  verify(folder,{"model.safetensors":"7c5c9f86c92ef22d62e9ca8e3d169e6f15c48d15f8fc7c517590091347d8997a","voices/female.wav":"35da6a6b1afebe65d47af87d3aa5b112340a3b7255b9c6c41d0a99569fbd98a4","voices/male.wav":"a469e694fa88aca5ea0fbd70955e7cdb7046b70aa0af203de1f36c75f886c7b4"})
  snapshot_download("charactr/vocos-mel-24khz",revision="0feb3fdd929bcd6649e0e7c5a688cf7dd012ef21",local_dir=folder/"vocos",allow_patterns=["config.yaml","pytorch_model.bin"])
  verify(folder/"vocos",{"pytorch_model.bin":"97ec976ad1fd67a33ab2682d29c0ac7df85234fae875aefcc5fb215681a91b2a"})
 elif a.engine=="vits":
  folder=root/"vits"
  snapshot_download("Bokhbat/mongolian-vits-tts",revision="61ec0fb022be472719954a2ee29949da33c32cfd",local_dir=folder,allow_patterns=["best_model.pth","config.json","speakers.pth","README.md"])
  verify(folder,{"best_model.pth":"3b58dc4f2481a9338a0679e9bb15c22d5c5ad785deb270796cc4abe7f58f47b4","speakers.pth":"e5018657a857508e7523efa36dcfc08936dd0d19b282ae303868752b83143d06"})
 else:
  folder=root/"mms"
  snapshot_download("facebook/mms-tts-mon",revision="4079cfbea1b6c96b53316bfd20aa93f8a50dfc9d",local_dir=folder,allow_patterns=["*.json","model.safetensors","README.md"])
  verify(folder,{"model.safetensors":"e93d285d4a143e0bfa95115f934b6aa35afb51bb3f986c76a8951ac26ed167f1"})
 shutil.copyfile(Path(__file__).with_name("worker.py"),root/"worker.py")
 print("Pinned noncommercial model prepared:",a.engine)
if __name__=="__main__":main()
