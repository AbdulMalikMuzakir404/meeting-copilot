// First line = the core answer (bold); "-", "•", "*" or "1." lines = bullets. Markdown markers are stripped.
export function AnswerText({ text }: { text: string }) {
  const lines = text.split("\n").map((l) => l.replace(/\*\*(.+?)\*\*/g, "$1").replace(/`/g, "").trim()).filter(Boolean);
  return (
    <>
      {lines.map((l, i) => {
        const m = l.match(/^(?:[-•*]|\d+[.)])\s+(.*)/);
        if (m) return <div key={i} className="bullet">{m[1]}</div>;
        return <p key={i} className={i === 0 ? "lead" : ""}>{l}</p>;
      })}
    </>
  );
}
