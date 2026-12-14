import { FileText, Film, Folder, Image as ImageIcon } from "lucide-react";

export function KindIcon({ kind, size = 14 }: { kind: string; size?: number }) {
  if (kind === "image") return <ImageIcon size={size} />;
  if (kind === "video") return <Film size={size} />;
  if (kind === "folder") return <Folder size={size} />;
  return <FileText size={size} />;
}
