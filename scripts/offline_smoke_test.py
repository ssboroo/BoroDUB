#!/usr/bin/env python3
"""Full post-install offline acceptance: ASR -> Mongolian translation -> male/female TTS -> MP4."""
from __future__ import annotations
import argparse, json, os, subprocess, tempfile, time, urllib.request
from pathlib import Path

def run(cmd, env, timeout=900):
    return subprocess.run([str(x) for x in cmd], env=env, capture_output=True,
                          text=True, encoding="utf-8", errors="replace", timeout=timeout)

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--root",type=Path,required=True,help="Installed offline-runtime directory")
    ap.add_argument("--media",type=Path,required=True,help="Real speech video used for offline end-to-end acceptance")
    ap.add_argument("--worker",type=Path)
    ap.add_argument("--output",type=Path,default=Path("borodub-offline-acceptance"))
    a=ap.parse_args()
    root=a.root.resolve(); media=a.media.resolve(); out=a.output.resolve()
    worker=a.worker.resolve() if a.worker else root.parent/"engine"/"borodub_worker.py"
    out.mkdir(parents=True,exist_ok=True)
    ff=root/"ffmpeg/bin/ffmpeg.exe"; fp=root/"ffmpeg/bin/ffprobe.exe"
    ollama=root/"ollama/ollama.exe"; ollama_models=root/"ollama/models"
    core=root/"python/python.exe"; vits_py=root/"python-vits/python.exe"; oron_py=root/"python-oron/python.exe"
    asr=root/"models/asr/faster-whisper-small"; vits=root/"models/vits"; oron=root/"models/oron"
    results=[]
    def ck(name,ok,detail=""):
        results.append({"name":name,"passed":bool(ok),"detail":str(detail)[:1400]})
        print(("PASS " if ok else "FAIL ")+name+(" — "+str(detail)[:300] if detail else ""))
    def worker_call(py,*args,timeout=900):
        return run([py,worker,*args],env,timeout)
    ck("media-input",media.is_file(),media)
    ck("worker-script",worker.is_file(),worker)
    for name,path in (("ffmpeg",ff),("ffprobe",fp),("ollama-runtime",ollama),
                      ("python-core",core),("python-vits",vits_py),("python-oron",oron_py)):
        ck(name,path.is_file(),path)
    for name,path,code in (
        ("core-packages",core,"import faster_whisper, pyannote.audio, torch"),
        ("vits-packages",vits_py,"import TTS, torch"),
        ("oron-packages",oron_py,"import f5_tts, oron_tts, soundfile, torch, torchaudio, vocos"),
    ):
        if path.is_file():
            p=run([path,"-I","-c",code],os.environ.copy(),180)
            ck(name,p.returncode==0,(p.stdout+p.stderr)[-1000:])
    ck("asr-model",asr.is_dir() and (asr/"model.bin").is_file(),asr)
    ck("vits-model",all((vits/x).is_file() for x in ("best_model.pth","config.json","speakers.pth")),vits)
    ck("oron-model",all((oron/x).is_file() for x in ("model.safetensors","vocab.txt","voices/male.wav","voices/male.txt","voices/female.wav","voices/female.txt")) and (oron/"vocos-mel-24khz").is_dir(),oron)
    ck("translation-model", (ollama_models/"manifests/registry.ollama.ai/library/qwen2.5/7b").is_file()
       and (ollama_models/"blobs").is_dir() and any((ollama_models/"blobs").iterdir()),ollama_models)
    for rel in ("models/asr/LICENSE.txt","models/vits/LICENSE.txt","models/oron/LICENSE.txt",
                "models/translation/LICENSE.txt","ollama/LICENSE.txt"):
        ck("license:"+rel,(root/rel).is_file(),rel)
    if not all(x["passed"] for x in results):
        print(json.dumps({"release_ready":False,"checks":results},ensure_ascii=False,indent=2))
        return 1
    env=os.environ.copy()
    env.update({
        "PATH":str(ff.parent)+os.pathsep+str(root/"python")+os.pathsep+str(root/"python-vits")+os.pathsep+str(root/"python-oron")+os.pathsep+env.get("PATH",""),
        "BORODUB_FFMPEG":str(ff),"BORODUB_FFPROBE":str(fp),
        "BORODUB_ASR_MODEL_PATH":str(asr),"BORODUB_VITS_MODEL_DIR":str(vits),
        "BORODUB_ORON_MODEL_DIR":str(oron),"BORODUB_ORON_VOCODER_PATH":str(oron/"vocos-mel-24khz"),
        "OLLAMA_HOST":"127.0.0.1:11434","OLLAMA_MODELS":str(ollama_models),"OLLAMA_NO_CLOUD":"1",
        "HF_HUB_OFFLINE":"1","TRANSFORMERS_OFFLINE":"1","HF_DATASETS_OFFLINE":"1",
        "HF_HUB_DISABLE_TELEMETRY":"1","DO_NOT_TRACK":"1","NO_PROXY":"*","no_proxy":"*",
    })
    ollama_proc=None
    try:
        ollama_proc=subprocess.Popen([str(ollama),"serve"],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        ready=False
        for _ in range(120):
            try:
                with urllib.request.urlopen("http://127.0.0.1:11434/api/tags",timeout=2) as response:
                    ready=response.status==200
                if ready: break
            except Exception: time.sleep(1)
        ck("ollama-local-ready",ready,"loopback-only local service")
        if not ready: raise RuntimeError("Bundled Ollama did not become ready")
        # Verify the model can actually generate a Mongolian translation without network access.
        payload=json.dumps({"model":"qwen2.5:7b","prompt":"Translate into natural Mongolian Cyrillic: Hello, how are you?","stream":False}).encode()
        req=urllib.request.Request("http://127.0.0.1:11434/api/generate",data=payload,headers={"Content-Type":"application/json"})
        with urllib.request.urlopen(req,timeout=300) as response: tr=json.loads(response.read().decode("utf-8"))
        ck("offline-qwen-inference",bool(tr.get("response","").strip()),tr.get("response",""))
        # Actual ASR on the supplied real video; fail if the worker merely returns an extraction warning.
        process=worker_call(core,"process",media,out/"asr","--device","cpu","--compute-type","int8",timeout=1800)
        ck("offline-asr-command",process.returncode==0,(process.stdout+process.stderr)[-1200:])
        if process.returncode: raise RuntimeError("ASR worker command failed")
        envelope=json.loads(process.stdout)
        trans=envelope.get("result",{}).get("transcription")
        if not trans or not trans.get("segments"): raise RuntimeError("ASR produced no transcript segments; cannot validate end-to-end dubbing")
        # Verify the separately bundled Mongolian VITS checkpoint with a real local utterance.
        catalog=worker_call(vits_py, 'list-voices', vits, timeout=1200)
        ck('offline-vits-catalog', catalog.returncode==0, (catalog.stdout+catalog.stderr)[-1000:])
        if catalog.returncode: raise RuntimeError('VITS voice catalog failed')
        vits_names=json.loads(catalog.stdout).get('result',{}).get('voices',[])
        if not vits_names: raise RuntimeError('VITS returned no speaker IDs')
        vits_wav=out/'vits-smoke.wav'
        vits_result=worker_call(vits_py, 'synthesize', 'vits', 'Монгол хэлний дуу оруулалтын туршилт.', vits_wav, vits, '--speaker', vits_names[0], timeout=1800)
        ck('offline-vits-inference', vits_result.returncode==0 and vits_wav.is_file() and vits_wav.stat().st_size>1000, (vits_result.stdout+vits_result.stderr)[-1000:])
        if vits_result.returncode: raise RuntimeError('VITS synthesis failed')
        source_json=out/"source-transcript.json"
        source_json.write_text(json.dumps(trans,ensure_ascii=False,indent=2),encoding="utf-8")
        ck("offline-asr-inference",True,f'{len(trans["segments"])} segments; language={trans.get("language")}')
        # Translation goes through the actual worker command, not a mocked/direct API shortcut.
        translated=worker_call(core,"translate",source_json,"--model","qwen2.5:7b",timeout=1800)
        ck("offline-translation-command",translated.returncode==0,(translated.stdout+translated.stderr)[-1200:])
        if translated.returncode: raise RuntimeError("Translation worker failed")
        translated_rows=json.loads(translated.stdout).get("result",{}).get("segments",[])
        if not translated_rows or any(not x.get("translation","").strip() for x in translated_rows):
            raise RuntimeError("Translation returned empty segment(s)")
        ck("offline-mongolian-translation",True,f"{len(translated_rows)} translated segments")
        # Force both fixed licensed Oron voices to be exercised in the same batch.
        batch=[]
        for i,item in enumerate(translated_rows):
            line=(item.get("translation") or "").strip()
            if not line: continue
            batch.append({**item,"id":i,"text":line,"voice":"male" if i%2==0 else "female"})
        batch_json=out/"translated-batch.json"
        batch_json.write_text(json.dumps(batch,ensure_ascii=False,indent=2),encoding="utf-8")
        tts=worker_call(oron_py,"synthesize-batch","oron",batch_json,out/"voice-stems",oron,"--speaker","female",timeout=3600)
        ck("offline-male-female-tts",tts.returncode==0,(tts.stdout+tts.stderr)[-1400:])
        if tts.returncode: raise RuntimeError("OronTTS batch synthesis failed")
        tts_result=json.loads(tts.stdout).get("result",{})
        stems=tts_result.get("items",[])
        if not stems: raise RuntimeError("TTS produced no audio stems")
        by_id={int(x["id"]):x["path"] for x in stems}
        render_rows=[]
        for item in batch:
            if int(item["id"]) in by_id:
                render_rows.append({**item,"audio_path":by_id[int(item["id"])]})
        if not any(x["voice"]=="male" for x in render_rows) or not any(x["voice"]=="female" for x in render_rows):
            raise RuntimeError("Both male and female TTS outputs were not produced")
        ck("both-voice-files",True,f"{len(render_rows)} stems")
        render_json=out/"render-segments.json"
        render_json.write_text(json.dumps(render_rows,ensure_ascii=False,indent=2),encoding="utf-8")
        dialogue=out/"dialogue-stem.wav"
        p=worker_call(core,"render-dialogue",render_json,dialogue)
        ck("dialogue-render",p.returncode==0,(p.stdout+p.stderr)[-1000:])
        if p.returncode: raise RuntimeError("Dialogue stem render failed")
        master=out/"master.wav"
        p=worker_call(core,"mix",dialogue,master,"--target-lufs","-16")
        ck("audio-master",p.returncode==0,(p.stdout+p.stderr)[-1000:])
        if p.returncode: raise RuntimeError("Audio mastering failed")
        srt=out/"mongolian.srt"
        p=worker_call(core,"make-srt",render_json,srt)
        ck("subtitle-export",p.returncode==0,(p.stdout+p.stderr)[-800:])
        if p.returncode: raise RuntimeError("SRT export failed")
        final=out/"BoroDUB_OFFLINE_ACCEPTANCE.mp4"
        p=worker_call(core,"export",media,master,final,"--subtitles",srt,timeout=1800)
        ck("mp4-export",p.returncode==0,(p.stdout+p.stderr)[-1000:])
        if p.returncode: raise RuntimeError("MP4 export failed")
        probe=worker_call(core,"probe",final)
        probe_data=json.loads(probe.stdout).get("result",{}) if probe.returncode==0 else {}
        has_av=bool(probe_data.get("video")) and bool(probe_data.get("audio"))
        ck("final-mp4-probe",probe.returncode==0 and final.is_file() and final.stat().st_size>100000 and has_av,
           (probe.stdout+probe.stderr)[-1000:])
        if probe.returncode or not has_av: raise RuntimeError("Final MP4 is missing a video or audio stream")
        (out/"acceptance-report.json").write_text(json.dumps({"release_ready":True,"checks":results,
            "input":str(media),"output":str(final),"output_bytes":final.stat().st_size},ensure_ascii=False,indent=2),encoding="utf-8")
        print(json.dumps({"release_ready":True,"checks":results,"output":str(final),
                          "output_bytes":final.stat().st_size},ensure_ascii=False,indent=2))
        return 0
    except Exception as exc:
        ck("end-to-end-pipeline",False,exc)
        print(json.dumps({"release_ready":False,"checks":results},ensure_ascii=False,indent=2))
        return 1
    finally:
        if ollama_proc and ollama_proc.poll() is None:
            ollama_proc.terminate()
            try: ollama_proc.wait(timeout=10)
            except subprocess.TimeoutExpired: ollama_proc.kill()

if __name__=="__main__":
    raise SystemExit(main())
