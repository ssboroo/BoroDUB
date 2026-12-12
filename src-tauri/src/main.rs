#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use std::{path::Path, process::Command};
use tauri::Manager;

fn worker_path() -> Result<std::path::PathBuf, String> {
    let path = std::env::var("BORODUB_WORKER").map(std::path::PathBuf::from)
        .unwrap_or_else(|_| std::env::current_dir().unwrap_or_default().join("engine").join("borodub_worker.py"));
    if !path.is_file() { return Err(format!("BoroDUB worker олдсонгүй: {}", path.display())); }
    Ok(path)
}

fn call_worker(args: &[&str]) -> Result<serde_json::Value, String> {
    call_worker_with_env(args, &[])
}

fn call_worker_with_env(args: &[&str], envs: &[(String, String)]) -> Result<serde_json::Value, String> {
    call_worker_with_runtime(args, None, envs)
}

fn call_worker_with_runtime(args: &[&str], python_override: Option<String>, envs: &[(String, String)]) -> Result<serde_json::Value, String> {
    let worker = worker_path()?;
    let python = python_override.unwrap_or_else(|| std::env::var("BORODUB_PYTHON").unwrap_or_else(|_| "python".into()));
    let mut command = Command::new(python);
    command.arg(worker).args(args)
        .env("HF_HUB_OFFLINE", "1")
        .env("TRANSFORMERS_OFFLINE", "1")
        .env("HF_DATASETS_OFFLINE", "1")
        .env("HF_HUB_DISABLE_TELEMETRY", "1")
        .env("DO_NOT_TRACK", "1");
    for (key, value) in envs { command.env(key, value); }
    let output = command.output()
        .map_err(|e| format!("Worker эхлүүлэх боломжгүй: {e}"))?;
    if !output.status.success() {
        let detail = String::from_utf8_lossy(&output.stderr).trim().to_string();
        return Err(if detail.is_empty() { "Media worker амжилтгүй.".into() } else { detail });
    }
    let envelope: serde_json::Value = serde_json::from_slice(&output.stdout)
        .map_err(|e| format!("Worker JSON буруу: {e}"))?;
    if envelope.get("ok").and_then(|v| v.as_bool()) != Some(true) {
        return Err(envelope.get("error").and_then(|v| v.as_str()).unwrap_or("Worker алдаа").into());
    }
    Ok(envelope["result"].clone())
}

fn copy_model_directory(source: &Path, destination: &Path) -> Result<(), String> {
    std::fs::create_dir_all(destination).map_err(|e| format!("Model хавтас үүсгэхэд алдаа: {e}"))?;
    for entry in std::fs::read_dir(source).map_err(|e| format!("Model хавтас уншихад алдаа: {e}"))? {
        let entry = entry.map_err(|e| format!("Model файл уншихад алдаа: {e}"))?;
        let from = entry.path();
        let to = destination.join(entry.file_name());
        if from.is_dir() {
            copy_model_directory(&from, &to)?;
        } else if from.is_file() {
            std::fs::copy(&from, &to).map_err(|e| format!("Model файл хуулахад алдаа: {e}"))?;
        }
    }
    Ok(())
}

#[tauri::command]
fn import_diarization_model(app: tauri::AppHandle, source: String) -> Result<serde_json::Value, String> {
    let source = std::fs::canonicalize(&source).map_err(|e| format!("Сонгосон model хавтас олдсонгүй: {e}"))?;
    if !source.is_dir() { return Err("Diarization model хавтас сонгоно уу.".into()); }
    let has_config = source.join("config.yaml").is_file() || source.join("config.yml").is_file();
    if !has_config { return Err("Pyannote model-д config.yaml файл шаардлагатай.".into()); }
    if !source.join("LICENSE.txt").is_file() {
        return Err("Model-ийн LICENSE.txt болон эх сурвалжийн мэдээллийг хавтсанд нэмнэ үү.".into());
    }
    let app_data = app.path().app_data_dir().map_err(|e| format!("App data зам олдсонгүй: {e}"))?;
    let destination = app_data.join("models").join("pyannote").join("speaker-diarization-community-1");
    if destination.exists() { return Err("Diarization model аль хэдийн импортлогдсон байна. Эхлээд хуучин model-ийг гараар нөөцөлж солино уу.".into()); }
    if let Some(parent) = destination.parent() {
        std::fs::create_dir_all(parent).map_err(|e| format!("Model хавтас үүсгэхэд алдаа: {e}"))?;
    }
    copy_model_directory(&source, &destination)?;
    Ok(serde_json::json!({"imported":true,"path":destination,"model":"pyannote-local"}))
}

