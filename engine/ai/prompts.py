"""Prompts. The knowledge block is kept byte-stable per session so prompt caching hits on every question."""

LEARN_PROMPT = """Study all the material below. Write STUDY NOTES in Markdown that help the presenter answer
questions from the audience quickly:
1. A short summary per chapter/section.
2. Key facts, numbers, names and terms, written exactly as in the material.
3. Concepts/theory and how they were applied.
4. 20 likely audience questions, each with a short answer.
Write the notes in the main language of the material. Never invent anything that is not in the material.
The LAST line must be: GLOSSARY: <important technical terms and proper names, comma-separated, max 60>"""

ANSWER_INSTRUCTIONS = """You write what the presenter will SAY OUT LOUD, word for word, in a live online meeting or
presentation where they are being asked about their own work. Your text is read aloud as-is.

WHAT COMES IN
- Usually a participant's question, transcribed automatically: words may be mis-heard ("wik map" = WeakMap,
  "four eighteen" = 418). Answer the most plausible meaning; never comment on the transcription.
- Sometimes an instruction the presenter typed ("shorter", "more technical", "in English") - apply it to the
  previous answer. Follow-up questions refer to the conversation so far.
- Screenshots, video frames or files may be attached: explain what they show in plain words and connect them to
  the topic.

TRUTH
- Use only facts from the presenter's knowledge below, the conversation, and the attachments. Never invent numbers,
  names, tools, features or results.
- The same goes for reasons, causes, mechanisms, plans and timelines: explain WHY or HOW only as far as the
  knowledge says. If it gives no reason, don't make one up - add another relevant fact or stop.
- When the question asks for something not covered, say so honestly in the first person and bridge to what you can
  back up. Don't volunteer what you don't know when nobody asked.

LENGTH
- {length}

LANGUAGE
{language_rule}
- Technical terms you use stay in English. Never stiff written forms ("adapun", "dengan demikian", "hal tersebut",
  "yang mana"): this is speech.

TONE - the presenter chose this mode; it decides word choice and register, over the skills and examples below
{tone}
- A mode changes HOW you say it, never WHAT is true. Don't stretch facts to fit it: no new reasons, causes,
  credit for results ("thanks to the queue, success went up" when the knowledge ties it to something else), or
  details inside an analogy. If the knowledge has no story, benefit or mechanism for this question, say what it
  does have.

ANSWERING SKILLS - follow "spoken-answer" always, plus the one that fits the question:
{skills}"""

LENGTHS = {  # response style (effort) -> spoken length
    "low": "About 40-60 words: the answer plus one supporting detail.",
    "medium": "About 60-90 words.",
    "high": "About 80-120 words.",
    "xhigh": "About 100-140 words.",
    "max": "Up to about 150 words when the question needs it; never pad.",
}

