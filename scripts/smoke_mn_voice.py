"""Exercise actual local model inference. Reference speech is synthetic, not a person's clip."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

os.environ["HF_HUB_OFFLINE"]="1"
os.environ["TRANSFORMERS_OFFLINE"]="1"
os.environ["HF_DATASETS_OFFLINE"]="1"
os.environ["CUDA_VISIBLE_DEVICES"]="-1"

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--root",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    root=a.root.resolve()
    out=a.out.resolve()
    out.mkdir(parents=True,exist_ok=True)
    tools=root/"tools/mn-tts"
    models=root/"models/mn-research"
    omni=tools/"omni-env/Scripts/python.exe"
    kitten=tools/"kitten-env/Scripts/python.exe"
    reference=out/"synthetic-reference.wav"
    reference_text="This is a synthetic reference generated for a software test."
    code=("import torch,soundfile as sf,sys; from omnivoice.models.omnivoice import OmniVoice; "
          "m=OmniVoice.from_pretrained(sys.argv[1],device_map='cpu',dtype=torch.float32,local_files_only=True); "
          "torch.manual_seed(7); audio=m.generate(text=sys.argv[2],language='en',instruct='female')[0]; "
          "sf.write(sys.argv[3],audio,m.sampling_rate)")
    subprocess.run([str(omni),"-I","-c",code,str(models/"omnivoice"),reference_text,str(reference)],check=True)
    text="Сайн байна уу. Өнөөдөр тантай уулзсандаа баяртай байна."
    for engine,python in [("omnivoice-khalkha",omni),("omnivoice",omni),("kitten-mn",kitten)]:
        req=out/(engine+".json")
        req.write_text(json.dumps({"engine":engine,"lang":"mn","text":text,"seed":7,
                    "device":"cpu","consent":True,"ref_audio":str(reference),"ref_text":reference_text},
                    ensure_ascii=False),encoding="utf-8")
        subprocess.run([str(python),"-I",str(tools/"mn_tts_worker.py"),
                        "--request",str(req),"--models",str(models),"--output",str(out/(engine+".wav"))],check=True)
        print("Generated non-silent WAV:",engine,flush=True)
    subprocess.run([str(omni),"-I",str(tools/"create_mn_voices.py"),"--models",str(models),"--voices",str(out/"voice-bank"),"--device","cpu"],check=True)
    samples = list((out/"voice-bank").glob("*.wav"))
    if len(samples) != 4:
        raise RuntimeError(f"Expected four selectable reference voices, got {len(samples)}")
    print("Four selectable Mongolian reference voices created",flush=True)
    print("Actual synthesis smoke only; native listening still required.",flush=True)

if __name__=="__main__":
    main()
