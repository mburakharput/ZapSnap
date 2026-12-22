"""Inter-process advisory lock for ZapSnap-owned settings folders.

Locks a *persistent* file rather than deleting lockfiles, avoiding unlink races.
Only cooperating ZapSnap writers are serialized. The lock is released by the OS
when the holder crashes. Never remove the lockfile automatically.
"""
from __future__ import annotations

import os
import stat
import time
from contextlib import contextmanager
from pathlib import Path

LOCK_NAME = '.zapsnap-settings.lock'


@contextmanager
def settings_lock(folder, *, timeout=3.0, interval=0.05):
    folder = Path(folder)
    if not isinstance(timeout, (float, int)) or not 0 <= timeout <= 30:
        raise ValueError('Geçersiz kilit bekleme süresi')
    if folder.is_symlink():
        raise OSError('Sembolik bağlantılı ayar klasörü reddedildi')
    folder.mkdir(parents=True, exist_ok=True)
    if not folder.is_dir() or folder.is_symlink():
        raise OSError('Ayar klasörü güvenli değil')
    path = folder / LOCK_NAME
    if path.is_symlink():
        raise OSError('Sembolik bağlantılı kilit dosyası reddedildi')
    flags = os.O_RDWR | os.O_CREAT
    if hasattr(os, 'O_NOFOLLOW'):
        flags |= os.O_NOFOLLOW
    fd = os.open(path, flags, 0o600)
    locked = False
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise OSError('Kilit yolu normal dosya değil')
        # Windows requires at least one byte for msvcrt.locking.
        if os.fstat(fd).st_size == 0:
            os.write(fd, b'\0')
        deadline = time.monotonic() + timeout
        while True:
            try:
                if os.name == 'nt':
                    import msvcrt
                    os.lseek(fd, 0, os.SEEK_SET)
                    msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                locked = True
                break
            except (OSError, BlockingIOError):
                if time.monotonic() >= deadline:
                    raise TimeoutError('Başka bir ZapSnap işlemi ayar dosyalarını kullanıyor; işlem iptal edildi.') from None
                time.sleep(interval)
        yield
    finally:
        if locked:
            if os.name == 'nt':
                import msvcrt
                os.lseek(fd, 0, os.SEEK_SET)
                msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
            else:
                import fcntl
                fcntl.flock(fd, fcntl.LOCK_UN)
        os.close(fd)