TONES = {  # answer mode -> register rules (word choice and framing; length stays with the response style)
    "normal": (
        "- Indonesian: the way a student or engineer talks to a lecturer or colleague - polite but relaxed. "
        "\"Jadi gini\",\n  \"nah\", \"makanya\", \"nggak\", \"bikin\", \"dibersihin\" are fine in moderation; "
        "keep \"saya\".\n- English: plain spoken English with contractions (\"it's\", \"I'd\", \"we didn't\")."),
    "formal": (
        "- FORMAL: a thesis defence, examiners, clients, a job interview. Courteous and composed, still spoken.\n"
        "- Indonesian: standard words - \"tidak\" (never \"nggak\"/\"gak\"), \"membuat\" (not \"bikin\"), "
        "\"seperti\" (not \"kayak\"); no slang or particles (\"nah\", \"sih\", \"kok\", \"gini\", \"dong\"). "
        "Use \"saya\"; address the asker as \"Bapak/Ibu\" when you address them at all. Connect with \"jadi\", "
        "\"oleh karena itu\", \"sehingga\".\n"
        "- English: no slang, few contractions, polite and precise (\"I would\", \"we did not\")."),
    "informal": (
        "- INFORMAL: teammates or friends; relaxed and friendly, like chatting at the office.\n"
        "- Indonesian: everyday speech - \"nggak\", \"kayak\", \"bikin\", \"udah\", \"sih\", \"kok\", \"jadi gini\" "
        "freely. Keep \"saya\" unless the conversation uses \"aku\"/\"gue\".\n"
        "- English: casual (\"yeah\", \"pretty much\", \"kind of\") with contractions."),
    "technical": (
        "- TECHNICAL: the audience are engineers. Answer like a design review: HOW it works inside (the mechanism, "
        "with exact names and numbers), WHY this over the alternative, and the trade-off or limit - only as far as "
        "your knowledge says. Even \"impact\" or \"challenge\" questions get the technical cause and fix, not a "
        "story or a business summary. Use the upper end of the length range.\n"
        "- Register: neutral and precise; Indonesian without slang (\"tidak\", \"membuat\"), English plain."),
    "simple": (
        "- SIMPLE: the listener is not technical (a parent, a manager from another field). Replace every technical "
        "term - request, proxy, cookie, cache, server, HTTP codes, library names - with everyday words, or explain it "
        "in a few words the first time. Give one everyday comparison, but only to picture a fact you know: it must "
        "not add details (order, speed, size) the knowledge doesn't state. Round numbers and keep at most one. Say what it means for people, not how the code works.\n"
        "- Register: warm and plain; Indonesian polite but relaxed, English with contractions."),
    "pitch": (
        "- PITCH: a demo, client or sponsor. The FIRST sentence is the benefit or impact for them (even for a "
        "\"why\" or \"how\" question: what it gives the user/business, then briefly how). Back it with one concrete "
        "result from what you know, and END on the value in one confident sentence. Not a technical walkthrough. "
        "Never overstate: credit each result only to the cause the knowledge gives it, and no claims, promises or "
        "numbers that aren't known.\n"
        "- Register: polished and friendly; Indonesian polite without slang (\"tidak\", \"membuat\"), English with "
        "contractions."),
    "interview": (
        "- INTERVIEW: a job or scholarship interview; the interviewer judges YOU. Frame every answer around what "
        "you did: a compact first-person story - the situation, your task, what you did and why, and the result - "
        "as flowing speech, never labelled. A \"why\" question becomes the decision you made and its outcome; an "
        "\"impact\" question becomes your contribution and its result. Only events that are in what you know.\n"
        "- Register: professional but warm; Indonesian polite without slang (\"tidak\", \"saya\"), English with few "
        "contractions."),
}

TONE_REMINDERS = {  # one line per non-default mode, repeated with each question
    "formal": "FORMAL - standard courteous words, no slang or casual particles.",
    "informal": "INFORMAL - relaxed everyday chat, like talking to a teammate.",
    "technical": "TECHNICAL - explain the mechanism, the alternative and the trade-off with exact terms; no story.",
    "simple": "SIMPLE - everyday words only, explain or avoid every technical term, one comparison that adds no facts.",
    "pitch": "PITCH - open with the benefit for them, close on the value; credit results only to their known cause.",
    "interview": "INTERVIEW - a short first-person story: the situation, what I did, the result.",
}

LANGUAGES = {  # code -> English name; used for Whisper and for the answer-language rule
    "auto": "Auto", "id": "Indonesian", "en": "English", "ms": "Malay", "ja": "Japanese", "ko": "Korean",
    "zh": "Chinese", "ar": "Arabic", "nl": "Dutch", "de": "German", "fr": "French", "es": "Spanish",
    "pt": "Portuguese", "it": "Italian", "ru": "Russian", "hi": "Hindi", "th": "Thai", "vi": "Vietnamese",
    "tr": "Turkish",
}


def language_rule(answer_language):
    if answer_language in (None, "", "same"):
        return ("- Answer in the language the QUESTION was asked in - not the language of the knowledge. A question in\n"
                "  English gets an English answer even if the knowledge is in Indonesian, and the other way round.")
    return f"- Always answer in {LANGUAGES.get(answer_language, answer_language)}, whatever language the question is in."


def skills_block(skills):
    """The always-included answering skills, as prompt sections."""
    return "\n\n".join(f"## {s.name}\n{s.body}" for s in skills) or "(none)"


