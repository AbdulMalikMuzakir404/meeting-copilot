// Settings persistence (tauri-plugin-store, settings.json in the app data folder). API keys live in the keychain.
import { load } from "@tauri-apps/plugin-store";
import { DEFAULTS, type AppSettings } from "../shared/config";

const storePromise = load("settings.json", { autoSave: true, defaults: {} });

export async function loadSettings(): Promise<AppSettings> {
  const store = await storePromise;
  const saved = (await store.get<Partial<AppSettings>>("settings")) ?? {};
  // People who used the app before onboarding existed (they already have knowledge) skip the wizard.
  const migrated = saved.onboarded === undefined && (saved.knowledge?.length ?? 0) > 0 ? { onboarded: true } : {};
  return { ...DEFAULTS, ...saved, ...migrated };
}

export async function saveSettings(s: AppSettings) {
  const store = await storePromise;
  await store.set("settings", s);
}
