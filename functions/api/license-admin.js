
const enc = new TextEncoder();
const PUBLIC = "1cecd4656574dfe7a1a62f233aac78f4aedf893e00d6bf40e72ab06b5a821d93";
const HOST = "https://dub.rainy.studio";
const COOKIE = "__Host-rainydub-admin";
const TTL = 600;
const headers = {"Cache-Control":"no-store","X-Content-Type-Options":"nosniff","Referrer-Policy":"no-referrer"};
const bytes = v => Uint8Array.from(atob(v), c=>c.charCodeAt(0));
const hex = v => [...new Uint8Array(v)].map(n=>n.toString(16).padStart(2,"0")).join("");
const fromHex = s => Uint8Array.from(s.match(/../g),x=>parseInt(x,16));
const safeEqual = (a,b) => {
  if (typeof a !== "string" || typeof b !== "string" || a.length!==b.length) return false;
  let diff=0;
  for(let i=0;i<a.length;i++) diff|=a.charCodeAt(i)^b.charCodeAt(i);
  return diff===0;
};
const json = (data,status=200,extra={}) => new Response(JSON.stringify(data),{status,headers:{...headers,"Content-Type":"application/json; charset=utf-8",...extra}});
const fail = (message,status=400) => json({ok:false,message},status);
const b64url = v => btoa(String.fromCharCode(...new Uint8Array(v))).replaceAll("+","-").replaceAll("/","_").replace(/=+$/,"");
const decode64url = v => bytes(v.replaceAll("-","+").replaceAll("_","/").padEnd(Math.ceil(v.length/4)*4,"="));
const now = () => Math.floor(Date.now()/1000);
function config(env) {
  const issuer=JSON.parse(env.RAINYDUB_ADMIN_CONFIG || "{}");
  const auth=JSON.parse(env.RAINYDUB_ADMIN_AUTH || "{}");
  if(issuer.publicKey!==PUBLIC || !/^[a-f0-9]{64}$/.test(auth.authHash||"") ||
     typeof auth.salt!=="string" || typeof issuer.privateKey!=="string" || typeof auth.sessionKey!=="string") throw new Error("not configured");
  return {publicKey:issuer.publicKey,privateKey:issuer.privateKey,salt:auth.salt,authHash:auth.authHash,sessionKey:auth.sessionKey};
}
async function hmacKey(c) {return crypto.subtle.importKey("raw",bytes(c.sessionKey),{name:"HMAC",hash:"SHA-256"},false,["sign","verify"]);}
async function session(c) {
  const data=b64url(enc.encode(JSON.stringify({sub:"admin",exp:now()+TTL,nonce:crypto.randomUUID()})));
  const mac=b64url(await crypto.subtle.sign("HMAC",await hmacKey(c),enc.encode(data)));
  return data+"."+mac;
}
async function isSession(req,c) {
  try {
    const token=(req.headers.get("Cookie")||"").split(";").map(x=>x.trim()).find(x=>x.startsWith(COOKIE+"="))?.slice(COOKIE.length+1);
    if(!token || token.length>512) return false;
    const p=token.split(".");
    if(p.length!==2 || !p.every(x=>/^[A-Za-z0-9_-]+$/.test(x))) return false;
    if(!await crypto.subtle.verify("HMAC",await hmacKey(c),decode64url(p[1]),enc.encode(p[0]))) return false;
    const v=JSON.parse(new TextDecoder().decode(decode64url(p[0])));
    return v.sub==="admin" && typeof v.exp==="number" && v.exp>now() && v.exp<=now()+TTL;
  } catch { return false; }
}
const setCookie = (value,maxAge) => COOKIE+"="+value+"; Path=/; HttpOnly; Secure; SameSite=Strict; Max-Age="+maxAge;
export async function onRequest(context) {
  const {request,env}=context;
  if(request.method!=="POST") return fail("Зөвшөөрөгдөөгүй хүсэлт.",405);
  if(new URL(request.url).origin!==HOST || request.headers.get("Origin")!==HOST) return fail("Зөвшөөрөгдөөгүй хүсэлт.",403);
  if(!request.headers.get("Content-Type")?.startsWith("application/json")) return fail("Хүсэлтийн формат буруу.",415);
  try {
    const c=config(env);
    if(Number(request.headers.get("Content-Length"))>4096) return fail("Хэт урт хүсэлт.",413);
    const raw=await request.text();
    if(raw.length>4096) return fail("Хэт урт хүсэлт.",413);
    const body=JSON.parse(raw);
    if(body.action==="login"){
      const {username,password,accessCode}=body;
      if(typeof username!=="string"||typeof password!=="string"||typeof accessCode!=="string"||username.length>128||password.length>128||accessCode.length>128) return fail("Нэвтрэх мэдээлэл буруу.",401);
      const candidate=hex(await crypto.subtle.digest("SHA-256",enc.encode(["rainydub-admin-v1",c.salt,username,password,accessCode].join("\0"))));
      if(!safeEqual(candidate,c.authHash)) return fail("Нэвтрэх мэдээлэл буруу.",401);
      return json({ok:true,expiresIn:TTL},200,{"Set-Cookie":setCookie(await session(c),TTL)});
    }
    if(body.action==="logout")return json({ok:true},200,{"Set-Cookie":setCookie("",0)});
    if(!await isSession(request,c))return fail("Дахин нэвтэрнэ үү.",401);
    if(body.action==="status")return json({ok:true});
    if(body.action!=="issue")return fail("Тодорхойгүй үйлдэл.");
    const device=typeof body.device==="string"?body.device.trim().toLowerCase():"";
    if(!/^[a-f0-9]{64}$/.test(device))return fail("Компьютерийн код 64 тэмдэгттэй 16-тын код байх ёстой.");
    const msg=enc.encode("rainydub:1:"+device);
    const key=await crypto.subtle.importKey("pkcs8",bytes(c.privateKey),{name:"Ed25519"},false,["sign"]);
    const signature=await crypto.subtle.sign("Ed25519",key,msg);
    const pub=await crypto.subtle.importKey("raw",fromHex(PUBLIC),{name:"Ed25519"},false,["verify"]);
    if(signature.byteLength!==64||!await crypto.subtle.verify("Ed25519",pub,signature,msg))throw new Error("signature invalid");
    return new Response(signature,{status:200,headers:{...headers,"Content-Type":"application/octet-stream","Content-Disposition":'attachment; filename="RainyDUB.lic"'}});
  } catch {
    return fail("Лицензийн сервер түр ашиглах боломжгүй.",503);
  }
}
