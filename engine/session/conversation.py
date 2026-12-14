"""One meeting's conversation: recent Q&A for follow-up questions, and the turn counter used to cancel."""
import collections
import threading


class Conversation:
    def __init__(self, keep=4):
        self.history = collections.deque(maxlen=keep)
        self.turn = 0
        self.lock = threading.Lock()

    def next_turn(self):
        with self.lock:
            self.turn += 1
            return self.turn

    def begin(self, ticket=None):
        """Start a new turn if `ticket` is still valid (None = always); returns the turn, or None if stale."""
        with self.lock:
            if ticket is not None and ticket != self.turn:
                return None
            self.turn += 1
            return self.turn

    def cancel(self):
        """A running answer sees a newer turn on its next delta and stops."""
        with self.lock:
            self.turn += 1

    def ticket(self):
        """Taken when a question is submitted; any cancel or newer question afterwards invalidates it."""
        with self.lock:
            return self.turn

    def is_current(self, turn):
        return turn == self.turn

    def record(self, question, answer):
        self.history.append((question, answer))
