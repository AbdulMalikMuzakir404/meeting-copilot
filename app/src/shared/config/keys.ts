// Hold/screenshot keys: macOS virtual keycodes of modifier keys, and the browser name of the same physical key.
export const KEYS: Record<number, { label: string; code: string }> = {
  61: { label: "Right ⌥ Option", code: "AltRight" },
  58: { label: "Left ⌥ Option", code: "AltLeft" },
  54: { label: "Right ⌘ Command", code: "MetaRight" },
  62: { label: "Right ⌃ Control", code: "ControlRight" },
  60: { label: "Right ⇧ Shift", code: "ShiftRight" },
};
export const keyLabel = (k: number) => KEYS[k]?.label ?? `Key ${k}`;
export const keyFromCode = (code: string) =>
  Number(Object.entries(KEYS).find(([, v]) => v.code === code)?.[0]) || null;
