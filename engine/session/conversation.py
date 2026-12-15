"""One meeting's conversation: recent Q&A for follow-up questions, and the turn counter used to cancel."""
import collections
import threading
import time


class Conversation:
    def __init__(self, keep=4, clock=time.monotonic):
        self.history = collections.deque(maxlen=keep)
        self.turn = 0
        self.lock = threading.Lock()
        self.clock, self.last_at = clock, None  # when the last answer was recorded (None: nothing yet)
        self.on_record = None  # (question, answer) -> None, e.g. saved into the session; runs under the lock

    def reset(self, cancel=True, then=None):
        """A new or resumed session. `then()` runs first, under the lock, and returns the new follow-up memory
        (None = empty); if it fails nothing changes. cancel=True also stops a running answer (it then sees a newer
        turn), so it is never recorded into the wrong session. A new deque: an answer being built may still be
        reading the old one on the worker."""
        with self.lock:
            history = (then() if then else None) or ()
            if cancel:
                self.turn += 1
            self.history = collections.deque(history, maxlen=self.history.maxlen)
            self.last_at = self.clock() if history else None

    def idle_for(self):
        return 0 if self.last_at is None else self.clock() - self.last_at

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

    def record(self, question, answer, turn=None):
        """Remember an answer unless its turn was cancelled meanwhile (checked under the lock). -> recorded?"""
        with self.lock:
            if turn is not None and turn != self.turn:
                return False
            self.history.append((question, answer))
            self.last_at = self.clock()
            if self.on_record:
                self.on_record(question, answer)
            return True
