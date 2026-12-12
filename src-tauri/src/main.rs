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
    let worker = worker_path()?;
    let python = std::env::var("BORODUB_PYTHON").unwrap_or_else(|_| "python".into());
    let output = Command::new(python).arg(worker).args(args).output()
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
    let workspace = app.path().app_data_dir().map_err(|e| format!("App data зам олдсонгүй: {e}"))?
        .join("projects").join("current").join("artifacts");
    let media = path;
    tauri::async_runtime::spawn_blocking(move || {
        std::fs::create_dir_all(&workspace).map_err(|e| format!("Ажлын хавтас үүсгэхэд алдаа: {e}"))?;
        let output = workspace.to_string_lossy().to_string();
        call_worker(&["process", &media, &output, "--device", "auto", "--compute-type", "int8"])
    }).await.map_err(|e| format!("Media worker task алдаа: {e}"))?
}

#[tauri::command]
async fn translate_transcript(transcript_json: String, model: Option<String>) -> Result<serde_json::Value, String> {
    if !Path::new(&transcript_json).is_file() { return Err("Transcript JSON олдсонгүй.".into()); }
    let model_name = model.unwrap_or_else(|| "qwen2.5:7b".into());
    tauri::async_runtime::spawn_blocking(move || {
        call_worker(&["translate", &transcript_json, "--model", &model_name])
    }).await.map_err(|e| format!("Translation worker task алдаа: {e}"))?
}

fn main() {
    tauri::Builder::default().plugin(tauri_plugin_dialog::init())
        .invoke_handler(tauri::generate_handler![app_health, probe_media, process_media, translate_transcript])
        .run(tauri::generate_context!()).expect("error while running BoroDUB desktop application");
}
