import { useEffect, useState } from "react";
import { Check } from "lucide-react";
import { secretGet, secretSet } from "../../../services/native";
import { t, type Lang } from "../../../shared/i18n";

/** API key input that writes straight to the OS keychain (never to settings.json). */
export function ApiKeyField({ lang, name }: { lang: Lang; name: "anthropic" | "openai" }) {
  const [value, setValue] = useState("");
  const [saved, setSaved] = useState(false);
  const [shown, setShown] = useState(false);
  useEffect(() => { secretGet(name).then((v) => setSaved(!!v)).catch(() => {}); }, [name]);
  const commit = async () => { if (value) { await secretSet(name, value); setSaved(true); setValue(""); } };
  return (
    <div className="api-key">
      <input className="input" type={shown ? "text" : "password"} value={value} placeholder={t(lang, "keyPlaceholder")}
             onChange={(e) => setValue(e.target.value)} onBlur={commit} onKeyDown={(e) => e.key === "Enter" && commit()} />
      <button className="btn ghost" onClick={() => setShown(!shown)}>{t(lang, shown ? "hide" : "show")}</button>
      {saved && <span className="ok"><Check size={13} /> {t(lang, "keySaved")}</span>}
    </div>
  );
}
