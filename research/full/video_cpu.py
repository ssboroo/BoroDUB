"""English video -> Mongolian MP4/SRT. Each model runs in its own process."""
import sys, os, json, subprocess, wave, hashlib, re, shutil, tempfile
from pathlib import Path
for stream in (sys.stdout,sys.stderr):
    if stream is not None: stream.reconfigure(encoding='utf-8',errors='replace')
APP=Path(__file__).resolve().parent
stage,source,base,out=sys.argv[1:]
src,root,dest=map(Path,(source,base,out))
os.environ.update(PYTHONUTF8="1",OMP_NUM_THREADS="3",MKL_NUM_THREADS="3",HF_HUB_DISABLE_XET="1",HF_HUB_DISABLE_SYMLINKS_WARNING="1",HF_HUB_DOWNLOAD_TIMEOUT="180")
root.mkdir(parents=True,exist_ok=True)
py=root/'runtime3/Scripts/python.exe'
def run(*args):
    subprocess.run(list(map(str,args)),check=True)
def save(path,data):
    tmp=path.with_suffix('.part')
    tmp.write_text(json.dumps(data,ensure_ascii=False),encoding='utf-8')
    tmp.replace(path)
def read(path):
    return json.loads(path.read_text(encoding='utf-8'))
def stamp(sec):
    m,ms=divmod(round(sec*1000),1000)
    h,m=divmod(m,3600)
    m,s=divmod(m,60)
    return f'{h:02}:{m:02}:{s:02},{ms:03}'
def weights(repo,rev,folder,patterns,digests):
    from huggingface_hub import snapshot_download
    path=root/folder
    if not (path/'verified').exists() or any(not (path/f).exists() for f in digests):
        snapshot_download(repo,revision=rev,local_dir=path,allow_patterns=patterns,max_workers=2)
        for f,digest in digests.items():
            with (path/f).open('rb') as fp:
                if hashlib.file_digest(fp,'sha256').hexdigest()!=digest:
                    raise ValueError('Checksum failed: '+f)
        (path/'verified').write_text(rev)
    return path
if stage=='start':
    print('1/5  CPU горимыг бэлдэж байна',flush=True)
    if not (root/'runtime3/ready3').exists() or not py.exists():
        run(sys.executable,'-I','-X','utf8','-m','venv',root/'runtime3')
        run(py,'-I','-X','utf8','-m','pip','install','--disable-pip-version-check','--quiet','--retries','5','torch==2.8.0','--index-url','https://download.pytorch.org/whl/cpu')
        run(py,'-I','-X','utf8','-m','pip','install','--disable-pip-version-check','--quiet','--retries','5','faster-whisper==1.2.1','transformers==4.57.6','huggingface_hub==0.36.0','tokenizers==0.22.1','numpy==2.2.6','imageio-ffmpeg==0.6.0','ctranslate2==4.9.5')
        run(py,'-I','-X','utf8','-c','import torch,transformers,faster_whisper,imageio_ffmpeg')
        (root/'runtime3/ready3').touch()
    if src==dest or dest.exists() or dest.with_suffix('.srt').exists():
        raise FileExistsError('Шинэ файлын нэр сонгоно уу.')
    key=hashlib.sha256(str((str(src.resolve()),src.stat().st_size,src.stat().st_mtime_ns)).encode()).hexdigest()[:24]
    work=root/'jobs'/key
    work.mkdir(parents=True,exist_ok=True)
    os.environ['RD_WORK']=str(work)
    for name,label in [('asr','2/5  Англи яриаг таньж байна'),('mt','3/5  Монгол хэл рүү орчуулж байна'),('voice','4/5  Монгол дуу үүсгэж байна'),('mux','5/5  MP4, SRT хадгалж байна')]:
        print(label,flush=True)
        run(py,'-I','-X','utf8',__file__,name,src,root,dest)
    print('Дууслаа',dest,flush=True)
    sys.exit(0)
if stage=='sample':
    import imageio_ffmpeg
    run(imageio_ffmpeg.get_ffmpeg_exe(),'-loglevel','error','-f','lavfi','-i','color=blue:s=320x180:d=8','-i',src,'-c:v','libx264','-c:a','aac',dest)
    sys.exit(0)
work=Path(os.environ['RD_WORK'])
transcript=work/'source.json'
translated=work/'mn.json'
if stage=='asr' and not transcript.exists():
    from faster_whisper import WhisperModel
    model=WhisperModel('tiny.en',device='cpu',compute_type='int8',cpu_threads=3,download_root=str(root/'asr'),local_files_only=(root/'asr.ok').exists())
    import numpy as np, imageio_ffmpeg
    rows=[]
    with tempfile.TemporaryDirectory(dir=work) as folder:
        pcm=Path(folder)/'audio.raw'
        run(imageio_ffmpeg.get_ffmpeg_exe(),'-loglevel','error','-i',src,'-map','0:a:0','-ac','1','-ar','16000','-f','f32le',pcm)
        audio=np.memmap(pcm,dtype='<f4',mode='r')
        try:
            for start in range(0,len(audio),16000*120):
                block=np.array(audio[start:start+16000*120])
                segs,_=model.transcribe(block,language='en',beam_size=3,condition_on_previous_text=False,vad_filter=True)
                rows.extend([start/16000+s.start,start/16000+s.end,s.text.strip()] for s in segs if s.text.strip() and s.end>s.start)
        finally:
            del audio
    if not rows: raise ValueError('Англи яриа олдсонгүй.')
    save(transcript,rows)
    (root/'asr.ok').touch()
