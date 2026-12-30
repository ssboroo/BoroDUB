(() => {
const input=document.getElementById("device"),copy=document.getElementById("copy"),status=document.getElementById("status");
const code=location.hash.slice(1).replace(/^activate=/,"").trim().toLowerCase();
if(/^[a-f0-9]{64}$/.test(code)){input.value=code;copy.disabled=false;}else{status.textContent="Програмаа нээгээд идэвхжүүлэх холбоосоор дахин орно уу."}
copy.addEventListener("click",async()=>{try{await navigator.clipboard.writeText(input.value);status.textContent="Код хуулсан."}catch{input.select();status.textContent="Кодыг сонголоо. Ctrl+C дарж хуулна уу."}});
})();