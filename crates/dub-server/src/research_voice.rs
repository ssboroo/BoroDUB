use std::{path::PathBuf, process::Stdio, sync::atomic::{AtomicBool, Ordering}, time::{Duration, Instant}};
use serde_json::json;

pub(crate) fn selected() -> Option<String> {
    match std::env::var("RAINYDUB_RESEARCH_VOICE").ok().as_deref() {
        Some("kitten") => Some("kitten".into()),
        Some("omnivoice") => Some("omnivoice".into()),
        Some("oron") => Some("oron".into()),
        Some("vits") => Some("vits".into()),
        Some("mms") => Some("mms".into()),
        _ => None,
    }
}
pub struct ResearchVoice {
    engine: String,
    root: PathBuf,
    python: PathBuf,
    device: String,
    cancel: AtomicBool,
}
impl ResearchVoice {
    pub fn new(engine: String) -> Result<Self,String> {
        if std::env::var("RAINYDUB_RESEARCH_CONSENT").ok().as_deref() != Some("1") {
            return Err("Research only: confirm noncommercial use and consent for all reference voices.".into());
        }
        let root=PathBuf::from(std::env::var("RAINYDUB_RESEARCH_ROOT").map_err(|_| "Set RAINYDUB_RESEARCH_ROOT to the prepared Voice Lab directory")?);
        let python=root.join(format!("venv-{engine}")).join("Scripts").join("python.exe");
        let device=if engine!="kitten" && std::env::var("RAINYDUB_RESEARCH_DEVICE").ok().as_deref()==Some("cuda") {"cuda"} else {"cpu"}.to_string();
        if !python.is_file() || !root.join("worker.py").is_file() { return Err("Run the separate Voice Lab preparation script first.".into()); }
        crate::llm_provider::release_local_models();
        crate::acpp::stop();
        Ok(Self{engine,root,python,device,cancel:AtomicBool::new(false)})
    }
    pub fn cancel(&self) { self.cancel.store(true,Ordering::SeqCst); }
    pub fn speak(&self,text:&str,lang:&str,reference:&str,ref_text:Option<&str>) -> Result<(Vec<f32>,i32),String> {
        if lang!="mn" { return Err("Research voice evaluation is currently limited to Mongolian.".into()); }
        self.cancel.store(false,Ordering::SeqCst);
        let tmp=tempfile::tempdir().map_err(|e| e.to_string())?;
        let input=tmp.path().join("input.json"); let output=tmp.path().join("out.wav"); let error=tmp.path().join("stderr.txt");
        let req=json!({"research_only":true,"consented_reference":true,"text":text,"ref":reference,"ref_text":ref_text.unwrap_or("")});
        std::fs::write(&input,serde_json::to_vec(&req).map_err(|e| e.to_string())?).map_err(|e| e.to_string())?;
        let mut child=dub_core::proc::host_command(&self.python)
            .arg(&self.root.join("worker.py")).arg("--engine").arg(&self.engine)
            .arg("--model").arg(self.root.join(&self.engine)).arg("--frontend").arg(self.root.join("kitten-frontend/code"))
            .arg("--device").arg(&self.device).arg("--speaker").arg(std::env::var("RAINYDUB_RESEARCH_SPEAKER").unwrap_or_default()).arg("--input").arg(&input).arg("--output").arg(&output)
            .stdin(Stdio::null()).stdout(Stdio::null()).stderr(Stdio::from(std::fs::File::create(&error).map_err(|e| e.to_string())?))
            .spawn().map_err(|e| e.to_string())?;
        let start=Instant::now();
        loop {
            if self.cancel.load(Ordering::SeqCst) || crate::jobs::check_cancelled().is_err() {
                let _=child.kill();let _=child.wait();return Err(crate::jobs::CANCELLED.to_string())
            }
            if start.elapsed()>Duration::from_secs(600) { let _=child.kill();let _=child.wait();return Err("Research voice timed out".into()); }
            match child.try_wait() {
                Ok(Some(status)) if status.success()=>break,
                Ok(Some(status))=>return Err(format!("ENGINE_FAILED: research {}: {status}: {}",self.engine,std::fs::read_to_string(error).unwrap_or_default())),
                Ok(None)=>std::thread::sleep(Duration::from_millis(150)),
                Err(e)=>{let _=child.kill();let _=child.wait();return Err(e.to_string())}
            }
        }
        let (audio,sr)=crate::wavio::read_mono_f32(&output)?;
        Ok((audio,sr as i32))
    }
}