elif stage=='mt' and not translated.exists():
    import runpy
    mt=weights('Nextcloud-AI/madlad400-3b-mt-ct2-int8','aa32bbdeba7880eff2096ec044cb155a340a9400','base-mt',['model.bin','tokenizer.json','shared_vocabulary.json','config.json','tokenizer_config.json','LICENSE*','README.md'],{'model.bin':'77b9fd9ab97c1259d07089b5f854393dad81bc5fb5647d3f9a5d101c94f40daa','tokenizer.json':'a2799ccc696b752ba00c34f58726bfe253a04921ceb6cfc620400f560474790b'})
    rows=read(transcript)
    fn=runpy.run_path(str(APP/'tools/madlad/madlad_worker.py'))['translate_lines']
    texts=fn(mt,'en','mn',[r[2] for r in rows])
    if not all(re.search('[А-Яа-яӨөҮүЁё]',x) for x in texts): raise ValueError('Орчуулгын мөрийг шалгана уу.')
    save(translated,[[r[0],r[1],x] for r,x in zip(rows,texts,strict=True)])
elif stage=='voice':
    import torch,numpy as np
    from transformers import VitsModel,AutoTokenizer
    folder=weights('facebook/mms-tts-mon','4079cfbea1b6c96b53316bfd20aa93f8a50dfc9d','mms-r3',['*.json','model.safetensors','README.md','LICENSE*'],{'model.safetensors':'e93d285d4a143e0bfa95115f934b6aa35afb51bb3f986c76a8951ac26ed167f1'})
    tok=AutoTokenizer.from_pretrained(str(folder),local_files_only=True)
    model=VitsModel.from_pretrained(str(folder),local_files_only=True,use_safetensors=True).eval()
    torch.set_num_threads(3)
    torch.manual_seed(1)
    rows=read(translated)
    for i,(a,b,text) in enumerate(rows):
        part=work/f'{i}.wav'
        if part.exists():continue
        with torch.inference_mode():
            audio=model(**tok(text.lower(),return_tensors='pt')).waveform.numpy().reshape(-1)
        if not audio.size or not np.isfinite(audio).all() or np.abs(audio).max()<.001:raise ValueError('Silent output')
        with wave.open(str(work/'tmp.wav'),'wb') as f:
            f.setparams((1,2,model.config.sampling_rate,0,'NONE',''))
            f.writeframes((np.clip(audio,-1,1)*32767).astype('<i2').tobytes())
        (work/'tmp.wav').replace(part)
        print(i+1,'/',len(rows),flush=True)
elif stage=='mux':
    import imageio_ffmpeg
    ff=imageio_ffmpeg.get_ffmpeg_exe()
    rows=read(translated)
    rate=24000
    with wave.open(str(work/'timeline.wav'),'wb') as f:
        f.setparams((1,2,rate,0,'NONE',''))
        for i,(a,b,text) in enumerate(rows):
            start=max(f.tell(),round(a*rate))
            stop=round(min(b,rows[i+1][0]) * rate) if i+1<len(rows) else round(b*rate)
            if stop<=start:raise ValueError('Overlapping timestamps')
            while f.tell()<start:f.writeframesraw(bytes(2*min(rate,start-f.tell())))
            with wave.open(str(work/f'{i}.wav'),'rb') as clip: dur=clip.getnframes()/clip.getframerate()
            speed=max(1,dur*rate/(stop-start))
            filters=[]
            while speed>2:filters.append('atempo=2');speed/=2
            filters.append(f'atempo={speed}')
            pcm=subprocess.check_output([ff,'-loglevel','error','-i',str(work/f'{i}.wav'),'-af',','.join(filters),'-ar',str(rate),'-ac','1','-f','s16le','-'])
            if not pcm:raise ValueError('Empty fitted audio')
            f.writeframesraw(pcm[:2*(stop-start)])
    srt=''.join(f'{i+1}\n{stamp(a)} --> {stamp(b)}\n{t}\n\n' for i,(a,b,t) in enumerate(rows))
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        video=Path(tmp)/'dub.mp4'
        run(ff,'-loglevel','error','-i',src,'-i',work/'timeline.wav','-filter_complex','[1:a]apad[dub]','-map','0:v:0','-map','[dub]','-c:v','libx264','-threads','3','-preset','veryfast','-crf','19','-pix_fmt','yuv420p','-c:a','aac','-shortest','-movflags','+faststart',video)
        run(ff,'-v','error','-xerror','-i',video,'-map','0:v','-map','0:a','-t','8','-f','null','-')
        sub=Path(tmp)/'dub.srt'
        sub.write_text(srt,encoding='utf-8-sig')
        sub.rename(dest.with_suffix('.srt'))
        video.rename(dest)
