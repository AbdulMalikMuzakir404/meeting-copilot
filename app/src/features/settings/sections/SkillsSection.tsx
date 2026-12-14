import { FolderOpen } from "lucide-react";
import { openSkillsFolder } from "../../../services/native";
import type { SkillInfo } from "../../../services/engine";
import { t } from "../../../shared/i18n";
import { Field, Switch } from "../../../shared/ui";
import type { SectionProps } from "./types";

type Props = SectionProps & { skills: { folder: string; list: SkillInfo[] } };

/** Built-in answering/meeting skills and the user's own Agent Skills (SKILL.md folders), each switchable. */
export function SkillsSection({ lang, s, set, skills }: Props) {
  const toggle = (name: string, on: boolean) =>
    set("disabled_skills", on ? s.disabled_skills.filter((n) => n !== name) : [...s.disabled_skills, name]);
  const group = (title: string, list: SkillInfo[]) => list.length > 0 && (
    <Field title={title}>
      <ul className="skill-list">
        {list.map((k) => (
          <li key={k.name}>
            <div className="skill-text">
              <div className="file-name">{k.name}</div>
              <div className="field-desc">{k.description}</div>
            </div>
            <Switch checked={!s.disabled_skills.includes(k.name)} onChange={(v) => toggle(k.name, v)} label={k.name} />
          </li>
        ))}
      </ul>
    </Field>
  );
  return (
    <>
      <div className="field-desc block">{t(lang, "skillsDesc")}</div>
      {group(t(lang, "skillsAnswer"), skills.list.filter((k) => k.use === "answer"))}
      {group(t(lang, "skillsMeeting"), skills.list.filter((k) => k.use === "meeting"))}
      {group(t(lang, "skillsYours"), skills.list.filter((k) => k.use === "user"))}
      <Field title={t(lang, "skillsAdd")} desc={t(lang, "skillsAddDesc")}>
        <div className="row">
          <button className="btn sm" onClick={() => openSkillsFolder()}><FolderOpen size={13} /> {t(lang, "skillsOpen")}</button>
          <span className="muted file-path">{skills.folder}</span>
        </div>
      </Field>
    </>
  );
}
