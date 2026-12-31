
use std::{process::{Command,Stdio},path::PathBuf,os::windows::process::CommandExt,io::{BufRead,BufReader},sync::Mutex};
use tauri::Manager;
static JOB: Mutex<()> = Mutex::new(());
fn fail(e: impl std::fmt::Display)->String {e.to_string()}
async fn pick()->Option<String>{
    rfd::AsyncFileDialog::new().add_filter("Видео",&["mp4","mov","mkv","webm","avi","m4v"]).pick_file().await.map(|f|f.path().to_string_lossy().into_owned())
}
async fn dub(input:String,lang:String,review:bool,bed:bool,progress:tauri::AppHandle)->Result<String,String>{
    let src=PathBuf::from(input);
    if !src.is_file() || !src.is_absolute(){return Err("Видеогоо сонгоно уу.".into())}
    if !lang.chars().all(|c|c.is_ascii_lowercase())||lang.len()>4{return Err("Хэл буруу байна.".into())}
    let file=rfd::AsyncFileDialog::new().set_file_name(format!("{}-mn.mp4",src.file_stem().unwrap().to_string_lossy())).add_filter("MP4",&["mp4"]).save_file().await.ok_or("Хадгалахыг цуцаллаа.")?;
    let out=file.path().with_extension("mp4");
    tauri::async_runtime::spawn_blocking(move || -> Result<String,String> {
        let _job=JOB.try_lock().map_err(|_|"Өмнөх ажил дуусаагүй байна.")?;
        if out.exists()||out.with_extension("srt").exists(){return Err("Ижил нэртэй видео эсвэл хадмал байна. Шинэ нэр өгнө үү.".into())}
        let app=std::env::current_exe().map_err(fail)?.parent().unwrap().to_owned();
        let root=PathBuf::from(std::env::var_os("LOCALAPPDATA").ok_or("LocalAppData олдсонгүй.")?).join("RainyDUBPro");
        std::fs::create_dir_all(&root).map_err(fail)?;
        let log=std::fs::File::create(root.join("latest.log")).map_err(fail)?;
        let mut child=Command::new(app.join("python312/python.exe")).current_dir(&app)
            .args(["-I","-X","utf8","-u","video_cpu.py","start"]).arg(&src).arg(&root).arg(&out)
            .env("RD_LANG",lang).env("RD_STYLE","auto").env("RD_REVIEW",if review{"1"}else{"0"})
            .env("RD_BED",if bed{"1"}else{"0"}).env("PYTHONUTF8","1")
            .stdout(Stdio::piped()).stderr(log).creation_flags(0x08000000).spawn().map_err(fail)?;
        for line in BufReader::new(child.stdout.take().unwrap()).lines().map_while(Result::ok){
            if line.contains("/5 ") || line.starts_with("Дүр") || line.starts_with("Хоолой ") { notify(&progress,&line,false,false); }
        }
        if !child.wait().map_err(fail)?.success() || !out.is_file() || !out.with_extension("srt").is_file(){
            return Err(format!("Ажил дууссангүй. Хадгалсан шатнаас дахин эхлүүлж болно. Алдааны бүртгэл — {}",root.join("latest.log").display()))
        }
        let _=Command::new("explorer.exe").arg("/select,").arg(&out).spawn();
        Ok(out.display().to_string())
    }).await.map_err(fail)?
}

fn notify(app:&tauri::AppHandle,msg:&str,done:bool,error:bool){
    if let Some(win)=app.get_webview_window("main"){
        let data=serde_json::json!({"msg":msg,"done":done,"error":error});
        let _=win.eval(format!("window.dispatchEvent(new CustomEvent('rainy-progress',{{detail:{data}}}))"));
    }
}
pub fn start(app:tauri::AppHandle,lang:String,review:bool,bed:bool){
    tauri::async_runtime::spawn(async move{
        let Some(path)=pick().await else {notify(&app,"Видео сонгоогүй байна.",true,false);return};
        match dub(path,lang,review,bed,app.clone()).await{
            Ok(dest)=>notify(&app,&format!("Видео, хадмал хадгалагдлаа — {dest}"),true,false),
            Err(msg)=>notify(&app,&msg,true,true)
        }
    });
}
