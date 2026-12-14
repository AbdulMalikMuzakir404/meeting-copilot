//! Files the app writes into its cache folder (pasted images, screenshots).
use std::path::PathBuf;
use tauri::{AppHandle, Manager};

/// Keep only a short alphanumeric extension (the value comes from the web view).
pub fn sanitize_ext(ext: &str) -> String {
    let e: String = ext.chars().filter(|c| c.is_ascii_alphanumeric()).take(5).collect::<String>().to_lowercase();
    if e.is_empty() { "bin".into() } else { e }
}

/// A new, timestamped path inside the app cache: <cache>/<folder>/<prefix>-<millis>.<ext>
pub fn cache_path(app: &AppHandle, folder: &str, prefix: &str, ext: &str) -> Result<PathBuf, String> {
    let dir = app.path().app_cache_dir().map_err(|e| e.to_string())?.join(folder);
    std::fs::create_dir_all(&dir).map_err(|e| e.to_string())?;
    let stamp = std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_millis();
    Ok(dir.join(format!("{prefix}-{stamp}.{ext}")))
}

/// Saves bytes pasted into the composer (e.g. an image from the clipboard) and returns the file path.
#[tauri::command]
pub fn save_temp(app: AppHandle, bytes: Vec<u8>, ext: String) -> Result<String, String> {
    let path = cache_path(&app, "pasted", "pasted", &sanitize_ext(&ext))?;
    std::fs::write(&path, bytes).map_err(|e| e.to_string())?;
    Ok(path.to_string_lossy().into_owned())
}

/// Lets the UI show thumbnails of files the user picked or dropped (the asset scope is otherwise the app cache only).
#[tauri::command]
pub fn allow_preview(app: AppHandle, paths: Vec<String>) {
    for p in paths {
        let _ = app.asset_protocol_scope().allow_file(p);
    }
}

#[cfg(test)]
mod tests {
    use super::sanitize_ext;

    #[test]
    fn sanitize_ext_keeps_short_alphanumeric_only() {
        assert_eq!(sanitize_ext("png"), "png");
        assert_eq!(sanitize_ext("JPEG"), "jpeg");
        assert_eq!(sanitize_ext("../../etc/passwd"), "etcpa");
        assert_eq!(sanitize_ext(""), "bin");
        assert_eq!(sanitize_ext("svg+xml"), "svgxm");
    }
}
