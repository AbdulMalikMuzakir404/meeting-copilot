// Native capabilities provided by the Rust shell (app/src-tauri/src). Only this file and engine.ts call invoke().
import { invoke } from "@tauri-apps/api/core";
import { getCurrentWebview } from "@tauri-apps/api/webview";

export const captureScreen = () => invoke<string>("capture_screen");
/** Standalone file/folder panel (not a sheet on the small overlay window). */
export const pickPaths = (directory: boolean) => invoke<string[]>("pick_paths", { directory });
export const saveTemp = (bytes: number[], ext: string) => invoke<string>("save_temp", { bytes, ext });
export const setPrivate = (on: boolean) => invoke("set_private", { on });
/** Whether a key is saved. Keys can be written but never read back by the UI (Rust adds them to `configure`). */
export const secretStatus = (name: "anthropic" | "openai") => invoke<boolean>("secret_status", { name });
export const secretSet = (name: string, value: string) => invoke("secret_set", { name, value });

/** Let the UI show thumbnails of user files (the asset scope is otherwise the app cache only). */
export const allowPreview = (paths: string[]) => invoke("allow_preview", { paths });

export type Permissions = { screen: boolean; input: boolean; microphone: boolean; needed: boolean };
export type PermissionKind = "screen" | "input" | "microphone";
export const permissionsStatus = () => invoke<Permissions>("permissions_status");
export const requestPermission = (kind: PermissionKind) => invoke<boolean>("request_permission", { kind });
export const openPrivacySettings = (kind: PermissionKind) => invoke("open_privacy_settings", { kind });
export const restartApp = () => invoke("restart_app");

export type AppInfo = { version: string; os: string; arch: string; app_log: string };
export const appInfo = () => invoke<AppInfo>("app_info");
export const openLogsFolder = () => invoke("open_logs_folder");
/** Opens a recorded meeting's folder or one of its files (summary.md, transcript.md, …). */
export const openMeeting = (path: string) => invoke("open_meeting", { path });
export type { MeetingEvent } from "./engine";
/** Creates the user's skills folder if needed and shows it in Finder. */
export const openSkillsFolder = () => invoke("open_skills_folder");

/** Files dropped anywhere on the window. */
export const onFileDrop = (handler: (paths: string[]) => void) =>
  getCurrentWebview().onDragDropEvent((ev) => { if (ev.payload.type === "drop") handler(ev.payload.paths); });
