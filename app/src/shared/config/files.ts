// File helpers for attachment chips and knowledge rows.
export type FileKind = "image" | "video" | "file" | "folder";

export const fileKind = (path: string): FileKind => {
  if (!/\.[a-z0-9]+$/i.test(path)) return "folder";
  const ext = path.split(".").pop()!.toLowerCase();
  if (["png", "jpg", "jpeg", "webp", "gif"].includes(ext)) return "image";
  if (["mp4", "mov", "m4v", "webm", "mkv", "avi"].includes(ext)) return "video";
  return "file";
};
export const baseName = (path: string) => path.split(/[\\/]/).pop() ?? path;
export const dirName = (path: string) => path.split(/[\\/]/).slice(0, -1).join("/");
