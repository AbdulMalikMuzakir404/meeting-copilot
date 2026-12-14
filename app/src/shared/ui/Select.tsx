// Custom dropdown: same size as text inputs on every OS (a native <select> is drawn by the OS and never matches).
import { useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { Check, ChevronsUpDown, Search } from "lucide-react";

export type SelectOption = { value: string; label: string; hint?: string };

/** Custom dropdown: same size as text inputs on every OS (native <select> is drawn by the OS and never matches). */
export function Select({ value, options, onChange, searchPlaceholder, ariaLabel, compact }: {
  value: string; options: SelectOption[]; onChange: (v: string) => void;
  searchPlaceholder?: string; ariaLabel?: string; compact?: boolean;
}) {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [active, setActive] = useState(0);
  const [up, setUp] = useState(false);
  const root = useRef<HTMLDivElement>(null);
  const list = useRef<HTMLUListElement>(null);
  const searchable = options.length > 8;
  const current = options.find((o) => o.value === value);
  const shown = useMemo(() => {
    const q = query.trim().toLowerCase();
    return q ? options.filter((o) => `${o.label} ${o.hint ?? ""}`.toLowerCase().includes(q)) : options;
  }, [options, query]);

  useEffect(() => {
    if (!open) return;
    const close = (e: MouseEvent) => { if (!root.current?.contains(e.target as Node)) setOpen(false); };
    window.addEventListener("mousedown", close);
    return () => window.removeEventListener("mousedown", close);
  }, [open]);

  useLayoutEffect(() => {
    if (!open || !root.current) return;
    const r = root.current.getBoundingClientRect();
    setUp(window.innerHeight - r.bottom < 300 && r.top > window.innerHeight - r.bottom);
    setActive(Math.max(0, shown.findIndex((o) => o.value === value)));
    setQuery("");
  }, [open]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    list.current?.querySelector<HTMLElement>(`[data-i="${active}"]`)?.scrollIntoView({ block: "nearest" });
  }, [active, open]);

  const choose = (o?: SelectOption) => { if (o) { onChange(o.value); setOpen(false); } };
  const onKey = (e: React.KeyboardEvent) => {
    if (!open && ["Enter", " ", "ArrowDown", "ArrowUp"].includes(e.key)) { e.preventDefault(); setOpen(true); return; }
    if (!open) return;
    if (e.key === "Escape") { e.preventDefault(); setOpen(false); }
    else if (e.key === "ArrowDown") { e.preventDefault(); setActive((a) => Math.min(shown.length - 1, a + 1)); }
    else if (e.key === "ArrowUp") { e.preventDefault(); setActive((a) => Math.max(0, a - 1)); }
    else if (e.key === "Enter") { e.preventDefault(); choose(shown[active]); }
  };

  return (
    <div className={`select ${compact ? "compact" : ""}`} ref={root} onKeyDown={onKey}>
      <button type="button" className="select-trigger" aria-haspopup="listbox" aria-expanded={open}
              aria-label={ariaLabel} onClick={() => setOpen(!open)}>
        <span className="select-value">{current?.label ?? value}</span>
        {current?.hint && !compact && <span className="select-hint">{current.hint}</span>}
        <ChevronsUpDown size={14} className="select-chevron" />
      </button>
      {open && (
        <div className={`select-pop ${up ? "up" : ""}`}>
          {searchable && (
            <div className="select-search">
              <Search size={13} />
              <input autoFocus value={query} placeholder={searchPlaceholder}
                     onChange={(e) => { setQuery(e.target.value); setActive(0); }} />
            </div>
          )}
          <ul ref={list} role="listbox">
            {shown.map((o, i) => (
              <li key={o.value} data-i={i} role="option" aria-selected={o.value === value}
                  className={`${i === active ? "active" : ""} ${o.value === value ? "selected" : ""}`}
                  onMouseEnter={() => setActive(i)} onMouseDown={(e) => { e.preventDefault(); choose(o); }}>
                <span className="opt-label">{o.label}</span>
                {o.hint && <span className="opt-hint">{o.hint}</span>}
                <Check size={14} className="opt-check" />
              </li>
            ))}
            {!shown.length && <li className="empty">—</li>}
          </ul>
        </div>
      )}
    </div>
  );
}
