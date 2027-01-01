//! Optional, isolated research voice runtime. The child is never allowed to fetch weights.
use std::{path::{Path, PathBuf}, process::{Child, Stdio}, sync::{Mutex, atomic::{AtomicBool, Ordering}}, time::Duration};

pub fn is_engine(id: &str) -> bool {
    matches!(id, "omnivoice" | "omnivoice-khalkha" | "kitten-mn")
}

pub const ENGINES: [&str; 3] = ["omnivoice", "omnivoice-khalkha", "kitten-mn"];
fn runtime_name(id: &str) -> &'static str { if id == "kitten-mn" { "kitten-env" } else { "omni-env" } }
pub fn installed(repo: &Path, models: &Path, id: &str) -> bool {
    let tools = repo.join("tools/mn-tts");
    let root = models.join("mn-research");
    let base = ["config.json", "model.safetensors", "audio_tokenizer/model.safetensors", "audio_tokenizer/preprocessor_config.json"]
        .iter().all(|f| root.join("omnivoice").join(f).is_file());
    let weights = match id {
        "omnivoice" => base,
        "omnivoice-khalkha" => base && root.join("omnivoice-khalkha/adapter_config.json").is_file()
            && (root.join("omnivoice-khalkha/adapter_model.safetensors").is_file() || root.join("omnivoice-khalkha/adapter_model.bin").is_file()),
        "kitten-mn" => root.join("kitten-teacher/code/infer.py").is_file() && root.join("kitten-teacher/rainydub-model.json").is_file() && root.join("StyleTTS2").is_dir(),
        _ => false,
    };
    // A successful bootstrap writes this marker only after the actual tensor and import checks.
    let runtime = tools.join(runtime_name(id));
    let verified = std::fs::read_to_string(runtime.join("rainydub-device.txt"))
        .is_ok_and(|v| matches!(v.trim().to_ascii_lowercase().as_str(), "cpu" | "cuda"));
    weights && verified && runtime.join("Scripts/python.exe").is_file() && tools.join("mn_tts_worker.py").is_file()
}
pub fn status(repo: &Path, models: &Path) -> serde_json::Value {
    serde_json::json!({"supported":cfg!(windows),"engines":ENGINES.map(|id| {
        let device = std::fs::read_to_string(repo.join("tools/mn-tts").join(runtime_name(id)).join("rainydub-device.txt"))
            .unwrap_or_default().trim().to_ascii_lowercase();
        serde_json::json!({"id":id,"installed":installed(repo,models,id),"device":device})
    })})
}
#[cfg(windows)]
fn run_setup(repo: &Path, mut cmd: std::process::Command, progress: crate::jobs::ProgressFn) -> Result<(), String> {
    use std::io::{Read, Seek, SeekFrom};
    let dir = repo.join("logs");
    std::fs::create_dir_all(&dir).map_err(|e| e.to_string())?;
    let path = dir.join("mn-voice-setup.log");
    let log = std::fs::File::create(&path).map_err(|e| e.to_string())?;
    cmd.stdin(Stdio::null()).stdout(Stdio::from(log.try_clone().map_err(|e| e.to_string())?)).stderr(Stdio::from(log));
    let mut child = cmd.spawn().map_err(|e| e.to_string())?;
    let _tracked = dub_core::proc::track(child.id());
    let tail = || -> String {
        let Ok(mut f) = std::fs::File::open(&path) else { return String::new() };
        let n = f.metadata().map(|m| m.len()).unwrap_or(0);
        let _ = f.seek(SeekFrom::Start(n.saturating_sub(6000)));
        let mut buf = Vec::new();
        let _ = f.read_to_end(&mut buf);
        String::from_utf8_lossy(&buf).to_string()
    };
    let mut last = String::new();
    loop {
        if let Err(e) = crate::jobs::check_cancelled() {
            let _ = child.kill(); let _ = child.wait(); return Err(e);
        }
        let detail = tail();
        let line = detail.lines().rev().find(|s| !s.trim().is_empty()).unwrap_or("").trim().to_string();
        if !line.is_empty() && line != last {
            progress(serde_json::json!({"stage":"download","msg":line}));
            last = line;
        }
        match child.try_wait() {
            Ok(Some(s)) if s.success() => return Ok(()),
            Ok(Some(s)) => return Err(format!("Voice setup failed ({s}): {}. Log: {}", tail(), path.display())),
            Ok(None) => std::thread::sleep(Duration::from_millis(400)),
            Err(e) => { let _ = child.kill(); let _ = child.wait(); return Err(e.to_string()); }
        }
    }
}
pub fn install(repo: &Path, models: &Path, id: &str, device: &str, progress: crate::jobs::ProgressFn) -> Result<(), String> {
    #[cfg(windows)] {
        let engine = match id { "omnivoice" => "OmniVoice", "omnivoice-khalkha" => "Khalkha", "kitten-mn" => "Kitten", _ => return Err("Unknown voice model".into()) };
        let target = match device { "cpu" => "CPU", "gpu" => "CUDA", _ => return Err("Invalid device".into()) };
        let script = repo.join("tools/mn-tts/install.ps1");
        if !script.is_file() { return Err("Voice installer is missing; reinstall RainyDUB".into()); }
        crate::tts_host::unload(); crate::acpp::stop();
        let mut cmd = dub_core::proc::host_command("powershell.exe");
        cmd.args(["-NoProfile","-NonInteractive","-ExecutionPolicy","Bypass","-File"]).arg(script)
            .args(["-Engine",engine,"-Device",target,"-ModelsRoot"]).arg(models).arg("-Bootstrap")
            .env("PYTHONUTF8","1").env("PYTHONUNBUFFERED","1");
        run_setup(repo,cmd,progress)?;
        if !installed(repo,models,id) { return Err("Voice installation did not produce all required files".into()); }
        Ok(())
    }
    #[cfg(not(windows))] { let _ = (repo,models,id,device,progress); Err("Windows runtime required".into()) }
}
pub fn create_presets(repo: &Path, models: &Path, voices: &Path, device: &str, progress: crate::jobs::ProgressFn) -> Result<(), String> {
    #[cfg(windows)] {
        if !installed(repo,models,"omnivoice") { return Err("Install OmniVoice first".into()); }
        crate::tts_host::unload(); crate::acpp::stop();
        let tools = repo.join("tools/mn-tts");
        let mut cmd = dub_core::proc::host_command(tools.join("omni-env/Scripts/python.exe"));
        cmd.arg("-I").arg(tools.join("create_mn_voices.py")).arg("--models").arg(models.join("mn-research"))
            .arg("--voices").arg(voices).arg("--device").arg(device)
            .env("PYTHONUTF8","1").env("PYTHONUNBUFFERED","1");
        run_setup(repo,cmd,progress)
    }
    #[cfg(not(windows))] { let _ = (repo,models,voices,device,progress); Err("Windows runtime required".into()) }
}

