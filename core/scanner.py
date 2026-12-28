"""Recursive file scanner with exclusions and hardlink detection."""

import os
import stat
from collections import defaultdict

# Directories to always skip during scanning.
EXCLUDED_DIRS = {
    ".Trash-1000", ".Trash", "$RECYCLE.BIN", "System Volume Information",
    "lost+found", ".Spotlight-V100", ".fseventsd",
    "_DUPLICATES",  # deduper's own quarantine folder
}


def scan(root: str, min_size: int = 1, progress_callback=None):
    """Walk a directory tree and group files by size.

    Skips: symbolic links, non-regular files, hardlinks (same dev+ino),
    files smaller than min_size, and excluded directories.

    Args:
        root: Root directory to scan.
        min_size: Minimum file size in bytes (default 1, skips empty files).
        progress_callback: Optional callable(count) called every 5000 files.

    Returns:
        dict mapping size -> list of file paths.
    """
    by_size = defaultdict(list)
    seen_inodes = set()
    count = 0

    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        dirnames[:] = [d for d in dirnames if d not in EXCLUDED_DIRS]
        for name in filenames:
            p = os.path.join(dirpath, name)
            try:
                st = os.lstat(p)
            except OSError:
                continue
            if not stat.S_ISREG(st.st_mode) or os.path.islink(p):
                continue
            if st.st_size < min_size:
                continue
            key = (st.st_dev, st.st_ino)
            if key in seen_inodes:
                continue  # hardlink: not a real duplicate
            seen_inodes.add(key)
            by_size[st.st_size].append(p)
            count += 1
            if count % 5000 == 0 and progress_callback:
                progress_callback(count)

    if progress_callback:
        progress_callback(count)
    return dict(by_size)


def walk_files(root: str):
    """Yield (path, size) for all regular files under root, skipping exclusions."""
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        dirnames[:] = [d for d in dirnames if d not in EXCLUDED_DIRS]
        for name in filenames:
            p = os.path.join(dirpath, name)
            try:
                st = os.lstat(p)
            except OSError:
                continue
            if stat.S_ISREG(st.st_mode) and not os.path.islink(p):
                yield p, st.st_size
