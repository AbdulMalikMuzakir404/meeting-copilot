import type { ReactNode } from "react";

export function Field({ title, desc, children, aside }: { title: string; desc?: ReactNode; children?: ReactNode; aside?: ReactNode }) {
  return (
    <div className="field">
      <div className="field-head">
        <div>
          <div className="field-title">{title}</div>
          {desc && <div className="field-desc">{desc}</div>}
        </div>
        {aside}
      </div>
      {children && <div className="field-body">{children}</div>}
    </div>
  );
}
