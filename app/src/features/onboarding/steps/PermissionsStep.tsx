import { Check, CircleAlert } from "lucide-react";
import { openPrivacySettings, requestPermission, restartApp, type PermissionKind } from "../../../services/native";
import { t, type Key, type Lang } from "../../../shared/i18n";
import type { usePermissions } from "../../../state/usePermissions";

const ROWS: { kind: PermissionKind; title: Key; desc: Key }[] = [
  { kind: "microphone", title: "obPermMic", desc: "obPermMicDesc" },
  { kind: "screen", title: "obPermScreen", desc: "obPermScreenDesc" },
  { kind: "input", title: "obPermInput", desc: "obPermInputDesc" },
];

export function PermissionsStep({ lang, permissions }: { lang: Lang; permissions: ReturnType<typeof usePermissions> }) {
  const { perms, refresh } = permissions;
  const grant = async (kind: PermissionKind) => {
    await requestPermission(kind).catch(() => false);
    await refresh();
  };
  return (
    <>
      <p className="ob-lead">{t(lang, "obPermBody")}</p>
      <div className="ob-perms">
        {ROWS.map(({ kind, title, desc }) => {
          const ok = !!perms?.[kind];
          return (
            <div key={kind} className="ob-perm" data-perm={kind}>
              <div className="ob-perm-text">
                <div className="field-title">{title && t(lang, title)}</div>
                <div className="field-desc">{t(lang, desc)}</div>
              </div>
              {ok ? <span className="badge ok"><Check size={12} /> {t(lang, "obGranted")}</span> : (
                <div className="ob-perm-actions">
                  <span className="badge warn"><CircleAlert size={12} /> {t(lang, "obMissing")}</span>
                  <div className="row">
                    <button className="btn sm" onClick={() => grant(kind)}>{t(lang, "obGrant")}</button>
                    <button className="btn ghost sm" onClick={() => openPrivacySettings(kind)}>{t(lang, "obOpenSettings")}</button>
                  </div>
                </div>
              )}
            </div>
          );
        })}
      </div>
      <div className="row">
        <button className="btn ghost sm" onClick={refresh}>{t(lang, "obRecheck")}</button>
        <button className="btn ghost sm" onClick={() => restartApp()}>{t(lang, "obRestart")}</button>
      </div>
    </>
  );
}
