//! File/folder picker as a standalone panel (a sheet on the small overlay window gets squeezed and cut off).
use tauri::{AppHandle, WebviewWindow};
use tauri_plugin_dialog::DialogExt;

use crate::window::set_floating;

#[tauri::command]
pub async fn pick_paths(app: AppHandle, window: WebviewWindow, directory: bool) -> Result<Vec<String>, String> {
    set_floating(&window, false); // the overlay must not cover the panel
    let dialog = app.dialog().file().set_title(if directory { "Add folders" } else { "Add files" });
    let picked = if directory { dialog.blocking_pick_folders() } else { dialog.blocking_pick_files() };
    set_floating(&window, true);
    let _ = window.set_focus();
    Ok(picked
        .unwrap_or_default()
        .into_iter()
        .filter_map(|p| p.into_path().ok())
        .map(|p| p.to_string_lossy().into_owned())
        .collect())
}
