"""Speaking coach: how much I talked, how fast, filler words, longest monologue."""
import re

FILLERS = {
    "en": ["um", "uh", "erm", "like", "you know", "basically", "actually", "sort of", "kind of"],
    "id": ["eee", "emm", "hmm", "anu", "jadi", "kayak", "gitu", "sebenarnya", "apa namanya", "terus"],
}


def speaking_stats(lines):
    """lines: [(speaker, start, end, text)] with speaker "me"/"others". -> dict (empty if nothing was said)."""
    me = [(s, e, t) for who, s, e, t in lines if who == "me"]
    others = [(s, e) for who, s, e, _ in lines if who == "others"]
    me_s = sum(e - s for s, e, _ in me)
    others_s = sum(e - s for s, e in others)
    if me_s + others_s <= 0:
        return {}
    words = sum(len(re.findall(r"\w+", t)) for _, _, t in me)
    text = " " + " ".join(t.lower() for _, _, t in me) + " "
    fillers = {f: len(re.findall(rf"\b{re.escape(f)}\b", text)) for lang in FILLERS.values() for f in lang}
    fillers = {f: n for f, n in sorted(fillers.items(), key=lambda x: -x[1]) if n}
    longest = max((e - s for s, e, _ in me), default=0.0)
    return {
        "my_share": round(me_s / (me_s + others_s), 2),
        "my_minutes": round(me_s / 60, 1), "others_minutes": round(others_s / 60, 1),
        "words_per_minute": round(words / (me_s / 60)) if me_s >= 10 else None,
        "fillers": dict(list(fillers.items())[:6]),
        "longest_turn_seconds": round(longest),
    }


def stats_markdown(stats, lang="en"):
    if not stats:
        return ""
    l = {"en": ("Speaking coach", "My share of talking", "Words per minute", "Longest turn", "Filler words", "none"),
         "id": ("Speaking coach", "Porsi bicara saya", "Kata per menit", "Giliran terpanjang", "Kata pengisi",
                "tidak ada")}[lang if lang == "id" else "en"]
    fill = ", ".join(f"{w} ×{n}" for w, n in stats["fillers"].items()) or l[5]
    wpm = stats["words_per_minute"] if stats["words_per_minute"] is not None else "–"
    return (f"## {l[0]}\n- {l[1]}: {round(stats['my_share'] * 100)}% ({stats['my_minutes']} min / "
            f"{stats['others_minutes']} min)\n- {l[2]}: {wpm}\n- {l[3]}: {stats['longest_turn_seconds']} s\n"
            f"- {l[4]}: {fill}\n")
