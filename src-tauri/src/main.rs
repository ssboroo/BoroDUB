#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use std::process::Command;

#[tauri::command]
fn app_health() -> serde_json::Value {
    serde_json::json!({
        "application": "BoroDUB",
        "version": env!("CARGO_PKG_VERSION"),
        "status": "desktop-shell-ready",
        "ai_runtime": "modular-local-worker"
    })
}

#[tauri::command]
fn probe_media(path: String) -> Result<serde_json::Value, String> {
    let input = std::path::Path::new(&path);
    if !input.is_file() { return Err("Сонгосон медиа файл олдсонгүй.".into()); }
    let worker = std::env::var("BORODUB_WORKER")
        .map(std::path::PathBuf::from)
        .unwrap_or_else(|_| std::env::current_dir().unwrap_or_default().join("engine").join("borodub_worker.py"));
    if !worker.is_file() {
        return Err("BoroDUB worker олдсонгүй. Developer mode-д engine/borodub_worker.py шаардлагатай.".into());
    }
    let python = std::env::var("BORODUB_PYTHON").unwrap_or_else(|_| "python".into());
    let output = Command::new(python)
        .arg(&worker).arg("probe").arg(input)
        .output().map_err(|e| format!("Worker эхлүүлэх боломжгүй: {e}"))?;
    if !output.status.success() {
        return Err(String::from_utf8_lossy(&output.stderr).trim().to_string());
    }
    let envelope: serde_json::Value = serde_json::from_slice(&output.stdout)
        .map_err(|e| format!("Worker JSON буруу: {e}"))?;
    if envelope.get("ok").and_then(|v| v.as_bool()) != Some(true) {
        return Err(envelope.get("error").and_then(|v| v.as_str()).unwrap_or("Media probe амжилтгүй").into());
    }
    Ok(envelope["result"].clone())
}

fn main() {
    tauri::Builder::default()
        .plugin(tauri_plugin_dialog::init())
        .invoke_handler(tauri::generate_handler![app_health, probe_media])
        .run(tauri::generate_context!())
        .expect("error while running BoroDUB desktop application");
}
