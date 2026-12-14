// Settings: sidebar navigation, one section component per page, and a save bar for unsaved changes.
// To add a section: create sections/<Name>Section.tsx and add it to SECTIONS below (plus its i18n title key).
import { useEffect, useState } from "react";
import { ArrowLeft, AudioLines, BookOpen, Cpu, Keyboard, Languages, Mic, Settings2, Sparkles } from "lucide-react";
import type { ClaudeStatus, SkillInfo } from "../../services/engine";
import { t, type Key } from "../../shared/i18n";
import type { AppSettings } from "../../shared/config";
import { AiSection } from "./sections/AiSection";
import { GeneralSection } from "./sections/GeneralSection";
import { KnowledgeSection } from "./sections/KnowledgeSection";
import { LanguagesSection } from "./sections/LanguagesSection";
import { ShortcutsSection } from "./sections/ShortcutsSection";
import { SpeechSection } from "./sections/SpeechSection";
import { SkillsSection } from "./sections/SkillsSection";
import { MeetingsSection } from "./sections/MeetingsSection";
import type { Meeting } from "../../state/useMeeting";
import "./settings.css";

export type Section = "meetings" | "skills" | "general" | "ai" | "languages" | "knowledge" | "shortcuts" | "speech";
const SECTIONS: { id: Section; key: Key; icon: typeof Cpu }[] = [
  { id: "general", key: "general", icon: Settings2 },
  { id: "ai", key: "aiModel", icon: Cpu },
  { id: "languages", key: "languages", icon: Languages },
  { id: "knowledge", key: "knowledge", icon: BookOpen },
  { id: "skills", key: "skills", icon: Sparkles },
  { id: "meetings", key: "meetings", icon: Mic },
  { id: "shortcuts", key: "shortcuts", icon: Keyboard },
  { id: "speech", key: "speech", icon: AudioLines },
];

type Props = {
  initial: AppSettings; claude: ClaudeStatus | null; knowledgeTokens: number | null; learning: boolean;
  skills: { folder: string; list: SkillInfo[] }; meeting: Meeting;
  dropped: string[]; onDroppedUsed: () => void; onClose: () => void; onSave: (s: AppSettings, relearn?: boolean) => Promise<void>;
  startSection?: Section; onCopyDiagnostics: () => Promise<void>; onRunSetup: () => void;
};

export default function SettingsPanel({ initial, claude, knowledgeTokens, learning, skills, meeting, dropped, onDroppedUsed, onClose, onSave,
                                        startSection, onCopyDiagnostics, onRunSetup }: Props) {
  const [s, setS] = useState(initial);
  const [section, setSection] = useState<Section>(startSection ?? "general");
  const [saving, setSaving] = useState(false);
  const lang = s.ui_language;
  const dirty = JSON.stringify(s) !== JSON.stringify(initial);
  const set = <K extends keyof AppSettings>(k: K, v: AppSettings[K]) => setS((x) => ({ ...x, [k]: v }));
  const sectionProps = { lang, s, set, update: setS };

  useEffect(() => {  // files dropped on the window while Settings is open become knowledge
    if (!dropped.length) return;
    setSection("knowledge");
    setS((x) => ({ ...x, knowledge: [...new Set([...x.knowledge, ...dropped])] }));
    onDroppedUsed();
  }, [dropped, onDroppedUsed]);

  const save = async (relearn = false) => {
    setSaving(true);
    try { await onSave(s, relearn); } finally { setSaving(false); }
  };

  return (
    <div className="settings-shell">
      <aside className="sidebar" data-tauri-drag-region>
        <button className="back" onClick={onClose}><ArrowLeft size={15} /> {t(lang, "close")}</button>
        <div className="side-title" data-tauri-drag-region>{t(lang, "settings")}</div>
        {SECTIONS.map(({ id, key, icon: Icon }) => (
          <button key={id} className={`nav ${section === id ? "active" : ""}`} onClick={() => setSection(id)}>
            <Icon size={15} /> {t(lang, key)}
          </button>
        ))}
      </aside>

      <section className="content">
        <h2 data-tauri-drag-region>{t(lang, SECTIONS.find((n) => n.id === section)!.key)}</h2>
        {section === "general" && <GeneralSection {...sectionProps} onCopyDiagnostics={onCopyDiagnostics} onRunSetup={onRunSetup} />}
        {section === "ai" && <AiSection {...sectionProps} claude={claude} />}
        {section === "languages" && <LanguagesSection {...sectionProps} />}
        {section === "knowledge" && <KnowledgeSection {...sectionProps} tokens={knowledgeTokens} saving={saving} learning={learning}
                                                      onStudyAgain={() => save(true)} />}
        {section === "shortcuts" && <ShortcutsSection {...sectionProps} />}
        {section === "speech" && <SpeechSection {...sectionProps} />}
        {section === "skills" && <SkillsSection {...sectionProps} skills={skills} />}
        {section === "meetings" && <MeetingsSection {...sectionProps} meeting={meeting} />}

        {dirty && (
          <div className="savebar">
            <span>{t(lang, "unsaved")}</span>
            <div className="row">
              <button className="btn ghost sm" onClick={() => setS(initial)}>{t(lang, "discard")}</button>
              <button className="btn primary sm" disabled={saving} onClick={() => save()}>{t(lang, "save")}</button>
            </div>
          </div>
        )}
      </section>
    </div>
  );
}
