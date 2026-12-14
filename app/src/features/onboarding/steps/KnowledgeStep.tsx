import { useState } from "react";
import { t } from "../../../shared/i18n";
import type { AppSettings } from "../../../shared/config";
import type { EngineSession } from "../../../state/useEngineSession";
import { KnowledgeSection } from "../../settings/sections/KnowledgeSection";
import type { SectionProps } from "../../settings/sections/types";

type Props = SectionProps & { session: EngineSession; onSave: (s: AppSettings, relearn?: boolean) => Promise<void> };

export function KnowledgeStep({ session, onSave, ...props }: Props) {
  const [saving, setSaving] = useState(false);
  const study = async () => {
    setSaving(true);
    try { await onSave(props.s, true); } finally { setSaving(false); }
  };
  return (
    <>
      <KnowledgeSection {...props} tokens={session.knowledgeTokens} saving={saving} learning={session.status.state === "learning"}
                        onStudyAgain={study} />
      {session.status.state === "learning" && <div className="muted">{t(props.lang, "obStudying")}</div>}
      {session.status.state === "ready" && session.knowledgeTokens ? <div className="badge ok">{t(props.lang, "obStudied")}</div> : null}
    </>
  );
}
