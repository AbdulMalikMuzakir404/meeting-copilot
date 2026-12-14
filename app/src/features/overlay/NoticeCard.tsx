import { TriangleAlert, X } from "lucide-react";
import { t, type Lang } from "../../shared/i18n";
import { ACTION_LABEL, ERROR_INFO, type ErrorAction } from "../../shared/errors";
import type { Notice } from "../../state/useEngineSession";

/** A known problem explained in plain words, with the one button that fixes it. */
export function NoticeCard({ lang, notice, onAction, onDismiss }:
  { lang: Lang; notice: Notice; onAction: (a: ErrorAction) => void; onDismiss: () => void }) {
  const info = ERROR_INFO[notice.code ?? "unknown"];
  return (
    <div className="notice" role="alert">
      <TriangleAlert size={16} className="notice-icon" />
      <div className="notice-text">
        <div className="notice-title">{t(lang, info.title)}</div>
        <div className="notice-hint">{t(lang, info.hint)}</div>
      </div>
      {info.action !== "retry" && (
        <button className="btn sm" onClick={() => onAction(info.action)}>{t(lang, ACTION_LABEL[info.action])}</button>
      )}
      <button className="icon-btn" aria-label={t(lang, "actRetry")} onClick={onDismiss}><X size={14} /></button>
    </div>
  );
}

export function PermissionBanner({ lang, onFix }: { lang: Lang; onFix: () => void }) {
  return (
    <div className="notice banner">
      <TriangleAlert size={16} className="notice-icon" />
      <div className="notice-text"><div className="notice-hint">{t(lang, "permBanner")}</div></div>
      <button className="btn sm" onClick={onFix}>{t(lang, "permFix")}</button>
    </div>
  );
}
