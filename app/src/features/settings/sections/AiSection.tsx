import { Check } from "lucide-react";
import { openUrl } from "@tauri-apps/plugin-opener";
import { send, type ClaudeStatus } from "../../../services/engine";
import { t, type Key, type Lang } from "../../../shared/i18n";
import { EFFORTS, MODELS, PUBLIC_BUILD, TONES, type Provider } from "../../../shared/config";
import { Field, OptionCard, Segmented, Select } from "../../../shared/ui";
import { ApiKeyField } from "../widgets/ApiKeyField";
import type { SectionProps } from "./types";

function ClaudeBadge({ lang, claude }: { lang: Lang; claude: ClaudeStatus | null }) {
  if (!claude) return null;
  if (!claude.installed) return (
    <span className="badge warn">{t(lang, "notInstalled")}
      <button className="link" onClick={() => openUrl("https://claude.com/claude-code")}>claude.com/claude-code</button></span>
  );
  if (!claude.logged_in) return (
    <span className="badge warn">{t(lang, "notLoggedIn")}
      <button className="btn sm" onClick={() => send("claude_login")}>{t(lang, "logIn")}</button></span>
  );
  return <span className="badge ok"><Check size={12} /> {t(lang, "connected", { plan: claude.subscription ?? "" })}</span>;
}

export function AiSection({ lang, s, set, update, claude }: SectionProps & { claude: ClaudeStatus | null }) {
  const models = MODELS[s.provider];
  const isPreset = models.some((m) => m.id === s.model);
  const choose = (p: Provider) => update((x) => ({ ...x, provider: p, model: MODELS[p][0].id }));
  const effort = (EFFORTS as readonly string[]).includes(s.effort) ? s.effort : "high";
  return (
    <>
      <Field title={t(lang, "provider")}>
        <div className="cards">
          {(!PUBLIC_BUILD || s.provider === "claude_code") && (
            <OptionCard selected={s.provider === "claude_code"} onSelect={() => choose("claude_code")}
                        title={t(lang, "claudeSub")} desc={t(lang, "claudeSubDesc")}>
              <ClaudeBadge lang={lang} claude={claude} />
            </OptionCard>
          )}
          <OptionCard selected={s.provider === "anthropic"} onSelect={() => choose("anthropic")}
                      title={t(lang, "anthropicApi")} desc={t(lang, "anthropicApiDesc")}>
            {s.provider === "anthropic" && <ApiKeyField lang={lang} name="anthropic" />}
          </OptionCard>
          <OptionCard selected={s.provider === "openai"} onSelect={() => choose("openai")}
                      title={t(lang, "openaiApi")} desc={t(lang, "openaiApiDesc")}>
            {s.provider === "openai" && <ApiKeyField lang={lang} name="openai" />}
          </OptionCard>
        </div>
      </Field>
      <Field title={t(lang, "model")}>
        <Select value={isPreset ? s.model : "__custom"} ariaLabel={t(lang, "model")}
                onChange={(v) => set("model", v === "__custom" ? "" : v)}
                options={[...models.map((m) => ({ value: m.id, label: m.name, hint: m.note[lang] })),
                          { value: "__custom", label: t(lang, "custom") }]} />
        {!isPreset && <input className="input" placeholder={t(lang, "customModel")} value={s.model}
                             onChange={(e) => set("model", e.target.value)} />}
      </Field>
      <Field title={t(lang, "advisor")} desc={t(lang, s.provider === "anthropic" ? "advisorDesc" : "advisorNeedsApi")}>
        <Segmented value={s.advisor} onChange={(v) => set("advisor", v)}
                   options={[{ value: "off", label: t(lang, "advisorOff") }, { value: "study", label: t(lang, "advisorStudy") },
                             { value: "all", label: t(lang, "advisorAll") }]} />
      </Field>
      <Field title={t(lang, "tone")} desc={t(lang, "toneDesc")}>
        <Select value={s.tone} ariaLabel={t(lang, "tone")} onChange={(v) => set("tone", v)}
                options={TONES.map((x) => ({ value: x, label: t(lang, `tone_${x}` as Key), hint: t(lang, `toneHint_${x}` as Key) }))} />
      </Field>
      <Field title={t(lang, "speed")} desc={t(lang, `effortDesc_${effort}` as Key)}>
        <Segmented value={s.effort} onChange={(v) => set("effort", v)}
                   options={EFFORTS.map((e) => ({ value: e, label: t(lang, `effort_${e}` as Key) }))} />
      </Field>
    </>
  );
}
