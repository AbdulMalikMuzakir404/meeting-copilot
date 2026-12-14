//! The Python engine process: spawn it, write commands to its stdin, forward its event lines to the UI.
use std::collections::VecDeque;
use std::io::{BufRead, BufReader, Write};
use std::sync::atomic::{AtomicBool, Ordering};
use std::time::{Duration, Instant};
use std::path::PathBuf;
use std::process::{Child, ChildStdin, Command, Stdio};
use std::sync::Mutex;
use tauri::{AppHandle, Emitter, Manager, State};

#[derive(Default)]
pub struct EngineProcess {
    child: Mutex<Option<Child>>,
    stdin: Mutex<Option<ChildStdin>>,
    shutting_down: AtomicBool,
    restarts: Mutex<VecDeque<Instant>>,
}

const MAX_RESTARTS: usize = 3;
const RESTART_WINDOW: Duration = Duration::from_secs(60);

/// Crash-loop guard: allow at most MAX_RESTARTS restarts within RESTART_WINDOW.
fn allow_restart(history: &mut VecDeque<Instant>, now: Instant) -> bool {
    while history.front().is_some_and(|t| now.duration_since(*t) > RESTART_WINDOW) {
        history.pop_front();
    }
    if history.len() >= MAX_RESTARTS {
        return false;
    }
    history.push_back(now);
    true
}

fn repo_root() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../..")
}

fn find_uv() -> String {
    let home = std::env::var("HOME").unwrap_or_default();
    [format!("{home}/.local/bin/uv"), "/opt/homebrew/bin/uv".into(), "/usr/local/bin/uv".into()]
        .into_iter()
        .find(|p| std::path::Path::new(p).exists())
        .unwrap_or_else(|| "uv".into())
}

/// How to launch the engine: from the repo with uv in development, the bundled frozen binary in release builds.
fn engine_command(app: &AppHandle) -> Result<Command, String> {
    if cfg!(debug_assertions) {
        let mut cmd = Command::new(find_uv());
        cmd.args(["run", "--quiet", "python", "-m", "engine"]).current_dir(repo_root());
        return Ok(cmd);
    }
    let dir = app.path().resource_dir().map_err(|e| e.to_string())?.join("engine");
    let exe = dir.join(if cfg!(windows) { "meeting-copilot-engine.exe" } else { "meeting-copilot-engine" });
    let mut cmd = Command::new(exe);
    cmd.current_dir(dir);
    Ok(cmd)
}

/// Starts the engine and a reader thread that emits every stdout line as the "engine" event.
pub fn start(app: &AppHandle) -> Result<(), String> {
    let mut child = engine_command(app)?
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::inherit())
        .spawn()
        .map_err(|e| format!("cannot start engine: {e}"))?;
    crate::logs::write(app, &format!("engine started (pid {})", child.id()));
    let stdout = child.stdout.take().ok_or("no engine stdout")?;
    let state = app.state::<EngineProcess>();
    *state.stdin.lock().unwrap() = child.stdin.take();
    *state.child.lock().unwrap() = Some(child);
    let handle = app.clone();
    // Test hook: MEETING_COPILOT_E2E_LOG=<file> appends every engine event so the full-app smoke test can assert on it.
    let mut e2e_log = std::env::var("MEETING_COPILOT_E2E_LOG")
        .ok()
        .and_then(|p| std::fs::OpenOptions::new().create(true).append(true).open(p).ok());
    start_e2e_input(app);
    std::thread::spawn(move || {
        for line in BufReader::new(stdout).lines().map_while(Result::ok) {
            if let Some(f) = e2e_log.as_mut() {
                let _ = writeln!(f, "{line}");
            }
            let _ = handle.emit("engine", line);
        }
        on_engine_exit(&handle);
    });
    Ok(())
}

/// Test hook: MEETING_COPILOT_E2E_INPUT=<file> forwards each line appended to that file to the engine, so the
/// full-app smoke test can press Record/Stop. Unset in normal use.
fn start_e2e_input(app: &AppHandle) {
    if !cfg!(debug_assertions) {
        return; // test hook: never in release builds
    }
    static STARTED: std::sync::Once = std::sync::Once::new();
    let Ok(path) = std::env::var("MEETING_COPILOT_E2E_INPUT") else { return };
    let handle = app.clone();
    STARTED.call_once(move || {
        std::thread::spawn(move || {
            let mut done = 0;
            loop {
                std::thread::sleep(Duration::from_millis(200));
                let text = std::fs::read_to_string(&path).unwrap_or_default();
                for line in text.lines().skip(done) {
                    let state = handle.state::<EngineProcess>();
                    if let Some(stdin) = state.stdin.lock().unwrap().as_mut() {
                        let _ = writeln!(stdin, "{line}").and_then(|_| stdin.flush());
                    }
                    done += 1;
                }
            }
        });
    });
}

