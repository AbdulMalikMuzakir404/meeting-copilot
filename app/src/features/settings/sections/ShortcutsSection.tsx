import { t } from "../../../shared/i18n";
import { Field } from "../../../shared/ui";
import { KeyField } from "../widgets/KeyField";
import type { SectionProps } from "./types";

export function ShortcutsSection({ lang, s, set }: SectionProps) {
  return (
    <>
      <Field title={t(lang, "holdKey")} desc={t(lang, "holdKeyDesc")}>
        <KeyField lang={lang} value={s.hold_key} onChange={(k) => set("hold_key", k)} />
      </Field>
      <Field title={t(lang, "shotKey")} desc={t(lang, "shotKeyDesc")}>
        <KeyField lang={lang} value={s.shot_key} onChange={(k) => set("shot_key", k)} />
      </Field>
      <div className="note">{t(lang, "keysNote")}</div>
    </>
  );
}
