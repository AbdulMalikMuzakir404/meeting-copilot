"""The engine → app event vocabulary (documented in ARCHITECTURE.md). Modules emit through an Emit callable,
so nothing below the server layer knows about JSON or stdout."""
from typing import Callable

Emit = Callable[..., None]  # emit(event_name, **fields)

# events
CONFIGURED, STATUS, WARNING, ERROR = "configured", "status", "warning", "error"
LEARNED, KNOWLEDGE, CLAUDE_STATUS = "learned", "knowledge", "claude_status"
QUESTION, ANSWER_DELTA, ANSWER_DONE = "question", "answer_delta", "answer_done"
IMAGE_ATTACHED, SCREENSHOT_REQUEST = "image_attached", "screenshot_request"
AI_TEST, DIAGNOSTICS = "ai_test", "diagnostics"
SKILLS = "skills"
MEETING, TRANSCRIPT, MEETINGS = "meeting", "transcript", "meetings"
SESSIONS, SESSION = "sessions", "session"

# status states
STARTING, LOADING, LEARNING, READY, RECORDING, PROCESSING = "starting", "loading", "learning", "ready", "recording", "processing"