/// The engine's output ended: if we did not ask it to stop, it crashed → restart it (with a crash-loop guard).
fn on_engine_exit(app: &AppHandle) {
    let state = app.state::<EngineProcess>();
    if state.shutting_down.load(Ordering::SeqCst) {
        return;
    }
    let code = state.child.lock().unwrap().as_mut().and_then(|c| c.wait().ok()).map(|s| s.to_string());
    crate::logs::write(app, &format!("engine exited unexpectedly ({})", code.unwrap_or_default()));
    let allowed = allow_restart(&mut state.restarts.lock().unwrap(), Instant::now());
    if !allowed {
        crate::logs::write(app, "engine keeps crashing; not restarting");
        let _ = app.emit("engine", r#"{"event":"status","state":"error","text":"The engine keeps stopping. Open Settings → General → Copy diagnostics and report it."}"#);
        return;
    }
    std::thread::sleep(Duration::from_secs(1));
    match start(app) {
        Ok(()) => { let _ = app.emit("engine", r#"{"event":"engine_restarted"}"#); }
        Err(e) => {
            crate::logs::write(app, &format!("engine restart failed: {e}"));
            let _ = app.emit("engine", r#"{"event":"status","state":"error","text":"The engine could not be restarted. Restart the app."}"#);
        }
    }
}

/// Asks the engine to shut down (it stops its capture helper), then makes sure the process is gone.
pub fn stop(app: &AppHandle) {
    let state = app.state::<EngineProcess>();
    state.shutting_down.store(true, Ordering::SeqCst);
    crate::logs::write(app, "app exit: stopping engine");
    if let Some(stdin) = state.stdin.lock().unwrap().as_mut() {
        let _ = writeln!(stdin, r#"{{"cmd":"shutdown"}}"#);
    }
    if let Some(mut child) = state.child.lock().unwrap().take() {
        std::thread::sleep(std::time::Duration::from_millis(300));
        let _ = child.kill();
    }
}

/// One JSON command line from the UI to the engine.
#[tauri::command]
pub fn engine_send(state: State<EngineProcess>, line: String) -> Result<(), String> {
    let line = with_keys(&line, crate::secrets::read);
    let mut guard = state.stdin.lock().unwrap();
    let stdin = guard.as_mut().ok_or("engine not running")?;
    writeln!(stdin, "{line}").and_then(|_| stdin.flush()).map_err(|e| e.to_string())
}

/// `configure` gets the API keys from the keychain here, so they never pass through the web view.
/// Any keys the web view put in the line are replaced.
fn with_keys(line: &str, read: impl Fn(&str) -> Result<Option<String>, String>) -> String {
    let Ok(mut msg) = serde_json::from_str::<serde_json::Value>(line) else { return line.to_string() };
    if msg.get("cmd").and_then(|c| c.as_str()) != Some("configure") {
        return line.to_string();
    }
    let mut keys = serde_json::Map::new();
    let mut errors = vec![];
    for n in crate::secrets::NAMES {
        match read(n) {
            Ok(k) => { keys.insert(n.to_string(), k.unwrap_or_default().into()); }
            Err(e) => errors.push(format!("{n}: {e}")),  // e.g. keychain locked or access denied: tell the user
        }
    }
    msg["keys"] = keys.into();
    if !errors.is_empty() {
        msg["keychain_error"] = errors.join("; ").into();
    }
    msg.to_string()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn configure_gets_keys_from_the_keychain_not_the_web_view() {
        let read = |n: &str| Ok((n == "anthropic").then(|| "sk-real".to_string()));
        let out: serde_json::Value =
            serde_json::from_str(&with_keys(r#"{"cmd":"configure","settings":{},"keys":{"anthropic":"fake"}}"#, read)).unwrap();
        assert_eq!(out["keys"]["anthropic"], "sk-real");
        assert_eq!(out["keys"]["openai"], "");
        assert_eq!(with_keys(r#"{"cmd":"ask","text":"hi"}"#, read), r#"{"cmd":"ask","text":"hi"}"#);
        assert_eq!(with_keys("not json", read), "not json");
        let locked = |_: &str| Err::<Option<String>, String>("keychain locked".into());
        let out: serde_json::Value = serde_json::from_str(&with_keys(r#"{"cmd":"configure"}"#, locked)).unwrap();
        assert!(out["keychain_error"].as_str().unwrap().contains("keychain locked"));
    }

    #[test]
    fn crash_loop_guard_allows_three_restarts_per_minute() {
        let mut h = VecDeque::new();
        let t0 = Instant::now();
        assert!(allow_restart(&mut h, t0));
        assert!(allow_restart(&mut h, t0 + Duration::from_secs(1)));
        assert!(allow_restart(&mut h, t0 + Duration::from_secs(2)));
        assert!(!allow_restart(&mut h, t0 + Duration::from_secs(3)));
        assert!(allow_restart(&mut h, t0 + Duration::from_secs(62)), "old restarts expire");
    }
}
