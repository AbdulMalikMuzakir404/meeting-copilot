//! macOS privacy permissions the app needs: Screen & System Audio Recording (hear the meeting, screenshots),
//! Input Monitoring (global hold key) and Microphone (your own voice when a meeting is recorded).
//! Other platforms need none, so they report everything as granted.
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

#[cfg(target_os = "macos")]
mod microphone {
    //! AVCaptureDevice authorization for audio ("soun" = AVMediaTypeAudio).
    use objc2::msg_send;
    use objc2::runtime::{AnyClass, Bool};
    use objc2_foundation::NSString;

    #[link(name = "AVFoundation", kind = "framework")]
    unsafe extern "C" {}

    fn device_class() -> Option<&'static AnyClass> {
        AnyClass::get(c"AVCaptureDevice")
    }

    /// 0 not determined, 1 restricted, 2 denied, 3 authorized.
    pub fn status() -> isize {
        let Some(cls) = device_class() else { return 0 };
        let media = NSString::from_str("soun");
        // SAFETY: documented class method taking an NSString media type, returning NSInteger.
        unsafe { msg_send![cls, authorizationStatusForMediaType: &*media] }
    }

    /// Shows the system prompt the first time; afterwards only System Settings can change it.
    pub fn request() {
        let Some(cls) = device_class() else { return };
        let media = NSString::from_str("soun");
        let done = block2::RcBlock::new(|_granted: Bool| {});
        // SAFETY: documented class method; the block is retained by AVFoundation until it is called.
        unsafe {
            let _: () = msg_send![cls, requestAccessForMediaType: &*media, completionHandler: &*done];
        }
    }
}

#[derive(Serialize)]
pub struct Permissions {
    screen: bool,
    input: bool,
    microphone: bool,
    needed: bool, // false where the OS has no such permissions
}

#[tauri::command]
pub fn permissions_status() -> Permissions {
    #[cfg(target_os = "macos")]
    // SAFETY: plain CoreGraphics queries without arguments.
    unsafe {
        Permissions {
            screen: CGPreflightScreenCaptureAccess(),
            input: CGPreflightListenEventAccess(),
            microphone: microphone::status() == 3,
            needed: true,
        }
    }
    #[cfg(not(target_os = "macos"))]
    Permissions { screen: true, input: true, microphone: true, needed: false }
}

/// Shows the system prompt (only the first time macOS asks; afterwards the user must use System Settings).
#[tauri::command]
pub fn request_permission(kind: String) -> bool {
    #[cfg(target_os = "macos")]
    // SAFETY: plain CoreGraphics calls without arguments.
    unsafe {
        return match kind.as_str() {
            "screen" => CGRequestScreenCaptureAccess(),
            "microphone" => {
                microphone::request();
                microphone::status() == 3
            }
            _ => CGRequestListenEventAccess(),
        };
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
    let pane = match kind.as_str() {
        "screen" => "Privacy_ScreenCapture",
        "microphone" => "Privacy_Microphone",
        _ => "Privacy_ListenEvent",
    };
    let url = format!("x-apple.systempreferences:com.apple.preference.security?{pane}");
    app.opener().open_url(url, None::<&str>).map_err(|e| e.to_string())
}

/// Screen-recording access only takes effect after a relaunch.
#[tauri::command]
pub fn restart_app(app: AppHandle) {
    app.restart();
}
