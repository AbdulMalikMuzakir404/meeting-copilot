"""One meeting's conversation: recent Q&A for follow-up questions, and the turn counter used to cancel."""
import collections


class Conversation:
    def __init__(self, keep=4):
        self.history = collections.deque(maxlen=keep)
        self.turn = 0

    def next_turn(self):
        self.turn += 1
        return self.turn

    def cancel(self):
        """A running answer sees a newer turn on its next delta and stops."""
        self.turn += 1

    def ticket(self):
        """Taken when a question is submitted; any cancel or newer question afterwards invalidates it."""
        return self.turn

    def is_current(self, turn):
        return turn == self.turn

    def record(self, question, answer):
        self.history.append((question, answer))
