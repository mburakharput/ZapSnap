"""UI-independent state for the incremental Qt migration.

No I/O occurs here; legacy import/export remains the authoritative format engine.
"""
from dataclasses import replace
from copy import deepcopy

FIELDS = ('name', 'group', 'url', 'tvg_id', 'favorite')


class ChannelState:
    """A reversible editing buffer; snapshots never share mutable channel objects."""

    def __init__(self, channels=(), history_limit=40):
        # Bound full-list snapshots: large channel files must not grow memory without limit.
        if not isinstance(history_limit, int) or isinstance(history_limit, bool) or history_limit < 1:
            raise ValueError('Geçmiş sınırı pozitif bir tam sayı olmalı')
        self.history_limit = history_limit
        self._past = []
        self._future = []
        self._past_labels = []
        self._future_labels = []
        self.channels = [self._clone(x) for x in channels]
        self.saved = self.snapshot()
        self._recovered = False

    @staticmethod
    def _clone(channel):
        return replace(channel, attrs=deepcopy(channel.attrs))

    def snapshot(self):
        return [self._clone(c) for c in self.channels]

    @property
    def dirty(self):
        return self._recovered or self.channels != self.saved

    def replace_all(self, channels):
        self.channels = [self._clone(c) for c in channels]
        self._past.clear()
        self._future.clear()
        self._past_labels.clear()
        self._future_labels.clear()
        self.mark_saved()

    def mark_saved(self):
        self.saved = self.snapshot()
        self._recovered = False

    def recovery_steps(self):
        return {'undo': list(zip(self._past_labels, self._past)),
                'redo': list(zip(self._future_labels, self._future))}

    def restore(self, channels, *, undo=(), redo=()):
        """Load validated recovery snapshots without treating them as saved."""
        if len(undo) + len(redo) > self.history_limit:
            raise ValueError('Kurtarma geçmişi sınırı aşıldı.')
        self.replace_all(channels)
        self._past = [[self._clone(c) for c in rows] for _, rows in undo]
        self._past_labels = [label for label, _ in undo]
        self._future = [[self._clone(c) for c in rows] for _, rows in redo]
        self._future_labels = [label for label, _ in redo]
        self._recovered = True

    def _before_edit(self, label):
        self._past.append(self.snapshot())
        self._past_labels.append(str(label))
        if len(self._past) > self.history_limit:
            self._past.pop(0)
            self._past_labels.pop(0)
        self._future.clear()
        self._future_labels.clear()

    @property
    def undo_labels(self):
        """Most recent first; labels describe actual reversible session operations."""
        return tuple(reversed(self._past_labels))

    @property
    def redo_labels(self):
        return tuple(reversed(self._future_labels))

    def edit(self, index, field, value):
        if field not in FIELDS:
            raise ValueError('Alan düzenlenemez: ' + field)
        if not 0 <= index < len(self.channels):
            raise IndexError(index)
        if field == 'favorite':
            value = bool(value)
        elif not isinstance(value, str):
            raise TypeError('Metin alanı bekleniyor')
        if field == 'name' and not value.strip():
            raise ValueError('Kanal adı boş bırakılamaz.')
        if getattr(self.channels[index], field) == value:
            return False
        self._before_edit(f'Kanal düzenlendi: {self.channels[index].name} · {field}')
        setattr(self.channels[index], field, value)
        return True

    def remove(self, indices):
        selected = sorted(set(i for i in indices if 0 <= i < len(self.channels)))
        if not selected:
            return False
        self._before_edit(f'{len(selected)} kanal silindi')
        for i in reversed(selected):
            del self.channels[i]
        return True

    def apply_proposal(self, channels, label="Toplu düzenleme"):
        """Apply a validated, complete proposal as one undoable edit."""
        proposed = [self._clone(c) for c in channels]
        if len(proposed) != len(self.channels):
            raise ValueError('Toplu işlem kanal sayısını değiştiremez.')
        if proposed == self.channels:
            return False
        self._before_edit(label)
        self.channels = proposed
        return True

    def undo(self):
        if not self._past:
            return False
        self._future.append(self.snapshot())
        self._future_labels.append(self._past_labels.pop())
        self.channels = self._past.pop()
        return True

    def redo(self):
        if not self._future:
            return False
        self._past.append(self.snapshot())
        self._past_labels.append(self._future_labels.pop())
        self.channels = self._future.pop()
        return True
