const $=id=>document.getElementById(id)
const {invoke,Channel}=window.__TAURI__.core
let input=''
for(const [id,title] of Object.entries({auto:'Автомат',en:'Англи',ko:'Солонгос',zh:'Хятад',ja:'Япон',ru:'Орос',fr:'Франц',de:'Герман',es:'Испани',it:'Итали',pt:'Португал',tr:'Турк',hi:'Хинди',ar:'Араб',th:'Тай',vi:'Вьетнам',id:'Индонез',kk:'Казах',uk:'Украин',pl:'Польш',nl:'Нидерланд'}))$('lang').add(new Option(title,id))
function status(s,error=false){$('status').textContent=s;$('status').className=error?'error':''}
$('file').onclick=async()=>{
 try{const path=await invoke('pick');if(!path)return
 input=path;$('file').textContent=path;$('start').disabled=false;$('bar').value=0;status('Гаралтын нэрээ сонгомогц боловсруулалт эхэлнэ.')}
 catch(e){status(String(e),true)}
}
$('start').onclick=async()=>{
 const controls=document.querySelectorAll('button,input,select')
 controls.forEach(c=>c.disabled=true)
 $('log').textContent='';$('bar').removeAttribute('value')
 const progress=new Channel()
 progress.onmessage=line=>{
   $('log').textContent=($('log').textContent+line+'\n').slice(-4000)
   $('log').scrollTop=$('log').scrollHeight
   if(/^\d\/5/.test(line)){$('bar').value=Number(line[0])-1;status(line)}
   if(line.startsWith('Дүрүүд'))status('Дүрүүдийг ялгаж байна. Засварын цонх нээгдсэн бол мөрүүдээ шалгаад хадгална уу.')
 }
 try{status('Хадгалах газраа сонгоно уу.')
 const result=await invoke('dub',{input,lang:$('lang').value,review:$('review').checked,bed:$('bed').checked,progress})
 $('bar').value=5;status('Амжилттай хадгаллаа — '+result)}
 catch(e){$('bar').value=0;status(String(e),true)}
 finally{controls.forEach(c=>c.disabled=false)}
}