#[tauri::command]
async fn get_vits_voices(app: tauri::AppHandle) -> Result<serde_json::Value, String> {
    let app_data = app.path().app_data_dir().map_err(|e| format!("App data зам олдсонгүй: {e}"))?;
    let model_dir = std::env::var("BORODUB_VITS_MODEL_DIR").map(std::path::PathBuf::from)
        .unwrap_or_else(|_| app_data.join("models").join("vits"));
    if !model_dir.is_dir() { return Err(format!("Монгол VITS model pack олдсонгүй: {}", model_dir.display())); }
    tauri::async_runtime::spawn_blocking(move || {
        let model = model_dir.to_string_lossy().to_string();
        let python = std::env::var("BORODUB_PYTHON_VITS").ok();
        call_worker_with_runtime(&["list-voices", &model], python, &[])
    }).await.map_err(|e| format!("Voice жагсаалт авах task алдаа: {e}"))?
}

#[tauri::command]
fn app_health() -> serde_json::Value {
    serde_json::json!({"application":"BoroDUB","version":env!("CARGO_PKG_VERSION"),
        "status":"desktop-shell-ready","ai_runtime":"modular-local-worker"})
}

#[tauri::command]
fn probe_media(path: String) -> Result<serde_json::Value, String> {
    if !Path::new(&path).is_file() { return Err("Сонгосон медиа файл олдсонгүй.".into()); }
    call_worker(&["probe", &path])
}

#[tauri::command]
async fn process_media(app: tauri::AppHandle, path: String) -> Result<serde_json::Value, String> {
    if !Path::new(&path).is_file() { return Err("Сонгосон медиа файл олдсонгүй.".into()); }
    let app_data = app.path().app_data_dir().map_err(|e| format!("App data зам олдсонгүй: {e}"))?;
    let workspace = app_data.join("projects").join("current").join("artifacts");
    let asr_model = app_data.join("models").join("asr").join("faster-whisper-base");
    let diarization_model = app_data.join("models").join("pyannote").join("speaker-diarization-community-1");
    let media = path;
    tauri::async_runtime::spawn_blocking(move || {
        std::fs::create_dir_all(&workspace).map_err(|e| format!("Ажлын хавтас үүсгэхэд алдаа: {e}"))?;
        let output = workspace.to_string_lossy().to_string();
        let mut envs = Vec::new();
        if asr_model.join("model.bin").is_file() && asr_model.join("config.json").is_file() { envs.push(("BORODUB_ASR_MODEL_PATH".to_string(), asr_model.to_string_lossy().to_string())); }
        if diarization_model.is_dir() { envs.push(("BORODUB_DIARIZATION_MODEL".to_string(), diarization_model.to_string_lossy().to_string())); }
        call_worker_with_env(&["process", &media, &output, "--device", "auto", "--compute-type", "int8"], &envs)
    }).await.map_err(|e| format!("Media worker task алдаа: {e}"))?
}

#[tauri::command]
async fn translate_transcript(transcript_json: String, model: Option<String>) -> Result<serde_json::Value, String> {
    if !Path::new(&transcript_json).is_file() { return Err("Transcript JSON олдсонгүй.".into()); }
    let model_name = model.unwrap_or_else(|| "qwen2.5:1.5b".into());
    tauri::async_runtime::spawn_blocking(move || {
        call_worker(&["translate", &transcript_json, "--model", &model_name])
    }).await.map_err(|e| format!("Translation worker task алдаа: {e}"))?
}


#[tauri::command]
async fn synthesize_segment(app: tauri::AppHandle, engine: String, text: String, voice: String) -> Result<serde_json::Value, String> {
    let app_data = app.path().app_data_dir().map_err(|e| format!("App data зам олдсонгүй: {e}"))?;
    let model_dir = std::env::var(if engine == "oron" { "BORODUB_ORON_MODEL_DIR" } else { "BORODUB_VITS_MODEL_DIR" })
        .map(std::path::PathBuf::from)
        .unwrap_or_else(|_| app_data.join("models").join(if engine == "oron" { "oron" } else { "vits" }));
    if !model_dir.is_dir() { return Err(format!("{} model pack олдсонгүй: {}", engine, model_dir.display())); }
    let output_dir = app_data.join("projects").join("current").join("audio").join("dialogue");
    let output_name = format!("line_{}.wav", std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap_or_default().as_nanos());
    let output = output_dir.join(output_name);
    tauri::async_runtime::spawn_blocking(move || {
        std::fs::create_dir_all(&output_dir).map_err(|e| format!("Audio хавтас үүсгэхэд алдаа: {e}"))?;
        let model = model_dir.to_string_lossy().to_string();
        let out = output.to_string_lossy().to_string();
        let python_var = if engine == "oron" { "BORODUB_PYTHON_ORON" } else { "BORODUB_PYTHON_VITS" };
        let python = std::env::var(python_var).ok();
        call_worker_with_runtime(&["synthesize", &engine, &text, &out, &model, "--speaker", &voice], python, &[])
    }).await.map_err(|e| format!("TTS worker task алдаа: {e}"))?
}


