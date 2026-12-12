#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

#[tauri::command]
fn app_health() -> serde_json::Value {
    serde_json::json!({
        "application": "BoroDUB",
        "version": env!("CARGO_PKG_VERSION"),
        "status": "desktop-shell-ready",
        "ai_runtime": "not-connected"
    })
}

fn main() {
    tauri::Builder::default()
        .plugin(tauri_plugin_dialog::init())
        .invoke_handler(tauri::generate_handler![app_health])
        .run(tauri::generate_context!())
        .expect("error while running BoroDUB desktop application");
}
