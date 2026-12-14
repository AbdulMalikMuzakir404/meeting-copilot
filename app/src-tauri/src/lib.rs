//! Meeting Copilot desktop shell. Wiring only; each module owns one job:
//!   engine   the Python engine process (commands in, events out)
//!   window   overlay level, placement, private mode
//!   screen   screenshots          dialog   file/folder picker
//!   secrets  OS keychain          files    cache files (pasted images), previews
//!   permissions  macOS privacy permissions     logs  app log + diagnostics
mod dialog;
mod engine;
mod files;
mod logs;
mod permissions;
mod screen;
mod secrets;
mod window;

use tauri::RunEvent;

use tauri::Manager;

#[cfg_attr(mobile, tauri::mobile_entry_point)]

pub fn run() {
    tauri::Builder::default()
        // one app at a time: a second launch just brings the running window forward (two engines would fight
        // over the hold key and the same meeting folder)
        .plugin(tauri_plugin_single_instance::init(|app, _args, _cwd| {
            if let Some(w) = app.get_webview_window("main") {
                let _ = w.show();
                let _ = w.set_focus();
            }
        }))
        .plugin(tauri_plugin_opener::init())
        .plugin(tauri_plugin_store::Builder::new().build())
        .plugin(tauri_plugin_dialog::init())
        .manage(engine::EngineProcess::default())
        .setup(|app| {
            window::setup(app);
            files::clear_old_captures(app.handle());
            if let Err(e) = engine::start(app.handle()) {
                logs::write(app.handle(), &format!("engine could not start: {e}"));  // the UI reports it on its first send
            }
            Ok(())
        })
        .invoke_handler(tauri::generate_handler![
            engine::engine_send,
            screen::capture_screen,
            dialog::pick_paths,
            files::save_temp,
            files::allow_preview,
            files::open_meeting,
            permissions::permissions_status,
            permissions::request_permission,
            permissions::open_privacy_settings,
            permissions::restart_app,
            logs::app_info,
            logs::open_logs_folder,
            logs::open_skills_folder,
            window::set_private,
            secrets::secret_status,
            secrets::secret_set,
        ])
        .build(tauri::generate_context!())
        .expect("error while building Meeting Copilot")
        .run(|app, event| {
            if let RunEvent::Exit = event {
                engine::stop(app);
            }
        });
}
