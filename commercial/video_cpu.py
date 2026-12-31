"""Multilingual video -> Mongolian MP4/SRT. Each model runs in its own process."""
import sys, os, json, subprocess, wave, hashlib, re, shutil, tempfile
from pathlib import Path
for stream in (sys.stdout,sys.stderr):
    if stream is not None: stream.reconfigure(encoding='utf-8',errors='replace')
mode=os.environ.get('RD_STYLE','auto')
multi=True
voice_order=[0,3,*range(4,78),1,2]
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

def import_srt(path):
    raw=path.read_text(encoding='utf-8-sig').strip()
    rows=[]
    for n,block in enumerate(re.split(r'\n[ \t]*\n+',raw),1):
        lines=block.splitlines()
        if lines and lines[0].strip().isdigit():lines.pop(0)
        def seconds(t):
            h,m,s,ms=map(int,re.split('[:,.]',t))
            if m>=60 or s>=60 or ms>=1000:raise ValueError(t)
            return h*3600+m*60+s+ms/1000
        try:
            a,b=map(seconds,lines[0].split('-->'))
            t=re.sub(r'<[^>]+>|\{\\[^}]*\}','', ' '.join(lines[1:])).strip()
            if not re.search(r'\w',t) or a<0 or b<=a or (rows and rows[-1][0]>=a):raise ValueError()
        except (IndexError,ValueError):
            raise ValueError(f'{path.name} — {n} дэх хадмалын хугацаа, бичвэрийг шалгана уу.')
        if rows:rows[-1][1]=min(rows[-1][1],a)
        rows.append([a,b,t])
    return rows

def phrase(t):
    key=re.sub(r'[^\w\s]', '', t.casefold())
    key=' '.join(key.split())
    key=re.sub(r'^(hi|hello|hey) (?=(?:im |i am |sorry |thank |how |please ))','',key)
    key=re.sub(r'^i (?:am|m) ', 'im ',key)
    key=re.sub(r'\b(?:so|very|really) (happy|glad|sorry)\b',r'\1',key)
    if re.fullmatch(r'(?:(?:im |i )?sorry (?:that )?(?:i kept|to keep|for keeping) you waiting|sorry for the wait)',key):
        return 'Хүлээлгэсэнд уучлаарай.'
    if re.fullmatch(r'(?:can you |could you |please )?open the door(?: please)? (?:i need|i want|id like) (?:a |one )?glass of water',key):
        return 'Хаалгаа нээгээч. Аяга ус хэрэгтэй байна.'
    return {
        'hello':'Сайн байна уу?', 'hi':'Сайн уу?', 'how are you':'Сонин сайхан юу байна?',
        'how are you today':'Өнөөдөр бие тань сайн уу?', 'hello how are you today':'Сайн байна уу? Сонин юу байна?',
        'im happy to see you':'Тантай уулзсандаа баяртай байна.',
        'im glad to see you':'Тантай уулзсандаа баяртай байна.',
        'nice to meet you':'Танилцсандаа баяртай байна.',
        'nice to see you':'Уулзсандаа баяртай байна.',
        'im sorry i kept you waiting':'Хүлээлгэсэнд уучлаарай.',
        'sorry to keep you waiting':'Хүлээлгэсэнд уучлаарай.',
        'im sorry':'Уучлаарай.', 'thank you':'Баярлалаа.', 'thank you very much':'Маш их баярлалаа.',
        'youre welcome':'Зүгээр дээ.', 'never mind':'За, яах вэ.', 'are you okay':'Зүгээр үү?',
        'are you all right':'Зүгээр үү?', 'im fine':'Би зүгээр ээ.', 'its okay':'Зүгээр дээ.',
        'i dont know':'Мэдэхгүй ээ.', 'i dont understand':'Би ойлгохгүй байна.',
        'i have no idea':'Огт мэдэхгүй.', 'what do you mean':'Юу гэсэн үг вэ?',
        'what are you doing':'Юу хийж байгаа юм бэ?', 'whats going on':'Юу болоод байна аа?',
        'what happened':'Юу болсон бэ?', 'are you kidding me':'Тоглоод байгаа юм уу?',
        'youve got to be kidding me':'Арай тоглож байгаа юм биш биз дээ?',
        'i cant believe it':'Итгэж чадахгүй нь.', 'i miss you':'Чамайг санаж байна.',
        'i love you':'Би чамд хайртай.', 'dont worry':'Санаа бүү зов.',
        'leave me alone':'Намайг тайван орхи.', 'get out of here':'Эндээс яв!',
        'lets go':'Явцгаая!', 'watch out':'Болгоомжил!', 'hurry up':'Хурдлаарай!',
        'wait a minute':'Түр хүлээгээрэй.', 'please open the door':'Хаалгаа нээгээч.',
        'i need a glass of water':'Надад аяга ус хэрэгтэй байна.',
        'see you later':'Дараа уулзъя.', 'good night':'Сайхан амраарай.'
    }.get(key)

