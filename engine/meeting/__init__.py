"""meeting: recording a whole meeting - speech segmentation, echo filtering, the meeting folder, speaking stats.
Pure building blocks; session/meeting.py wires them to audio capture, speech-to-text and the AI."""
from .coach import speaking_stats  # noqa: F401
from .echo import acoustic_echo, is_echo  # noqa: F401
from .segment import Segmenter, Utterance  # noqa: F401
from .store import MeetingStore, list_meetings, unfinished_meetings  # noqa: F401
