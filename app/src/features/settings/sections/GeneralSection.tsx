import { t } from "../../../shared/i18n";
import { Field, Segmented, Switch } from "../../../shared/ui";
import type { SectionProps } from "./types";

export function GeneralSection({ lang, s, set }: SectionProps) {
  return (
    <>
      <Field title={t(lang, "appLanguage")} desc={t(lang, "appLanguageDesc")}>
        <Segmented value={s.ui_language} onChange={(v) => set("ui_language", v)}
                   options={[{ value: "en", label: "English" }, { value: "id", label: "Bahasa Indonesia" }]} />
      </Field>
      <Field title={t(lang, "privateOverlay")} desc={t(lang, "privateOverlayDesc")}
             aside={<Switch checked={s.private_overlay} onChange={(v) => set("private_overlay", v)} label={t(lang, "privateOverlay")} />}>
        <div className="note">{t(lang, "privateOverlayNote")}</div>
      </Field>
    </>
  );
}