def dialogue(lines,translate):
    # Preserve cue boundaries. Only split a compound cue if every sentence is covered.
    result=[]
    pending=[]
    for i,t in enumerate(lines):
        parts=[phrase(x) for x in re.split(r'(?<=[.!?,;])\s+',t.strip())]
        value=phrase(t) or (' '.join(parts) if all(parts) else None)
        if not value:pending.append(i)
        result.append(value)
    if pending:
        for i,x in zip(pending,translate([lines[i] for i in pending]),strict=True):
            result[i]=x.strip()
    return result

def captions(rows):
    import textwrap
    cues=[]
    for a,b,t in rows:
        lines=textwrap.wrap(' '.join(t.split()),width=39,break_long_words=False,break_on_hyphens=False)
        groups=['\n'.join(lines[j:j+2]) for j in range(0,len(lines),2)]
        total=sum(map(len,groups))
        pos=a
        for j,g in enumerate(groups):
            stop=b if j==len(groups)-1 else pos+(b-a)*len(g)/total
            cues.append(f'{len(cues)+1}\n{stamp(pos)} --> {stamp(stop)}\n{g}\n\n')
            pos=stop
    return ''.join(cues)

languages={"en":"eng_Latn","ko":"kor_Hang","zh":"zho_Hans","ja":"jpn_Jpan","ru":"rus_Cyrl","fr":"fra_Latn","de":"deu_Latn","es":"spa_Latn","it":"ita_Latn","pt":"por_Latn","tr":"tur_Latn","hi":"hin_Deva","ar":"arb_Arab","th":"tha_Thai","vi":"vie_Latn","id":"ind_Latn","kk":"kaz_Cyrl","uk":"ukr_Cyrl","pl":"pol_Latn","nl":"nld_Latn"}
lang=os.environ.get('RD_LANG','auto')
side=next((src.with_suffix('.'+code+'.srt') for code in (['mn']+([lang] if lang!='auto' else list(languages))) if src.with_suffix('.'+code+'.srt').is_file()),None)
if side:lang=side.suffixes[-2][1:]
if stage=='start':
    print('1/5  CPU горимыг бэлдэж байна',flush=True)
    if not (root/'runtime3/ready3').exists() or not py.exists():
        run(sys.executable,'-I','-X','utf8','-m','venv',root/'runtime3')
        run(py,'-I','-X','utf8','-m','pip','install','--disable-pip-version-check','--quiet','--retries','5','torch==2.8.0','torchaudio==2.8.0','--index-url','https://download.pytorch.org/whl/cpu')
        run(py,'-I','-X','utf8','-m','pip','install','--disable-pip-version-check','--quiet','--retries','5','faster-whisper==1.2.1','transformers==4.57.6','huggingface_hub==0.36.0','tokenizers==0.22.1','numpy==2.2.6','imageio-ffmpeg==0.6.0','ctranslate2==4.9.5')
        run(py,'-I','-X','utf8','-c','import torch,transformers,faster_whisper,imageio_ffmpeg')
        (root/'runtime3/ready3').touch()
    if multi and not (root/'runtime3/expressive-v1').exists():
        run(py,'-I','-m','pip','install','--quiet','coqui-tts==0.29.0','transformers==4.57.6','soundfile','numpy==2.2.6','https://github.com/btseee/oron-tts/archive/494c3940518cf2246fec5833b45da1a78acd7f03.zip')
        (root/'runtime3/expressive-v1').touch()
    if multi and not (root/'runtime3/casting-v1').exists():
        run(py,'-I','-m','pip','install','--quiet','webrtcvad-wheels','setuptools<81')
        run(py,'-I','-m','pip','install','--quiet','--no-deps','Resemblyzer==0.1.4')
        run(py,'-I','-c','from resemblyzer import VoiceEncoder; VoiceEncoder(device="cpu")')
        (root/'runtime3/casting-v1').touch()
    if src==dest or dest.exists() or dest.with_suffix('.srt').exists():
        raise FileExistsError('Шинэ файлын нэр сонгоно уу.')
    key=hashlib.sha256(str(("pro5",lang,str(side),hashlib.sha256(side.read_bytes()).hexdigest() if side else "",mode,str(src.resolve()),src.stat().st_size,src.stat().st_mtime_ns)).encode()).hexdigest()[:24]
    work=root/'jobs'/key
    work.mkdir(parents=True,exist_ok=True)
    os.environ['RD_WORK']=str(work)
    for name,label in [('asr','2/5  Яриаг таньж байна'),('mt','3/5  Монгол хэл рүү орчуулж байна'),('cast','Дүрүүдийг ялгаж байна'),('voice','4/5  Монгол дуу үүсгэж байна'),('mux','5/5  MP4, SRT хадгалж байна')]:
        print(label,flush=True)
        run(py,'-I','-X','utf8',__file__,name,src,root,dest)
    print('Дууслаа',dest,flush=True)
    sys.exit(0)
