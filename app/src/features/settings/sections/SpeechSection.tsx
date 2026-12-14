import { t } from "../../../shared/i18n";
import { Field, OptionCard } from "../../../shared/ui";
import { ApiKeyField } from "../widgets/ApiKeyField";
import type { SectionProps } from "./types";

export function SpeechSection({ lang, s, set }: SectionProps) {
  return (
    <Field title={t(lang, "stt")}>
      <div className="cards">
        <OptionCard selected={s.stt_backend === "local"} onSelect={() => set("stt_backend", "local")}
                    title={t(lang, "sttLocal")} desc={t(lang, "sttLocalDesc")} />
        <OptionCard selected={s.stt_backend === "openai"} onSelect={() => set("stt_backend", "openai")}
                    title={t(lang, "sttOpenai")} desc={t(lang, "sttOpenaiDesc")}>
          {s.stt_backend === "openai" && <ApiKeyField lang={lang} name="openai" />}
        </OptionCard>
      </div>
    </Field>
  );
}
