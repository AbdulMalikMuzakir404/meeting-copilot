import type { ReactNode } from "react";

export function OptionCard({ selected, onSelect, title, desc, children, icon }: {
  selected: boolean; onSelect: () => void; title: string; desc: string; children?: ReactNode; icon?: ReactNode;
}) {
  return (
    <div className={`option-card ${selected ? "selected" : ""}`} onClick={onSelect} role="radio" aria-checked={selected}>
      <div className="option-head">
        <span className="radio-dot" />
        {icon}
        <div className="option-text">
          <div className="option-title">{title}</div>
          <div className="option-desc">{desc}</div>
        </div>
      </div>
      {children && <div className="option-body" onClick={(e) => e.stopPropagation()}>{children}</div>}
    </div>
  );
}
