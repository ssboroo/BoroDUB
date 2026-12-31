//! Optional, isolated research voice runtime. The child is never allowed to fetch weights.
use std::{path::{Path, PathBuf}, process::{Child, Stdio}, sync::{Mutex, atomic::{AtomicBool, Ordering}}, time::Duration};

pub fn is_engine(id: &str) -> bool {
    matches!(id, "omnivoice" | "omnivoice-khalkha" | "kitten-mn")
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
        let env = if engine == "kitten-mn" { "kitten-env" } else { "omni-env" };
        let python = tools.join(env).join("Scripts/python.exe");
        let worker = tools.join("mn_tts_worker.py");
        let model_dir = models.join("mn-research");
        let model_ready = match engine {
            "omnivoice" => model_dir.join("omnivoice/config.json").is_file(),
            "omnivoice-khalkha" => model_dir.join("omnivoice/config.json").is_file()
                && model_dir.join("omnivoice-khalkha/adapter_config.json").is_file(),
            "kitten-mn" => model_dir.join("kitten-teacher/code/infer.py").is_file()
                && model_dir.join("StyleTTS2").is_dir(),
            _ => false,
        };
        if !python.is_file() || !worker.is_file() || !model_ready {
            return Err(format!("{engine}: install the optional runtime and weights using tools/mn-tts/install.ps1"));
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
        *self.child.lock().map_err(|e| e.to_string())? = Some(child);
        let status = loop {
            let mut slot = self.child.lock().map_err(|e| e.to_string())?;
            let proc = slot.as_mut().ok_or("Research voice process missing")?;
            if self.cancelled.load(Ordering::SeqCst) {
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
