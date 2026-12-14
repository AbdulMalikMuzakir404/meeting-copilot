import type { Lang } from "../../../shared/i18n";
import type { AppSettings } from "../../../shared/config";

/** Every settings section gets the draft settings and a setter for one field. */
export type SectionProps = {
  lang: Lang;
  s: AppSettings;
  set: <K extends keyof AppSettings>(key: K, value: AppSettings[K]) => void;
  update: (fn: (s: AppSettings) => AppSettings) => void;
};
