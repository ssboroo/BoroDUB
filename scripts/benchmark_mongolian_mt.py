"""Compare pinned translation-only models on original English dialogue. No claim of production quality."""
import argparse, hashlib, json, re, time, urllib.request, zipfile, tempfile, pathlib
import ctranslate2, sentencepiece
from tokenizers import Tokenizer
from madlad_worker import translate_lines

CASES = [
 ("Hello, how are you today?", "Сайн байна уу, өнөөдөр та яаж байна?", [r"сайн|мэнд",r"өнөөдөр|өдөр"]),
 ("Please open the door.", "Хаалгаа онгойлгоорой.", [r"хаалга",r"нээ|онгойл"]),
 ("I need a glass of water.", "Надад нэг аяга ус хэрэгтэй.", [r"ус",r"аяга|хундага|стакан"]),
 ("Do not tell anyone about this.", "Энэ талаар хэнд ч битгий хэлээрэй.", [r"битгий|бүү|хэлж болохгүй|хэлэхгүй"]),
 ("I did not say that he stole the money.", "Түүнийг мөнгө хулгайлсан гэж би хэлээгүй.", [r"хулгай",r"мөнгө",r"хэлээгүй|хэлсэнгүй"]),
 ("We will meet at the station at seven tomorrow.", "Бид маргааш долоон цагт буудал дээр уулзана.", [r"маргааш",r"долоо|7",r"уулз"]),
 ("She has two children, not three.", "Тэр гурав биш хоёр хүүхэдтэй.", [r"хоёр|2",r"гурав|гурван|3",r"хүүхэд"]),
 ("I thought you had already left.", "Би чамайг аль хэдийн явсан гэж бодсон.", [r"бодсон",r"яв"]),
 ("If it rains, we will stay at home.", "Бороо орвол бид гэртээ үлдэнэ.", [r"бороо",r"гэр"]),
 ("I am sorry I kept you waiting.", "Чамайг хүлээлгэсэнд уучлаарай.", [r"хүлээ",r"уучла|харамс"]),
 ("He gave me his word, but he broke his promise.", "Тэр надад амласан ч амлалтаа зөрчсөн.", [r"амла",r"зөрч|биелүүлээгүй"]),
 ("You should have told me the truth.", "Чи надад үнэнийг хэлэх ёстой байсан.", [r"үнэн",r"хэл"]),
]
def fetch(url, path, sha=None):
    with urllib.request.urlopen(url, timeout=120) as src,path.open("wb") as dst:
        import shutil; shutil.copyfileobj(src,dst)
    if sha:
        with path.open("rb") as f:
            actual=hashlib.file_digest(f,"sha256").hexdigest()
        if actual!=sha: raise RuntimeError(f"hash mismatch: {path.name}")
def main():
    p=argparse.ArgumentParser();p.add_argument("model",choices=["argos","madlad","madlad-base"]);p.add_argument("--out",required=True);args=p.parse_args()
    with tempfile.TemporaryDirectory() as td:
        root=pathlib.Path(td); started=time.monotonic()
        if args.model=="argos":
            archive=root/"en-mn.argosmodel"
            fetch("https://huggingface.co/Tsengel-mn/argos-mongolian/resolve/2e486eae3d28c034e809ba4a3a3a327a92a9d98e/en-mn-fp16.argosmodel",archive,"cca076db2f9b18a9500bb62ad3d239c513230c6bd95f5442200f0bbea10b65e2")
            with zipfile.ZipFile(archive) as z: z.extractall(root)
            folder=root/"translate-en_mn-1_0"; model=folder/"model"
            sp=sentencepiece.SentencePieceProcessor(model_file=str(folder/"sentencepiece.model"))
            encode=lambda text: sp.encode(text,out_type=str)
            decode=lambda tokens: sp.decode(tokens)
            compute="float32"
        else:
            prefix="https://huggingface.co/Tsengel-mn/madlad400-3b-mongolian-ct2-int8/resolve/e6e058a4f055788c03154bd1d9af79e0de3fae62/" if args.model=="madlad" else "https://huggingface.co/Nextcloud-AI/madlad400-3b-mt-ct2-int8/resolve/aa32bbdeba7880eff2096ec044cb155a340a9400/"
            hashes={"model.bin":"de0d8323dd193054e14e2126fd937411a32508e5a23b29e064d3b8cd0e5f0726","tokenizer.json":"6dfcabdc5984bd1d2eca11f40607e52d95fb629e2cf182a365ac787ffadfa35e"}
            if args.model=="madlad-base": hashes={"model.bin":"77b9fd9ab97c1259d07089b5f854393dad81bc5fb5647d3f9a5d101c94f40daa","tokenizer.json":"a2799ccc696b752ba00c34f58726bfe253a04921ceb6cfc620400f560474790b"}
            for name in ["model.bin","config.json","shared_vocabulary.json","tokenizer.json","tokenizer_config.json"]: fetch(prefix+name,root/name,hashes.get(name))
            model=root
            compute="int8"
        download_s=time.monotonic()-started
        load_start=time.monotonic()
        if args.model.startswith("madlad"):
            load_s=None  # shipping worker measures load and inference together
            start=time.monotonic()
            outputs=translate_lines(model,"en","mn",[text for text,_,_ in CASES])
        else:
            tr=ctranslate2.Translator(str(model),device="cpu",compute_type=compute,intra_threads=4)
            load_s=time.monotonic()-load_start
            start=time.monotonic()
            outputs=[decode(x.hypotheses[0]) for x in tr.translate_batch([encode(text) for text,_,_ in CASES],beam_size=4,max_decoding_length=128)]
        rows=[]
        for (text,reference,checks),out in zip(CASES,outputs):
            output=out; ok=all(re.search(p,output,re.I) for p in checks)
            rows.append(dict(source=text,reference=reference,output=output,keyword_sanity=ok))
            print(f"{'PASS' if ok else 'REVIEW'} {text} => {output}",flush=True)
        data=dict(model=args.model,download_seconds=download_s,load_seconds=load_s,inference_seconds=time.monotonic()-start,keyword_pass=sum(x["keyword_sanity"] for x in rows),total=len(rows),rows=rows)
        pathlib.Path(args.out).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf-8")
        print("Summary:",data["keyword_pass"],"/",len(rows),"keyword checks only, human review required")
if __name__=="__main__": main()
