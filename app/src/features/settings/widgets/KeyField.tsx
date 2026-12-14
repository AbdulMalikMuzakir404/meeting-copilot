import { useEffect, useState } from "react";
import { Keyboard } from "lucide-react";
import { t, type Lang } from "../../../shared/i18n";
import { KEYS, keyFromCode, keyLabel } from "../../../shared/config";
import { Select } from "../../../shared/ui";

/** Pick a hold key from a list, or record it by pressing it. */
export function KeyField({ lang, value, onChange }: { lang: Lang; value: number; onChange: (k: number) => void }) {
  const [listening, setListening] = useState(false);
  useEffect(() => {
    if (!listening) return;
    const onKey = (e: KeyboardEvent) => {
      e.preventDefault();
      const k = keyFromCode(e.code);
      if (k) { onChange(k); setListening(false); }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [listening, onChange]);
  return (
    <div className="key-field">
      {listening
        ? <span className="keycap listening">{t(lang, "pressKey")}</span>
        : <Select ariaLabel={keyLabel(value)} value={String(value)} onChange={(v) => onChange(Number(v))}
                  options={Object.entries(KEYS).map(([code, k]) => ({ value: code, label: k.label }))} />}
      <button className="btn ghost" onClick={() => setListening(!listening)}>
        <Keyboard size={14} /> {listening ? t(lang, "discard") : t(lang, "recordKey")}
      </button>
    </div>
  );
}