if stage=='sample':
    import imageio_ffmpeg
    run(imageio_ffmpeg.get_ffmpeg_exe(),'-loglevel','error','-f','lavfi','-i','color=blue:s=320x180:d=14','-i',src,'-c:v','libx264','-c:a','aac',dest)
    sys.exit(0)
work=Path(os.environ['RD_WORK'])
transcript=work/'source.json'
translated=work/'mn.json'
if stage=='asr' and side:
    print('Бэлэн хадмал ашиглаж байна',side,flush=True)
    save(transcript,import_srt(side))
elif stage=='asr' and not transcript.exists():
    from faster_whisper import WhisperModel
    asr='base.en' if lang=='en' else 'small'
    model=WhisperModel(asr,device='cpu',compute_type='int8',cpu_threads=3,download_root=str(root/'asr'),local_files_only=(root/(asr+'.ok')).exists())
    import numpy as np, imageio_ffmpeg
    rows=[]
    with tempfile.TemporaryDirectory(dir=work) as folder:
        pcm=Path(folder)/'audio.raw'
        run(imageio_ffmpeg.get_ffmpeg_exe(),'-loglevel','error','-i',src,'-map','0:a:0','-ac','1','-ar','16000','-f','f32le',pcm)
        audio=np.memmap(pcm,dtype='<f4',mode='r')
        try:
            def windows():
                for offset in range(0,len(audio),16000*120):
                    end=min(len(audio),offset+16000*120)
                    prev=offset
                    if multi:
                        frames=audio[offset:offset+((end-offset)//320)*320].reshape(-1,320)
                        quiet=np.sqrt(np.mean(frames**2,axis=1))<.005
                        edges=np.diff(np.r_[0,quiet.astype(int),0])
                        for l,r in zip(np.flatnonzero(edges==1),np.flatnonzero(edges==-1)):
                            if r-l>=22 and l>0 and r<len(frames):
                                mid=offset+int(l+r)*160
                                if mid-prev>=16000:
                                    yield prev,mid
                                    prev=mid
                    yield prev,end
            for start,end in windows():
                block=np.array(audio[start:end])
                if len(block)<1600 or np.max(np.abs(block))<.005:continue
                segs,info=model.transcribe(block,language=None if lang=='auto' else lang,beam_size=3 if asr=="base.en" else 5,condition_on_previous_text=False,vad_filter=not multi,word_timestamps=multi)
                if lang=='auto' and info.language in languages and info.language_probability>.5:
                    lang=info.language
                for s in segs:
                    if lang=='auto' and info.language in languages:lang=info.language
                    if not s.text.strip() or s.end<=s.start:continue
                    if not multi or not s.words:
                        rows.append([start/16000+s.start,start/16000+s.end,s.text.strip()])
                        continue
                    groups=[]
                    for w in s.words:
                        if not groups or w.start-groups[-1][-1].end>=.55 or (groups[-1][-1].word.rstrip().endswith(('?', '!')) and w.start-groups[-1][0].start>=1.0):groups.append([])
                        groups[-1].append(w)
                    for group in groups:
                        t=''.join(w.word for w in group).strip()
                        if t and min(group[-1].end,(end-start)/16000)>group[0].start:rows.append([start/16000+group[0].start,min(end/16000,start/16000+group[-1].end),t])
        finally:
            del audio
    if not rows: raise ValueError('Яриа олдсонгүй.')
    if lang not in languages:raise ValueError('Эх хэлийг жагсаалтаас сонгоно уу.')
    save(work/'language.json',lang)
    save(transcript,rows)
    (root/(asr+'.ok')).touch()
elif stage=='mt' and side and side.name.endswith('.mn.srt'):
    save(translated,read(transcript))
elif stage=='mt' and not translated.exists():
    import runpy
    if not side:lang=read(work/'language.json')
    print('Эх хэл',lang,flush=True)
    mt=weights('Nextcloud-AI/madlad400-3b-mt-ct2-int8','aa32bbdeba7880eff2096ec044cb155a340a9400','base-mt',['model.bin','tokenizer.json','shared_vocabulary.json','config.json','tokenizer_config.json','LICENSE*','README.md'],{'model.bin':'77b9fd9ab97c1259d07089b5f854393dad81bc5fb5647d3f9a5d101c94f40daa','tokenizer.json':'a2799ccc696b752ba00c34f58726bfe253a04921ceb6cfc620400f560474790b'})
    rows=read(transcript)
    fn=runpy.run_path(str(APP/'madlad_worker.py'))['translate_lines']
    def translate(lines):return fn(mt,lang,'mn',lines,cinema=lang=='en')
    lines=[r[2] for r in rows]
    texts=dialogue(lines,translate) if lang=='en' else translate(lines)
    if not all(re.search('[А-Яа-яӨөҮүЁё]',x) for x in texts): raise ValueError('Орчуулгын мөрийг шалгана уу.')
    save(translated,[[r[0],r[1],x] for r,x in zip(rows,texts,strict=True)])
elif stage=='cast' and multi:
    import numpy as np, imageio_ffmpeg,torch
    from resemblyzer import VoiceEncoder
    torch.set_num_threads(3)
    encoder=VoiceEncoder(device='cpu')
    centers=[]
    items=[]
    rows=read(translated)
    originals=read(transcript)
    with tempfile.TemporaryDirectory(dir=work) as d:
        path=Path(d)/'mono.raw'
        run(imageio_ffmpeg.get_ffmpeg_exe(),'-v','error','-i',src,'-map','0:a:0','-ac','1','-ar','16000','-f','f32le',path)
        pcm=np.memmap(path,dtype='<f4',mode='r')
        try:
            for i,(a,b,text) in enumerate(rows):
                x=np.array(pcm[int(a*16000):int(min(a+10,b)*16000)])
                if not len(x) or np.max(np.abs(x))<.001:raise ValueError(f'No reference {i+1}')
                rms=float(np.sqrt(np.mean(x*x)))
                clip=x*min(12,.09/max(rms,.001))
                if len(clip)<24000:clip=np.tile(clip,24000//len(clip)+1)
                vec=encoder.embed_utterance(clip)
                scores=[float(vec@v) for v in centers]
                score=max(scores,default=0.)
                if score<.69:
                    k=len(centers)
                    centers.append(vec)
                else:
                    k=int(np.argmax(scores))
                    new=centers[k]*.85+vec*.15
                    centers[k]=new/np.linalg.norm(new)
                raw=originals[i][2]
                items.append(dict(line=i+1,role=str(k+1),voice=str(voice_order[k%78]),match=round(score,3),start=round(a,2),source=raw,text=text,emotion='auto',strength=2,rms=rms))
        finally:del pcm
    table=work/'cast.json'
    if not table.exists():save(table,items)
    if os.environ.get('RD_REVIEW')=='1':
        run('powershell.exe','-NoProfile','-ExecutionPolicy','Bypass','-File',APP/'Cast.ps1',table)
    items=read(table)
    if len(items)!=len(rows):raise ValueError('Invalid character table')
    byrole={}
    for i,it in enumerate(items):
        if not it['text'].strip() or not it['role'].strip():raise ValueError(f'Empty role or text: {i+1}')
        byrole.setdefault(it['role'],[]).append(i)
    for ids in byrole.values():
        anchor=max(ids,key=lambda i:min(6,rows[i][1]-rows[i][0])*min(1,items[i]['rms']/.025))
        median=float(np.median([items[i]['rms'] for i in ids]))
        for i in ids:
            it=items[i]
            it['anchor']=anchor
            it['energy']=float(np.clip(it['rms']/max(median,.001),.6,1.5))
    save(work/'directed.json',items)
    print('Дүрийн тоо',len(byrole),flush=True)
elif stage=='voice' and multi:
    import runpy,numpy as np,imageio_ffmpeg,soundfile as sf
    from TTS.utils.synthesizer import Synthesizer
    from oron_tts.text import MongolianNormalizer
    norm=MongolianNormalizer()
    folder=weights('Bokhbat/mongolian-vits-tts','61ec0fb022be472719954a2ee29949da33c32cfd','vits',['best_model.pth','config.json','speakers.pth','README.md'],{'best_model.pth':'3b58dc4f2481a9338a0679e9bb15c22d5c5ad785deb270796cc4abe7f58f47b4','speakers.pth':'e5018657a857508e7523efa36dcfc08936dd0d19b282ae303868752b83143d06'})
    cfg=read(folder/'config.json')
    speakers=str(folder/'speakers.pth')
    cfg['model_args']['speakers_file']=speakers
    cfg['speakers_file']=speakers
    save(work/'config.json',cfg)
    synth=Synthesizer(tts_checkpoint=str(folder/'best_model.pth'),tts_config_path=str(work/'config.json'),tts_speakers_file=speakers,use_cuda=False)
    names=synth.tts_model.speaker_manager.speaker_names
    if len(names)<78:raise RuntimeError('Missing speakers')
    originals=read(transcript)
    rows=read(translated)
    items=read(work/"directed.json")
    import torch
    torch.set_num_threads(3)
    class SilentVoice(ValueError): pass
    def speak(text,voice,i):
        sr=int(synth.output_sample_rate)
        chunks=[]
        for phrase in re.split(r'(?<=[.!?…])\s+',text.strip()):
            if not re.search(r'\w',phrase):continue
            normalized=norm.normalize(phrase,strict=True)
            for trial in range(4):
                torch.manual_seed(420+trial)
                np.random.seed(420+trial)
                line=normalized if trial<2 else normalized.rstrip('.?!…')+'.'
                clip=np.asarray(synth.tts(line,speaker_name=names[voice],split_sentences=False),dtype=np.float32).reshape(-1)
                if len(clip)>sr*.08 and np.isfinite(clip).all() and np.count_nonzero(np.abs(clip)>.001)>sr*.018:
                    audible=np.flatnonzero(np.abs(clip)>.001)
                    chunks.append(clip[max(0,audible[0]-sr//20):audible[-1]+sr//9+1])
                    break
                print('Дууг дахин үүсгэж байна',voice,trial+1,flush=True)
            else:
                raise SilentVoice(f'{voice} дугаартай хоолой дуугарсангүй. Өөр хоолой сонгоно уу.')
        if not chunks:raise ValueError(f'{i+1} дэх мөрөнд яриа алга.')
        return np.concatenate(chunks),sr
    report=[None]*len(rows)
    def render(i,voice):
        a,b,_=rows[i]
        it=items[i]
        text=it['text']
        raw=originals[i][2]
        style=it['emotion'] if it['emotion']!='auto' else mode
        if style=='auto':
            style='natural'
            for label,pattern in [('fear',r'afraid|scared|айж|айлаа'),('anger',r'angry|shut up|уурлаж|зайл'),('surprise',r'unbelievable|wow\b|гайхалтай|үнэхээр үү'),('tender',r'love you|хайртай'),('tense',r'watch out|careful|болгоомжил|чимээгүй'),('joy',r'баяртай байна|сайхан|happy|wonderful'),('sad',r'уучла|гуниг|sorry|sad'),('question',r'\?'),('firm',r'!')]:
                if re.search(pattern,raw+' '+text,re.I):style=label;break
        preset={'question':(1.025,1,.98),'joy':(1.04,1.045,1.06),'sad':(.964,.91,.86),'firm':(.986,1.045,1.1),'calm':(.99,.96,.93),'natural':(1,1,1),'anger':(.978,1.065,1.14),'fear':(1.048,1.075,.94),'surprise':(1.055,1.02,1.09),'tender':(1.01,.93,.83),'tense':(.98,.955,.89)}
        strength={1:.55,2:1,3:1.35}[it['strength']]
        pitch,pace,gain=[1+(v-1)*strength for v in preset[style]]
        gain*=it['energy']**.32
        pace*=float(np.clip((len(raw.split())/max(.5,b-a)/2.7)**.13,.94,1.07))
        part=work/f'{i}.wav'
        digest=str(voice)
        cue=dict(line=i+1,role=it['role'],speaker=voice,style=style,strength=it['strength'],source_hash=digest)
        report[i]=cue
        sig=hashlib.sha256(json.dumps([cue,text,pace,gain]).encode()).hexdigest()
        tag=work/f'{i}.sig'
        if part.exists() and tag.exists() and tag.read_text()==sig:return
        audio,sr=speak(text,voice,i)
        if not audio.size or not np.isfinite(audio).all() or np.max(np.abs(audio))<.001:raise ValueError('Empty speech')
        audio=audio.reshape(-1)
        active=np.flatnonzero(np.abs(audio)>np.max(np.abs(audio))*.006)
        if len(active):audio=audio[max(0,active[0]-int(sr*.055)):active[-1]+int(sr*.095)+1]
        def contour(y):
            n=max(1,len(y)//2400)
            return np.sqrt(np.mean(y[:n*2400].reshape(n,-1)**2,axis=1)+1e-7) if len(y)>=2400 else np.ones(1)
        x=np.frombuffer(subprocess.check_output([imageio_ffmpeg.get_ffmpeg_exe(),'-v','error','-ss',str(a),'-i',str(src),'-t',str(min(15,b-a)),'-ac','1','-ar','24000','-f','f32le','-']),dtype='<f4')
        env=contour(x)
        env=np.clip((env/(np.mean(env)+1e-6))**.22,.80,1.18)
        audio=audio*np.interp(np.linspace(0,1,len(audio)),np.linspace(0,1,len(env)),env)
        audio*=min(.94/np.max(np.abs(audio)),gain*.115/(np.sqrt(np.mean(audio**2))+1e-6))
        fade=min(192,len(audio)//2)
        if fade:
            audio[:fade]*=np.linspace(0,1,fade)
            audio[-fade:]*=np.linspace(1,0,fade)
        sf.write(work/'line.wav',audio,sr)
        run(imageio_ffmpeg.get_ffmpeg_exe(),'-y','-loglevel','error','-i',work/'line.wav','-af',f'asetrate={round(sr*pitch)},aresample=24000,atempo={pace/pitch}',work/'tmp.wav')
        (work/'tmp.wav').replace(part)
        tag.write_text(sig)
        print(i+1,it['role'],style,flush=True)
    groups={}
    for index,item in enumerate(items):
        groups.setdefault(int(item['voice']),[]).append(index)
    reserved=set(groups)
    for selected,ids in groups.items():
        candidates=[selected]+[n for n in voice_order if n not in reserved][:10]
        for voice in candidates:
            try:
                for index in ids:render(index,voice)
            except SilentVoice as error:
                print(str(error),flush=True)
                reserved.add(voice)
                if voice==candidates[-1]:raise
                continue
            if voice!=selected:
                for index in ids:items[index]['voice']=str(voice)
                print(f'Хоолой {selected} дуугарсангүй. Бүх мөрийг {voice} дугаартай хоолойгоор дахин үүсгэлээ.',flush=True)
            reserved.add(voice)
            break
    save(work/'performance.json',report)
    table=read(work/'cast.json')
    for row,rendered in zip(table,items,strict=True):row['voice']=rendered['voice']
    save(work/'cast.json',table)
elif stage=='mux':
    import imageio_ffmpeg
    ff=imageio_ffmpeg.get_ffmpeg_exe()
    rows=read(translated)
    if multi:
        for row,it in zip(rows,read(work/'directed.json'),strict=True):row[2]=it['text']
    rate=24000
    with wave.open(str(work/'timeline.wav'),'wb') as f:
        f.setparams((1,2,rate,0,'NONE',''))
        for i,(a,b,text) in enumerate(rows):
            start=max(f.tell(),round(a*rate))
            stop=round(min(b+1.25,rows[i+1][0]-.04 if rows[i+1][0]>b+.04 else rows[i+1][0]) * rate) if i+1<len(rows) else round(b*rate)
            if stop<=start:raise ValueError('Overlapping timestamps')
            while f.tell()<start:f.writeframesraw(bytes(2*min(rate,start-f.tell())))
            with wave.open(str(work/f'{i}.wav'),'rb') as clip: dur=clip.getnframes()/clip.getframerate()
            stop=min(stop,max(round(b*rate),start+round(dur*rate/.99)))
            speed=max(1,dur*rate/(stop-start))
            if speed>1.35: print(f'{i+1} дэх мөрийг товчилбол илүү тод сонсогдоно ({speed:.2f}x)',flush=True)
            filters=[]
            while speed>2:filters.append('atempo=2');speed/=2
            filters.append(f'atempo={speed}')
            pcm=subprocess.check_output([ff,'-loglevel','error','-i',str(work/f'{i}.wav'),'-af',','.join(filters),'-ar',str(rate),'-ac','1','-f','s16le','-'])
            if not pcm:raise ValueError('Empty fitted audio')
            f.writeframesraw(pcm[:2*(stop-start)])
            rows[i][1]=max(b,f.tell()/rate)
    srt=captions(rows)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        video=Path(tmp)/'dub.mp4'
        graph='[1:a]apad[dub]'
        if os.environ.get('RD_BED')=='1':
            graph='[1:a]aresample=48000,apad,asplit=2[sc][voice];[0:a]aresample=48000,volume=0.5[bed];[bed][sc]sidechaincompress=threshold=0.012:ratio=12:attack=8:release=280[low];[low][voice]amix=inputs=2:duration=longest:normalize=0,alimiter=limit=0.94:level=false[dub]'
        run(ff,'-loglevel','error','-i',src,'-i',work/'timeline.wav','-filter_complex',graph,'-map','0:v:0','-map','[dub]','-c:v','libx264','-threads','3','-preset','veryfast','-crf','19','-pix_fmt','yuv420p','-c:a','aac','-shortest','-movflags','+faststart',video)
        run(ff,'-v','error','-xerror','-i',video,'-map','0:v','-map','0:a','-t','8','-f','null','-')
        sub=Path(tmp)/'dub.srt'
        sub.write_text(srt,encoding='utf-8-sig')
        sub.rename(dest.with_suffix('.srt'))
        video.rename(dest)
