"""Pure, UI-independent bounded undo/redo engine for channel list changes."""
from __future__ import annotations

from copy import deepcopy


class EditHistory:
    def __init__(self, initial, *, limit=50):
        if not isinstance(limit, int) or not 1 <= limit <= 1000:
            raise ValueError('Geçersiz geçmiş kapasitesi')
        self.limit = limit
        self.reset(initial)

    def reset(self, channels):
        self.states = [deepcopy(channels)]
        self.cursor = 0

    def record(self, channels):
        state = deepcopy(channels)
        if state == self.states[self.cursor]:
            return False
        del self.states[self.cursor + 1:]
        self.states.append(state)
        if len(self.states) > self.limit + 1:
            self.states.pop(0)
        self.cursor = len(self.states) - 1
        return True

    def undo(self):
        if self.cursor == 0:
            return None
        self.cursor -= 1
        return deepcopy(self.states[self.cursor])

    def redo(self):
        if self.cursor + 1 >= len(self.states):
            return None
        self.cursor += 1
        return deepcopy(self.states[self.cursor])

    @property
    def can_undo(self):
        return self.cursor > 0

    @property
    def can_redo(self):
        return self.cursor + 1 < len(self.states)