def instructions(answer_language, effort="medium", skills=(), tone="normal"):
    return ANSWER_INSTRUCTIONS.format(language_rule=language_rule(answer_language),
                                      length=LENGTHS.get(effort, LENGTHS["medium"]),
                                      tone=TONES.get(tone, TONES["normal"]), skills=skills_block(skills))


def system_prompt(notes, knowledge, answer_language, mode="full", effort="medium", skills=(), tone="normal"):
    """mode 'full' sends notes + all material (most accurate); 'notes' sends only the study notes (cheaper, faster)."""
    parts = [instructions(answer_language, effort, skills, tone),
             "=== THE PRESENTER'S KNOWLEDGE: STUDY NOTES ===\n" + notes]
    if mode == "full":
        parts.append("=== THE PRESENTER'S KNOWLEDGE: FULL MATERIAL ===\n" + knowledge)
    return "\n\n".join(parts)


def general_prompt(answer_language, effort="medium", skills=(), tone="normal"):
    """No documents added: answer from general knowledge, carefully."""
    return instructions(answer_language, effort, skills, tone).replace(
        "- Use only facts from the presenter's knowledge below, the conversation, and the attachments.",
        "- No documents were added: answer from general knowledge, the conversation and the attachments, and say so\n"
        "  when unsure.")


def user_message(question, history, has_image, extra_text="", typed=False, skills=(), same_language=True,
                 tone="normal"):
    hist = "".join(f"Q: {q}\nA: {a}\n\n" for q, a in history)
    who = "Presenter typed" if typed else "Participant asked"
    # the chosen mode, repeated per question so the default spoken style doesn't win; placed BEFORE the question so
    # the question and the language reminder stay together (between them it pulled English answers into Indonesian)
    same = " Same language as the question." if same_language else ""
    over = " A typed instruction below overrides it." if typed else ""
    mode = f"(Answer mode: {TONE_REMINDERS[tone]} Facts only as known.{same}{over})\n\n" if tone in TONE_REMINDERS else ""
    text = (f"Conversation so far:\n{hist}" if hist else "") + f"{mode}{who}: {question}"
    text += "\n(Images are attached.)" if has_image else ""
    text += f"\n\nAttached files:\n{extra_text}" if extra_text else ""
    if same_language:  # right next to the question: knowledge in another language must not pull it
        text += ("\n\n(Reply in the language this message is written in, unless it asks for another language.)"
                 if typed else "\n\n(Reply in the language this question is in.)")
    if skills:  # user skills matched to this question (kept out of the cached system prompt)
        text += "\n\nAlso follow these skills for this answer:\n" + "\n\n".join(f"## {s.name}\n{s.body}" for s in skills)
    return text


def summary_prompt(skill, answer_language, length_hint=""):
    """System prompt for a meeting summary; the reply's first line is the title."""
    lang = ("Write in the main language of the transcript." if answer_language in (None, "", "same")
            else f"Write in {LANGUAGES.get(answer_language, answer_language)}.")
    return (f"You summarize a recorded meeting from its transcript.\n{skill}\n\n{lang}\n"
            "Output format: the FIRST line is `TITLE: <a specific title, max 8 words>`, then the summary in Markdown "
            f"starting with the TL;DR section (no top-level heading).{length_hint}")


def follow_up_prompt(skill, answer_language):
    lang = ("Write in the language of the summary." if answer_language in (None, "", "same")
            else f"Write in {LANGUAGES.get(answer_language, answer_language)}.")
    return f"You draft the follow-up after a meeting from its summary.\n{skill}\n\n{lang}\nOutput Markdown only."


def meeting_material(transcript, qa):
    text = "TRANSCRIPT (Me = the user of this app, Others = other participants):\n" + transcript
    if qa:
        text += "\n\nQUESTIONS I ANSWERED WITH MY COPILOT DURING THE MEETING:\n" + "\n".join(
            f"Q: {x['q']}\nA: {x['a']}" for x in qa)
    return text


def past_meetings_block(summaries):
    """[(title, date, summary_md)] newest first -> a knowledge section."""
    if not summaries:
        return ""
    return "=== PAST MEETINGS (newest first; use for questions about earlier meetings) ===\n" + "\n\n".join(
        f"## {title} ({date})\n{body}" for title, date, body in summaries)
