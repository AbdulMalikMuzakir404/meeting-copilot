// Native capabilities provided by the Rust shell (app/src-tauri/src). Only this file and engine.ts call invoke().
import { invoke } from "@tauri-apps/api/core";
import { getCurrentWebview } from "@tauri-apps/api/webview";

export const captureScreen = () => invoke<string>("capture_screen");
/** Standalone file/folder panel (not a sheet on the small overlay window). */
export const pickPaths = (directory: boolean) => invoke<string[]>("pick_paths", { directory });
export const saveTemp = (bytes: number[], ext: string) => invoke<string>("save_temp", { bytes, ext });
export const setPrivate = (on: boolean) => invoke("set_private", { on });
export const secretGet = (name: string) => invoke<string | null>("secret_get", { name });
export const secretSet = (name: string, value: string) => invoke("secret_set", { name, value });

/** Files dropped anywhere on the window. */
export const onFileDrop = (handler: (paths: string[]) => void) =>
  getCurrentWebview().onDragDropEvent((ev) => { if (ev.payload.type === "drop") handler(ev.payload.paths); });
