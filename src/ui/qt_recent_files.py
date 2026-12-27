"""Recent channel files for the Qt workspace; paths stay in local QSettings."""
from __future__ import annotations

from pathlib import Path

MAX_RECENT_FILES = 8


def normalize_recent(paths, candidate=None, limit=MAX_RECENT_FILES):
    """Deduplicate existing regular files in most-recent-first order.

    No file is opened or modified. Invalid/inaccessible paths are ignored.
    """
    ordered = ([candidate] if candidate is not None else []) + list(paths or [])
    result = []
    seen = set()
    for raw in ordered:
        if not isinstance(raw, (str, Path)) or not str(raw).strip():
            continue
        try:
            path = Path(raw).expanduser()
            try:
                path = path.resolve(strict=True)
            except PermissionError:
                # Windows can deny final-path resolution even for readable files.
                # Keep the best-effort path only if the regular-file check passes.
                path = path.resolve(strict=False)
            if not path.is_file():
                continue
            key = str(path).casefold()
        except (OSError, RuntimeError, ValueError):
            continue
        if key not in seen:
            seen.add(key)
            result.append(str(path))
            if len(result) >= limit:
                break
    return result


def recent_label(path, max_length=56):
    """Short, readable menu label, retaining enough location to disambiguate."""
    p = Path(path)
    label = f'{p.name}  ·  {p.parent.name}'
    if len(label) <= max_length:
        return label
    return label[:max(10, max_length - 1)] + '…'
