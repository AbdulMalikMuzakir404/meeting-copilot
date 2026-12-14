//! API keys in the OS keychain (macOS Keychain / Windows Credential Manager), never in settings files.
//! The web view can store a key and ask whether one is saved, but never read it back: the Rust shell adds
//! the keys to the engine's `configure` command itself (see engine.rs).
const SERVICE: &str = "Meeting Copilot";
pub const NAMES: [&str; 2] = ["anthropic", "openai"];

fn check(name: &str) -> Result<(), String> {
    if NAMES.contains(&name) { Ok(()) } else { Err(format!("unknown key name {name:?}")) }
}

/// The stored key, for the Rust side only. Ok(None) = no key saved; Err = the keychain could not be read.
pub fn read(name: &str) -> Result<Option<String>, String> {
    match keyring::Entry::new(SERVICE, name).and_then(|e| e.get_password()) {
        Ok(v) => Ok(Some(v)),
        Err(keyring::Error::NoEntry) => Ok(None),
        Err(e) => Err(e.to_string()),
    }
}

#[tauri::command]
pub fn secret_status(name: String) -> Result<bool, String> {
    check(&name)?;
    Ok(read(&name)?.is_some_and(|k| !k.is_empty()))
}

/// An empty value deletes the key.
#[tauri::command]
pub fn secret_set(name: String, value: String) -> Result<(), String> {
    check(&name)?;
    let entry = keyring::Entry::new(SERVICE, &name).map_err(|e| e.to_string())?;
    if value.is_empty() {
        match entry.delete_credential() {
            Ok(()) | Err(keyring::Error::NoEntry) => Ok(()),
            Err(e) => Err(e.to_string()),
        }
    } else {
        entry.set_password(value.trim()).map_err(|e| e.to_string())
    }
}
