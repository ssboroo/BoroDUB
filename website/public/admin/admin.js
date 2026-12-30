(() => {
const el=id=>document.getElementById(id);
const login=el("login-panel"), issue=el("issue-panel"), status=el("status");
let busy=false;
function announce(s,error=false){status.textContent=s;status.dataset.error=String(error)}
function show(ready){login.hidden=ready;issue.hidden=!ready;}
async function call(body){return fetch("/api/license-admin",{method:"POST",credentials:"same-origin",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});}
async function err(r){try{return (await r.json()).message||"Хүсэлт амжилтгүй."}catch{return "Сервер түр ашиглах боломжгүй."}}
async function statusCheck(){try{const r=await call({action:"status"});show(r.ok);if(r.status===503)announce("Лицензийн серверийн тохиргоо хүлээгдэж байна.",true);}catch{show(false)}}
el("login-form").addEventListener("submit",async e=>{
 e.preventDefault();if(busy)return;busy=true;const b=e.currentTarget.querySelector("button");b.disabled=true;announce("Шалгаж байна…");
 try {const r=await call({action:"login",username:el("username").value,password:el("password").value,accessCode:el("access-code").value});
 if(!r.ok)throw new Error(await err(r));el("password").value="";el("access-code").value="";show(true);announce("Нэвтэрлээ. 10 минутын хугацаанд лиценз үүсгэнэ.");el("device").focus();
 }catch(e){announce(e.message,true)}finally{busy=false;b.disabled=false}
});
el("issue-form").addEventListener("submit",async e=>{
 e.preventDefault();if(busy)return;busy=true;const b=e.currentTarget.querySelector("button");b.disabled=true;announce("Лиценз үүсгэж байна…");
 try {const r=await call({action:"issue",device:el("device").value.trim()});if(!r.ok){if(r.status===401)show(false);throw new Error(await err(r))}
 const blob=await r.blob();if(blob.size!==64)throw new Error("Лицензийн файл буруу.");
 const u=URL.createObjectURL(blob),a=document.createElement("a");a.href=u;a.download="RainyDUB.lic";document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(u),3000);announce("Лиценз үүссэн. Татсан RainyDUB.lic файлыг тухайн хэрэглэгчид хүргэнэ үү.");
 }catch(e){announce(e.message,true)}finally{busy=false;b.disabled=false}
});
el("logout").addEventListener("click",async()=>{if(busy)return;try{const r=await call({action:"logout"});if(!r.ok)throw Error(await err(r));show(false);announce("Гарлаа.")}catch(e){announce(e.message,true)}});
statusCheck();
})();