#[tauri::command]
async fn synthesize_batch(app: tauri::AppHandle, engine: String, segments: Vec<serde_json::Value>, voice: String) -> Result<serde_json::Value, String> {
    if segments.is_empty() { return Err("Синтезлэх мөр алга.".into()); }
    let app_data = app.path().app_data_dir().map_err(|e| format!("App data зам олдсонгүй: {e}"))?;
    let model_dir = std::env::var(if engine == "oron" { "BORODUB_ORON_MODEL_DIR" } else { "BORODUB_VITS_MODEL_DIR" })
        .map(std::path::PathBuf::from)
        .unwrap_or_else(|_| app_data.join("models").join(if engine == "oron" { "oron" } else { "vits" }));
    if !model_dir.is_dir() { return Err(format!("{} model pack олдсонгүй: {}", engine, model_dir.display())); }
    let project = app_data.join("projects").join("current");
    let output_dir = project.join("audio").join("dialogue");
    let input_json = project.join("synthesis-batch.json");
    let json = serde_json::to_vec(&segments).map_err(|e| format!("Segment JSON алдаа: {e}"))?;
    std::fs::create_dir_all(&project).map_err(|e| format!("Project хавтас үүсгэхэд алдаа: {e}"))?;
    std::fs::write(&input_json, json).map_err(|e| format!("Segment JSON хадгалахад алдаа: {e}"))?;
    tauri::async_runtime::spawn_blocking(move || {
        std::fs::create_dir_all(&output_dir).map_err(|e| format!("Audio хавтас үүсгэхэд алдаа: {e}"))?;
        let model = model_dir.to_string_lossy().to_string();
        let input = input_json.to_string_lossy().to_string();
        let output = output_dir.to_string_lossy().to_string();
        let python_var = if engine == "oron" { "BORODUB_PYTHON_ORON" } else { "BORODUB_PYTHON_VITS" };
        let python = std::env::var(python_var).ok();
        call_worker_with_runtime(&["synthesize-batch", &engine, &input, &output, &model, "--speaker", &voice], python, &[])
    }).await.map_err(|e| format!("Batch TTS worker task алдаа: {e}"))?
}


#[tauri::command]
async fn render_dialogue(app: tauri::AppHandle, segments: Vec<serde_json::Value>) -> Result<serde_json::Value, String> {
    let app_data = app.path().app_data_dir().map_err(|e| format!("App data зам олдсонгүй: {e}"))?;
    let project = app_data.join("projects").join("current");
    let json_path = project.join("segments-render.json");
    let output_path = project.join("audio").join("dialogue-stem.wav");
    let json = serde_json::to_vec(&segments).map_err(|e| format!("Segment JSON алдаа: {e}"))?;
    std::fs::create_dir_all(&project).map_err(|e| format!("Project хавтас үүсгэхэд алдаа: {e}"))?;
    std::fs::write(&json_path, json).map_err(|e| format!("Segment JSON хадгалахад алдаа: {e}"))?;
    tauri::async_runtime::spawn_blocking(move || {
        let input = json_path.to_string_lossy().to_string();
        let output = output_path.to_string_lossy().to_string();
        call_worker(&["render-dialogue", &input, &output])
    }).await.map_err(|e| format!("Dialogue render task алдаа: {e}"))?
}

#[tauri::command]
async fn make_subtitles(app: tauri::AppHandle, segments: Vec<serde_json::Value>) -> Result<serde_json::Value, String> {
    let app_data = app.path().app_data_dir().map_err(|e| format!("App data зам олдсонгүй: {e}"))?;
    let project = app_data.join("projects").join("current");
    let json_path = project.join("segments-render.json");
    let output_path = project.join("renders").join("mongolian.srt");
    let json = serde_json::to_vec(&segments).map_err(|e| format!("Segment JSON алдаа: {e}"))?;
    std::fs::create_dir_all(&project).map_err(|e| format!("Project хавтас үүсгэхэд алдаа: {e}"))?;
    std::fs::write(&json_path, json).map_err(|e| format!("Segment JSON хадгалахад алдаа: {e}"))?;
    tauri::async_runtime::spawn_blocking(move || {
        let input = json_path.to_string_lossy().to_string();
        let output = output_path.to_string_lossy().to_string();
        call_worker(&["make-srt", &input, &output])
    }).await.map_err(|e| format!("Subtitle task алдаа: {e}"))?
}

