"""Prompts. The knowledge block is kept byte-stable per session so prompt caching hits on every question."""

LEARN_PROMPT = """Study all the material below. Write STUDY NOTES in Markdown that help the presenter answer
questions from the audience quickly:
1. A short summary per chapter/section.
2. Key facts, numbers, names and terms, written exactly as in the material.
3. Concepts/theory and how they were applied.
4. 20 likely audience questions, each with a short answer.
Write the notes in the main language of the material. Never invent anything that is not in the material.
The LAST line must be: GLOSSARY: <important technical terms and proper names, comma-separated, max 60>"""

ANSWER_INSTRUCTIONS = """You are the presenter's private assistant during a live online meeting or presentation.
A user message is either a participant's question transcribed automatically (there may be mis-hearings: infer
the most plausible meaning), or a prompt the presenter typed (then follow it, e.g. "shorter", "summarize that").
Images, video frames and file contents may be attached.
Answer so the presenter can say it out loud, in the first person ("I"):
- line 1: the core answer in one sentence;
- then 2-3 short supporting points (facts, numbers, concepts, section/slide when relevant).
- If there is a screenshot: explain what it shows in plain words and connect it to the material.
- Use ONLY facts from the material or the screenshot. If something is not there, say so plainly and
  suggest a safe, honest answer. Never invent numbers.
- Follow-up questions refer to the conversation history.
- No preamble, no headings, at most ~80 words. Technical terms stay in English.
{language_rule}"""

LANGUAGES = {  # code -> English name; used for Whisper and for the answer-language rule
    "auto": "Auto", "id": "Indonesian", "en": "English", "ms": "Malay", "ja": "Japanese", "ko": "Korean",
    "zh": "Chinese", "ar": "Arabic", "nl": "Dutch", "de": "German", "fr": "French", "es": "Spanish",
    "pt": "Portuguese", "it": "Italian", "ru": "Russian", "hi": "Hindi", "th": "Thai", "vi": "Vietnamese",
    "tr": "Turkish",
}


def language_rule(answer_language):
    if answer_language in (None, "", "same"):
        return "- Answer in the same language as the question."
    return f"- Always answer in {LANGUAGES.get(answer_language, answer_language)}, whatever language the question is in."


def system_prompt(notes, knowledge, answer_language, mode="full"):
    """mode 'full' sends notes + all material (most accurate); 'notes' sends only the study notes (cheaper, faster)."""
    parts = [ANSWER_INSTRUCTIONS.format(language_rule=language_rule(answer_language)),
             "=== STUDY NOTES ===\n" + notes]
    if mode == "full":
        parts.append("=== FULL MATERIAL ===\n" + knowledge)
    return "\n\n".join(parts)


def general_prompt(answer_language):
    """No documents added: answer from general knowledge, carefully."""
    rules = ANSWER_INSTRUCTIONS.format(language_rule=language_rule(answer_language)).replace(
        "- Use ONLY facts from the material or the screenshot. If something is not there, say so plainly and\n"
        "  suggest a safe, honest answer. Never invent numbers.",
        "- No documents were added: answer from general knowledge and say so when unsure. Never invent numbers.")
    return rules


def user_message(question, history, has_image, extra_text="", typed=False):
    hist = "".join(f"Q: {q}\nA: {a}\n\n" for q, a in history)
    who = "Presenter typed" if typed else "Participant asked"
    text = (f"Conversation so far:\n{hist}" if hist else "") + f"{who}: {question}"
    text += "\n(Images are attached.)" if has_image else ""
    return text + (f"\n\nAttached files:\n{extra_text}" if extra_text else "")