pub struct Voice {
    python: PathBuf,
    worker: PathBuf,
    models: PathBuf,
    engine: String,
    device: String,
    consent: bool,
    cancelled: AtomicBool,
    child: Mutex<Option<Child>>,
}

impl Voice {
    pub fn load(repo: &Path, models: &Path, engine: &str, lang: &str) -> Result<Self, String> {
        if !lang.eq_ignore_ascii_case("mn") {
            return Err("Research voices currently support Mongolian (mn) only".into());
        }
        let sel = crate::models::load_selection(models);
        let device = sel.get("tts_backend").and_then(|v| v.as_str()).unwrap_or("auto").to_string();
        if device == "vulkan" { return Err("Mongolian research voice: use Auto, CPU or CUDA, not Vulkan".into()); }
        let consent = sel.get("mn_voice_consent").and_then(|v| v.as_str()) == Some("1");
        if engine != "omnivoice-khalkha" && !consent {
            return Err("Mongolian research voice: confirm permission to use all reference voices in model settings".into());
        }
        let tools = repo.join("tools/mn-tts");
        let python = tools.join(runtime_name(engine)).join("Scripts/python.exe");
        let worker = tools.join("mn_tts_worker.py");
        let model_dir = models.join("mn-research");
        if !installed(repo, models, engine) {
            return Err(format!("{engine}: download the runtime and model in Settings > Mongolian research voice"));
        }
        Ok(Self { python, worker, models: model_dir, engine: engine.to_owned(), device, consent,
            cancelled: AtomicBool::new(false), child: Mutex::new(None) })
    }