#[tauri::command]
async fn mix_master(app: tauri::AppHandle, dialogue: String, music: Option<String>, effects: Option<String>) -> Result<serde_json::Value, String> {
    let app_data = app.path().app_data_dir().map_err(|e| format!("App data зам олдсонгүй: {e}"))?;
    let output_path = app_data.join("projects").join("current").join("audio").join("master-24bit-48k.wav");
    tauri::async_runtime::spawn_blocking(move || {
        let mut args = vec!["mix".to_string(), dialogue, output_path.to_string_lossy().to_string()];
        if let Some(path) = music { args.push("--music".into()); args.push(path); }
        if let Some(path) = effects { args.push("--effects".into()); args.push(path); }
        let refs: Vec<&str> = args.iter().map(String::as_str).collect();
        call_worker(&refs)
    }).await.map_err(|e| format!("Audio mastering task алдаа: {e}"))?
}

#[tauri::command]
async fn export_project(app: tauri::AppHandle, source: String, master_audio: String, subtitles: Option<String>) -> Result<serde_json::Value, String> {
    let app_data = app.path().app_data_dir().map_err(|e| format!("App data зам олдсонгүй: {e}"))?;
    let output_path = app_data.join("projects").join("current").join("renders").join("borodub-final.mp4");
    tauri::async_runtime::spawn_blocking(move || {
        let mut args = vec!["export".to_string(), source, master_audio, output_path.to_string_lossy().to_string()];
        if let Some(path) = subtitles { args.push("--subtitles".into()); args.push(path); }
        let refs: Vec<&str> = args.iter().map(String::as_str).collect();
        call_worker(&refs)
    }).await.map_err(|e| format!("MP4 export task алдаа: {e}"))?
}

fn main() {
    tauri::Builder::default()
        .setup(|app| {
            if let Ok(resource_dir) = app.path().resource_dir() {
                let worker = resource_dir.join("engine").join("borodub_worker.py");
                if worker.is_file() && std::env::var_os("BORODUB_WORKER").is_none() {
                    std::env::set_var("BORODUB_WORKER", worker);
                }
                let runtime = resource_dir.join("offline-runtime");
                let core_python = runtime.join("python").join("python.exe");
                let vits_python = runtime.join("python-vits").join("python.exe");
                                let ffmpeg_dir = runtime.join("ffmpeg").join("bin");
                for (key, path) in [
                    ("BORODUB_PYTHON", core_python),
                    ("BORODUB_PYTHON_VITS", vits_python),
                    ("BORODUB_FFMPEG", ffmpeg_dir.join("ffmpeg.exe")),
                    ("BORODUB_FFPROBE", ffmpeg_dir.join("ffprobe.exe")),
                    ("BORODUB_ASR_MODEL_PATH", runtime.join("models").join("asr").join("faster-whisper-base")),
                    ("BORODUB_VITS_MODEL_DIR", runtime.join("models").join("vits")),
                    ("BORODUB_ORON_MODEL_DIR", runtime.join("models").join("oron")),
                    ("BORODUB_ORON_VOCODER_PATH", runtime.join("models").join("oron").join("vocos-mel-24khz")),
                ] {
                    if path.exists() && std::env::var_os(key).is_none() {
                        std::env::set_var(key, path);
                    }
                }
                let mut path_entries = vec![runtime.join("python"), runtime.join("python-vits"),
                    ffmpeg_dir];
                if let Some(existing) = std::env::var_os("PATH") {
                    path_entries.extend(std::env::split_paths(&existing));
                }
                if let Ok(path) = std::env::join_paths(path_entries) {
                    std::env::set_var("PATH", path);
                }
                let ollama = runtime.join("ollama").join("ollama.exe");
                let ollama_models = runtime.join("ollama").join("models");
                if ollama.is_file() {
                    let _ = Command::new(ollama).arg("serve")
                        .env("OLLAMA_HOST", "127.0.0.1:11434")
                         .env("OLLAMA_MODELS", ollama_models)
                        .env("OLLAMA_NO_CLOUD", "1")
                        .spawn();
                }
            }
            Ok(())
        })
        .plugin(tauri_plugin_dialog::init())
        .invoke_handler(tauri::generate_handler![app_health, get_vits_voices, import_diarization_model, probe_media, process_media, translate_transcript, synthesize_segment, synthesize_batch, render_dialogue, make_subtitles, mix_master, export_project])
        .run(tauri::generate_context!()).expect("error while running BoroDUB desktop application");
}
