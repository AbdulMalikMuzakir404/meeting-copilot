import { Lock } from "lucide-react";
import { t, type Lang } from "../../../shared/i18n";

export function WelcomeStep({ lang }: { lang: Lang }) {
  return (
    <>
      <img className="ob-logo" src="/icon.png" alt="" />
      <p className="ob-lead">{t(lang, "obWelcomeBody")}</p>
      <div className="note ob-privacy"><Lock size={14} /> {t(lang, "obPrivacy")}</div>
    </>
  );
}
