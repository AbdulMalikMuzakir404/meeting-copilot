//! The overlay window: floating above other apps (also full-screen meeting apps on macOS), placed on the
//! display the user is working on, and optionally hidden from screen sharing.
use tauri::{App, AppHandle, Manager, WebviewWindow};

/// Called once at startup.
pub fn setup(app: &mut App) {
    #[cfg(target_os = "macos")]
    // An accessory app (no Dock icon) is what lets the overlay sit above full-screen meeting apps.
    app.set_activation_policy(tauri::ActivationPolicy::Accessory);
    if let Some(w) = app.get_webview_window("main") {
        set_floating(&w, true);
        place_on_cursor_display(app.handle(), &w);
    }
}

/// floating=true: above other apps (and full-screen Spaces on macOS); false: a normal window (e.g. while a file
/// panel is open, so the overlay can never cover it).
pub fn set_floating(window: &WebviewWindow, floating: bool) {
    let _ = window.set_always_on_top(floating);
    #[cfg(target_os = "macos")]
    macos_level(window, floating);
}

#[cfg(target_os = "macos")]
fn macos_level(window: &WebviewWindow, floating: bool) {
    use objc2_app_kit::{NSNormalWindowLevel, NSStatusWindowLevel, NSWindow, NSWindowCollectionBehavior};
    let Ok(ptr) = window.ns_window() else { return };
    let ptr = ptr as usize;
    let _ = window.run_on_main_thread(move || {
        // SAFETY: the pointer is this window's live NSWindow and AppKit is only touched on the main thread.
        let ns: &NSWindow = unsafe { &*(ptr as *const NSWindow) };
        ns.setCollectionBehavior(
            ns.collectionBehavior()
                | NSWindowCollectionBehavior::CanJoinAllSpaces
                | NSWindowCollectionBehavior::FullScreenAuxiliary,
        );
        ns.setLevel(if floating { NSStatusWindowLevel } else { NSNormalWindowLevel });
    });
}

/// Open the overlay at the top-right of the display the mouse is on (people often work on an external monitor).
fn place_on_cursor_display(app: &AppHandle, window: &WebviewWindow) {
    let (Ok(cursor), Ok(monitors)) = (app.cursor_position(), app.available_monitors()) else { return };
    let hit = monitors.iter().find(|m| {
        let (p, s) = (m.position(), m.size());
        cursor.x >= p.x as f64 && cursor.x < (p.x + s.width as i32) as f64
            && cursor.y >= p.y as f64 && cursor.y < (p.y + s.height as i32) as f64
    });
    if let (Some(m), Ok(size)) = (hit, window.outer_size()) {
        let margin = (24.0 * m.scale_factor()) as i32;
        let x = m.position().x + m.size().width as i32 - size.width as i32 - margin;
        let y = m.position().y + margin * 2;
        let _ = window.set_position(tauri::PhysicalPosition::new(x, y));
    }
}

/// Private overlay: exclude this window from screen sharing / recording (OS content protection).
#[tauri::command]
pub fn set_private(window: WebviewWindow, on: bool) -> Result<(), String> {
    window.set_content_protected(on).map_err(|e| e.to_string())
}
