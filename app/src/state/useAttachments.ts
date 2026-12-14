// Files attached to the next typed prompt (picked, dropped or pasted).
import { useCallback, useState } from "react";
import { allowPreview, saveTemp } from "../services/native";

export function useAttachments() {
  const [files, setFiles] = useState<string[]>([]);
  const add = useCallback(async (paths: string[]) => {
    await allowPreview(paths).catch(() => {});  // thumbnails need the file in the asset scope first
    setFiles((f) => [...new Set([...f, ...paths])]);
  }, []);
  const remove = useCallback((path: string) => setFiles((f) => f.filter((x) => x !== path)), []);
  const clear = useCallback(() => setFiles([]), []);
  /** An image pasted from the clipboard is saved to the app cache, then attached like any file. */
  const paste = useCallback(async (blob: Blob) => {
    const bytes = Array.from(new Uint8Array(await blob.arrayBuffer()));
    add([await saveTemp(bytes, blob.type.split("/")[1] || "png")]);
  }, [add]);
  return { files, add, remove, clear, paste };
}

export type Attachments = ReturnType<typeof useAttachments>;
