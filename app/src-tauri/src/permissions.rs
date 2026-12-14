//! macOS privacy permissions the app needs: Screen & System Audio Recording (hear the meeting, screenshots) and
//! Input Monitoring (global hold key). Other platforms need none, so they report everything as granted.
use serde::Serialize;
use tauri::AppHandle;
use tauri_plugin_opener::OpenerExt;

#[cfg(target_os = "macos")]
#[link(name = "CoreGraphics", kind = "framework")]
unsafe extern "C" {
    fn CGPreflightScreenCaptureAccess() -> bool;
    fn CGRequestScreenCaptureAccess() -> bool;
    fn CGPreflightListenEventAccess() -> bool;
    fn CGRequestListenEventAccess() -> bool;
}

#[derive(Serialize)]
pub struct Permissions {
    screen: bool,
    input: bool,
    needed: bool, // false where the OS has no such permissions
}

#[tauri::command]
pub fn permissions_status() -> Permissions {
    #[cfg(target_os = "macos")]
    // SAFETY: plain CoreGraphics queries without arguments.
    unsafe {
        Permissions { screen: CGPreflightScreenCaptureAccess(), input: CGPreflightListenEventAccess(), needed: true }
    }
    #[cfg(not(target_os = "macos"))]
    Permissions { screen: true, input: true, needed: false }
}

/// Shows the system prompt (only the first time macOS asks; afterwards the user must use System Settings).
#[tauri::command]
pub fn request_permission(kind: String) -> bool {
    #[cfg(target_os = "macos")]
    // SAFETY: plain CoreGraphics calls without arguments.
    unsafe {
        return if kind == "screen" { CGRequestScreenCaptureAccess() } else { CGRequestListenEventAccess() };
    }
    #[cfg(not(target_os = "macos"))]
    {
        let _ = kind;
        true
    }
}

/// Opens System Settings at the right Privacy pane.
#[tauri::command]
pub fn open_privacy_settings(app: AppHandle, kind: String) -> Result<(), String> {
    let pane = if kind == "screen" { "Privacy_ScreenCapture" } else { "Privacy_ListenEvent" };
    let url = format!("x-apple.systempreferences:com.apple.preference.security?{pane}");
    app.opener().open_url(url, None::<&str>).map_err(|e| e.to_string())
}

/// Screen-recording access only takes effect after a relaunch.
#[tauri::command]
pub fn restart_app(app: AppHandle) {
    app.restart();
}
