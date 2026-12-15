"""Settings shared by every module, and where the engine keeps its files."""
import os
from dataclasses import dataclass, field
from pathlib import Path

from platformdirs import user_data_dir

SAMPLE_RATE = 16000  # all audio in the engine is float32 mono at this rate


def data_dir():
    """MEETING_COPILOT_DATA overrides the OS data folder (tests use a temp dir)."""
    return Path(os.environ.get("MEETING_COPILOT_DATA") or user_data_dir("Meeting Copilot", appauthor=False))


@dataclass
class Settings:
    provider: str = "claude_code"          # claude_code (subscription) | anthropic | openai
    model: str = "claude-opus-5-5"
    effort: str = "low"                    # low | medium | high | xhigh | max ("" = model default); low = fastest
    meeting_language: str = "auto"         # Whisper language code or "auto"
    tone: str = "normal"                   # answer mode: normal | formal | informal | technical | simple | pitch | interview
    answer_language: str = "same"          # "same" as the question, or a language code
    stt_backend: str = "local"             # local | openai
    context_mode: str = "full"             # full (notes + material) | notes (cheaper, faster)
    knowledge: list = field(default_factory=list)  # files and folders
    claude_path: str = ""                  # optional explicit path to the Claude Code CLI
    hold_key: int = 61                     # macOS keycode: 61 right Option, 54 right Command, 62 right Control, 60 right Shift
    shot_key: int = 54
    skills_dir: str = str(Path.home() / "Documents" / "Meeting Copilot" / "skills")  # the user's own SKILL.md folders
    disabled_skills: list = field(default_factory=list)  # skill names switched off
    advisor: str = "study"                 # off | study (study notes + meeting summaries) | all (also live answers)
    meetings_folder: str = str(Path.home() / "Documents" / "Meeting Copilot")  # one subfolder per recorded meeting
    save_audio: bool = True
    live_transcript: bool = True
    meeting_memory: bool = True            # past meeting summaries are part of what the AI knows
    follow_up: bool = True                 # draft a follow-up email/message after each meeting
    speaking_coach: bool = True

    @classmethod
    def from_dict(cls, d):
        # an empty folder setting means "the default", never the current directory
        return cls(**{k: v for k, v in (d or {}).items() if k in cls.__dataclass_fields__
                      and not (k in ("meetings_folder", "skills_dir") and not v)})
