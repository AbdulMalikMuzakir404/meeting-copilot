import { t } from "../../../shared/i18n";
import { LANGUAGES } from "../../../shared/config";
import { Field, Select } from "../../../shared/ui";
import type { SectionProps } from "./types";

const languageOptions = Object.entries(LANGUAGES).map(([value, label]) => ({ value, label }));

export function LanguagesSection({ lang, s, set }: SectionProps) {
  return (
    <>
      <Field title={t(lang, "meetingLanguage")} desc={t(lang, "meetingLanguageDesc")}>
        <Select value={s.meeting_language} onChange={(v) => set("meeting_language", v)}
                ariaLabel={t(lang, "meetingLanguage")} searchPlaceholder={t(lang, "searchLanguages")}
                options={[{ value: "auto", label: t(lang, "autoDetect") }, ...languageOptions]} />
      </Field>
      <Field title={t(lang, "answerLanguage")} desc={t(lang, "answerLanguageDesc")}>
        <Select value={s.answer_language} onChange={(v) => set("answer_language", v)}
                ariaLabel={t(lang, "answerLanguage")} searchPlaceholder={t(lang, "searchLanguages")}
                options={[{ value: "same", label: t(lang, "sameAsQuestion") }, ...languageOptions]} />
      </Field>
    </>
  );
}
