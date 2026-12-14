//! App log + diagnostics. Logs live next to the engine's (the same folder on every OS), never with user content.
use serde::Serialize;
use std::io::Write;
use std::path::PathBuf;
use tauri::{AppHandle, Manager};
use tauri_plugin_opener::OpenerExt;

/// `<local data>/Meeting Copilot/logs` — matches the engine's platformdirs location.
pub fn log_dir(app: &AppHandle) -> Option<PathBuf> {
    app.path().local_data_dir().ok().map(|d| d.join("Meeting Copilot").join("logs"))
}

/// Appends one timestamped line to app.log (best effort).
pub fn write(app: &AppHandle, line: &str) {
    let Some(dir) = log_dir(app) else { return };
    let _ = std::fs::create_dir_all(&dir);
    if let Ok(mut f) = std::fs::OpenOptions::new().create(true).append(true).open(dir.join("app.log")) {
        let secs = std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).map(|d| d.as_secs()).unwrap_or(0);
        let _ = writeln!(f, "{secs} {line}");
    }
}

fn tail(path: PathBuf, lines: usize) -> String {
    let text = std::fs::read_to_string(path).unwrap_or_default();
    let all: Vec<&str> = text.lines().collect();
    all[all.len().saturating_sub(lines)..].join("\n")
}

#[derive(Serialize)]
pub struct AppInfo {
    version: String,
    os: String,
    arch: String,
    app_log: String,
}

/// Version, platform and the end of app.log, for "Copy diagnostics".
#[tauri::command]
pub fn app_info(app: AppHandle) -> AppInfo {
    AppInfo {
        version: app.package_info().version.to_string(),
        os: std::env::consts::OS.into(),
        arch: std::env::consts::ARCH.into(),
        app_log: log_dir(&app).map(|d| tail(d.join("app.log"), 60)).unwrap_or_default(),
    }
}

/// The user's own Agent Skills live here (matches the engine's default `skills_dir`).
#[tauri::command]
pub fn open_skills_folder(app: AppHandle) -> Result<(), String> {
    let dir = app.path().document_dir().map_err(|e| e.to_string())?.join("Meeting Copilot").join("skills");
    std::fs::create_dir_all(&dir).map_err(|e| e.to_string())?;
    app.opener().open_path(dir.to_string_lossy(), None::<&str>).map_err(|e| e.to_string())
}

#[tauri::command]
pub fn open_logs_folder(app: AppHandle) -> Result<(), String> {
    let dir = log_dir(&app).ok_or("no log folder")?;
    std::fs::create_dir_all(&dir).map_err(|e| e.to_string())?;
    app.opener().open_path(dir.to_string_lossy(), None::<&str>).map_err(|e| e.to_string())
}
