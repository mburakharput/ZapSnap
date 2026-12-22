"""Bounded unified, UI-free channel and persistent preference change timeline.

No filesystem changes occur here. UI must apply the candidate transactionally,
then call ``accept``. Failed persistence must never advance the timeline.
"""
from copy import deepcopy


class UnifiedHistory:
    def __init__(self, channels, preferences, limit=50):
        if type(limit) is not int or not 1 <= limit <= 1000:
            raise ValueError('Geçersiz geçmiş kapasitesi')
        self.limit = limit
        self.reset(channels, preferences)

    def reset(self, channels, preferences):
        self.states = [(deepcopy(channels), deepcopy(preferences))]
        self.cursor = 0

    def record(self, channels, preferences):
        state = (deepcopy(channels), deepcopy(preferences))
        if state == self.states[self.cursor]:
            return False
        del self.states[self.cursor+1:]
        self.states.append(state)
        if len(self.states) > self.limit+1:
            self.states.pop(0)
        self.cursor = len(self.states)-1
        return True

    def candidate(self, backward=True):
        next_index = self.cursor + (-1 if backward else 1)
        if not 0 <= next_index < len(self.states):
            return None
        return deepcopy(self.states[next_index])

    def accept(self, backward=True):
        """Advance only after the caller successfully commits candidate state."""
        state = self.candidate(backward)
        if state is None:
            return None
        self.cursor += -1 if backward else 1
        return state

    def channel_only_recovery(self):
        """Return a bounded channel-only timeline iff preferences never changed.

        Do not save or automatically restore persistent preferences via the
        editable work-session recovery file.
        """
        from dataclasses import asdict, is_dataclass
        if len(self.states) > 51:
            return None
        reference = self.states[self.cursor][1]
        if any(preferences != reference for _, preferences in self.states):
            return None
        states = []
        for channels, _ in self.states:
            states.append([asdict(c) if is_dataclass(c) else deepcopy(c) for c in channels])
        return {'states': states, 'cursor': self.cursor}

    def restore_channel_only(self, recovered, preferences, channel_type):
        """Restore only a checked channel-only timeline, never disk settings."""
        from src.recovery.zapsnap_recovery import _validate_history
        current = recovered['states'][recovered['cursor']]
        _validate_history(recovered, current)
        states = [([channel_type(**row) for row in channels], deepcopy(preferences))
                  for channels in recovered['states']]
        self.states = states
        self.cursor = recovered['cursor']