    pub fn speak(&self, text: &str, lang: &str, reference: &str, ref_text: Option<&str>, opts: &str) -> Result<(Vec<f32>, i32), String> {
        self.cancelled.store(false, Ordering::SeqCst);
        let tmp = tempfile::tempdir().map_err(|e| e.to_string())?;
        let input = tmp.path().join("request.json");
        let output = tmp.path().join("voice.wav");
        let log = tmp.path().join("worker.log");
        let seed = serde_json::from_str::<serde_json::Value>(opts).ok()
            .and_then(|v| v.get("seed").and_then(|v| v.as_u64())).unwrap_or_else(|| uuid::Uuid::new_v4().as_u64_pair().0);
        let request = serde_json::json!({"engine":self.engine, "lang":lang, "text":text,
            "ref_audio":reference, "ref_text":ref_text.unwrap_or(""), "seed":seed,
            "device":self.device, "consent":self.consent});
        std::fs::write(&input, serde_json::to_vec(&request).map_err(|e| e.to_string())?).map_err(|e| e.to_string())?;
        let file = std::fs::File::create(&log).map_err(|e| e.to_string())?;
        let child = dub_core::proc::host_command(&self.python)
            .arg("-I").arg(&self.worker).arg("--request").arg(&input)
            .arg("--models").arg(&self.models).arg("--output").arg(&output)
            .env("HF_HUB_OFFLINE", "1").env("TRANSFORMERS_OFFLINE", "1")
            .stdin(Stdio::null()).stdout(Stdio::from(file.try_clone().map_err(|e| e.to_string())?))
            .stderr(Stdio::from(file)).spawn().map_err(|e| e.to_string())?;
        let _tracked = dub_core::proc::track(child.id());
        *self.child.lock().map_err(|e| e.to_string())? = Some(child);
        let status = loop {
            let mut slot = self.child.lock().map_err(|e| e.to_string())?;
            let proc = slot.as_mut().ok_or("Research voice process missing")?;
            if self.cancelled.load(Ordering::SeqCst) || crate::jobs::check_cancelled().is_err() {
                let _ = proc.kill();
                let _ = proc.wait();
                slot.take();
                return Err(crate::jobs::CANCELLED.to_string());
            }
            match proc.try_wait() {
                Ok(Some(status)) => { slot.take(); break status; }
                Ok(None) => {}
                Err(e) => { let _ = proc.kill(); let _ = proc.wait(); slot.take(); return Err(e.to_string()); }
            }
            drop(slot);
            std::thread::sleep(Duration::from_millis(100));
        };
        if !status.success() {
            let log = std::fs::read_to_string(log).unwrap_or_default();
            let tail: String = log.chars().rev().take(1800).collect::<Vec<_>>().into_iter().rev().collect();
            return Err(format!("{}: {status}: {tail}", self.engine));
        }
        let (samples, rate) = crate::wavio::read_mono_f32(&output)?;
        if samples.is_empty() || samples.iter().any(|s| !s.is_finite()) {
            return Err("Research voice generated invalid audio".into());
        }
        Ok((samples, rate as i32))
    }

    pub fn cancel(&self) {
        self.cancelled.store(true, Ordering::SeqCst);
        if let Ok(mut slot) = self.child.lock() {
            if let Some(child) = slot.as_mut() { let _ = child.kill(); }
        }
    }
}

#[cfg(test)]
mod tests {
    #[test]
    fn only_known_engines_are_recognized() {
        for id in ["omnivoice", "omnivoice-khalkha", "kitten-mn"] { assert!(super::is_engine(id)); }
        assert!(!super::is_engine("higgs"));
    }
}
