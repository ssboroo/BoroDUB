"""Run the same Mongolian dialogue cases against an actual local llama.cpp server."""
import argparse, ast, json, pathlib, re, subprocess, time, urllib.request

def cases():
    tree=ast.parse(pathlib.Path(__file__).with_name("benchmark_mongolian_mt.py").read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node,ast.Assign) and any(isinstance(t,ast.Name) and t.id=="CASES" for t in node.targets):
            return ast.literal_eval(node.value)
    raise RuntimeError("CASES missing")

def request(url, data=None, timeout=5):
    req=urllib.request.Request(url,data=json.dumps(data,ensure_ascii=False).encode("utf-8") if data else None,headers={"Content-Type":"application/json"})
    with urllib.request.urlopen(req,timeout=timeout) as r: return json.load(r)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--server",required=True);p.add_argument("--model",required=True);p.add_argument("--out",type=pathlib.Path,required=True)
    a=p.parse_args()
    url="http://127.0.0.1:19091"
    with open("llama3-server.log","w",encoding="utf-8") as log:
        proc=subprocess.Popen([a.server,"-m",a.model,"-ngl","0","-c","2048","-b","128","-ub","64","--parallel","1","--jinja","--host","127.0.0.1","--port","19091"],stdout=log,stderr=subprocess.STDOUT)
        try:
            deadline=time.monotonic()+600
            while time.monotonic()<deadline:
                if proc.poll() is not None: raise RuntimeError("llama-server terminated")
                try:
                    if request(url+"/health").get("status")=="ok": break
                except (OSError,ValueError): pass
                time.sleep(2)
            else: raise RuntimeError("llama-server readiness timeout")
            rows=[]
            for text,reference,patterns in cases():
                start=time.monotonic()
                data=request(url+"/v1/chat/completions",{"messages":[{"role":"system","content":"Translate English dialogue into natural Khalkha Mongolian in Cyrillic. Preserve meaning, numbers, names, negation and speaker intent. Return only the Mongolian translation without explanation."},{"role":"user","content":text}],"temperature":0,"max_tokens":120,"seed":0},timeout=300)
                result=data["choices"][0]["message"]["content"].strip()
                good=bool(result) and all(re.search(p,result,re.I) for p in patterns)
                rows.append({"source":text,"reference":reference,"output":result,"keyword_sanity":good,"seconds":time.monotonic()-start})
                print(("PASS" if good else "REVIEW"),text,"=>",result,flush=True)
            report={"model":"Meta-Llama-3-8B-Instruct-Q4_K_M","backend":"CPU","keyword_pass":sum(r["keyword_sanity"] for r in rows),"total":len(rows),"rows":rows}
            a.out.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
            print("Summary:",report["keyword_pass"],"/",report["total"],"keyword checks only, human review required")
        finally:
            proc.terminate()
            try:proc.wait(timeout=15)
            except subprocess.TimeoutExpired:proc.kill();proc.wait()
if __name__=="__main__":main()
