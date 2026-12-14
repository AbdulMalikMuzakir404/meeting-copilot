//! Files the app writes into its cache folder (pasted images, screenshots).
use std::path::{Path, PathBuf};

/// Largest paste accepted from the web view.
const MAX_PASTE_BYTES: usize = 25 * 1024 * 1024;
/// Files the UI may show as thumbnails (images and videos only — never documents, keys or configs).
const PREVIEW_EXT: [&str; 11] = ["png", "jpg", "jpeg", "webp", "gif", "heic", "mp4", "mov", "m4v", "webm", "mkv"];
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

/// Screenshots and pastes are only needed during one session: start each launch with empty folders,
/// so meeting screenshots do not pile up on disk.
pub fn clear_old_captures(app: &AppHandle) {
    if let Ok(cache) = app.path().app_cache_dir() {
        for folder in ["shots", "pasted"] {
            let _ = std::fs::remove_dir_all(cache.join(folder));
        }
    }
}

/// Saves bytes pasted into the composer (e.g. an image from the clipboard) and returns the file path.
#[tauri::command]
pub fn save_temp(app: AppHandle, bytes: Vec<u8>, ext: String) -> Result<String, String> {
    if bytes.len() > MAX_PASTE_BYTES {
        return Err(format!("pasted data is too large ({} MB)", bytes.len() / 1_000_000));
    }
    let path = cache_path(&app, "pasted", "pasted", &sanitize_ext(&ext))?;
    std::fs::write(&path, bytes).map_err(|e| e.to_string())?;
    Ok(path.to_string_lossy().into_owned())
}

/// Lets the UI show thumbnails of files the user picked or dropped (the asset scope is otherwise the app cache only).
#[tauri::command]
pub fn allow_preview(app: AppHandle, paths: Vec<String>) {
    for p in paths.iter().map(Path::new).filter(|p| previewable(p)) {
        let _ = app.asset_protocol_scope().allow_file(p);
    }
}

fn previewable(p: &Path) -> bool {
    let ext = p.extension().and_then(|e| e.to_str()).unwrap_or("").to_lowercase();
    PREVIEW_EXT.contains(&ext.as_str()) && p.is_file()
}

#[cfg(test)]
mod tests {
    use super::{previewable, sanitize_ext};
    use std::path::Path;

    #[test]
    fn only_existing_images_and_videos_can_be_previewed() {
        let dir = std::env::temp_dir().join(format!("mc-preview-{}", std::process::id()));
        std::fs::create_dir_all(&dir).unwrap();
        let img = dir.join("a.PNG");
        std::fs::write(&img, b"x").unwrap();
        assert!(previewable(&img));
        assert!(!previewable(&dir.join("missing.png")));
        assert!(!previewable(Path::new("/etc/passwd")));
        assert!(!previewable(&dir.join("..").join("id_rsa")));
        let fake_dir = dir.join("folder.png");
        std::fs::create_dir_all(&fake_dir).unwrap();
        assert!(!previewable(&fake_dir), "a folder named like an image");
        std::fs::remove_dir_all(&dir).unwrap();
    }

    #[test]
    fn sanitize_ext_keeps_short_alphanumeric_only() {
        assert_eq!(sanitize_ext("png"), "png");
        assert_eq!(sanitize_ext("JPEG"), "jpeg");
        assert_eq!(sanitize_ext("../../etc/passwd"), "etcpa");
        assert_eq!(sanitize_ext(""), "bin");
        assert_eq!(sanitize_ext("svg+xml"), "svgxm");
    }
}
