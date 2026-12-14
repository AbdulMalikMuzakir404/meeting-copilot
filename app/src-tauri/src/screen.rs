//! Screenshots of the primary display, taken without the overlay in the picture.
use tauri::{AppHandle, WebviewWindow};

use crate::files::cache_path;

const MAX_WIDTH: u32 = 1600; // the model does not need more, and it keeps requests small

#[tauri::command]
pub async fn capture_screen(app: AppHandle, window: WebviewWindow) -> Result<String, String> {
    window.hide().map_err(|e| e.to_string())?;
    std::thread::sleep(std::time::Duration::from_millis(250)); // let the window manager remove it
    let shot = (|| -> Result<String, String> {
        let monitors = xcap::Monitor::all().map_err(|e| e.to_string())?;
        let monitor = monitors.iter().find(|m| m.is_primary().unwrap_or(false)).or(monitors.first()).ok_or("no display")?;
        let image = monitor.capture_image().map_err(|e| e.to_string())?;
        let image = if image.width() > MAX_WIDTH {
            let h = image.height() * MAX_WIDTH / image.width();
            xcap::image::imageops::resize(&image, MAX_WIDTH, h, xcap::image::imageops::FilterType::Triangle)
        } else {
            image
        };
        let path = cache_path(&app, "shots", "shot", "png")?;
        image.save(&path).map_err(|e| e.to_string())?;
        Ok(path.to_string_lossy().into_owned())
    })();
    window.show().map_err(|e| e.to_string())?;
    shot
}
